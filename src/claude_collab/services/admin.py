"""Project/member administration: creating projects and minting member tokens.

Used by the CLI; the raw token is returned exactly once at creation time and is
never recoverable afterwards (only its hash is stored).
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import generate_token, hash_token, token_prefix
from ..models import Member, Project


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "project"


def create_project(session: Session, name: str, slug: str | None = None) -> Project:
    slug = slug or _slugify(name)
    if session.scalar(select(Project).where(Project.slug == slug)):
        raise ValueError(f"A project with slug '{slug}' already exists.")
    project = Project(name=name, slug=slug)
    session.add(project)
    session.flush()
    return project


def get_project_by_slug(session: Session, slug: str) -> Project:
    project = session.scalar(select(Project).where(Project.slug == slug))
    if project is None:
        raise ValueError(f"No project with slug '{slug}'.")
    return project


def add_member(session: Session, project: Project, display_name: str) -> tuple[Member, str]:
    """Create a member and return ``(member, raw_token)``."""
    token = generate_token()
    member = Member(
        project_id=project.id,
        display_name=display_name,
        token_prefix=token_prefix(token),
        token_hash=hash_token(token),
    )
    session.add(member)
    session.flush()
    return member, token


def list_members(session: Session, project: Project) -> list[Member]:
    return list(
        session.scalars(
            select(Member).where(Member.project_id == project.id).order_by(Member.created_at)
        )
    )


def revoke_member(session: Session, project: Project, identifier: str) -> Member:
    """Revoke a member's token by display name or id."""
    member = _resolve_member(session, project.id, identifier)
    if member is None:
        raise ValueError(f"No member '{identifier}' in project '{project.slug}'.")
    from ..models import utcnow

    member.revoked_at = utcnow()
    return member


def _resolve_member(session: Session, project_id: str, identifier: str) -> Member | None:
    """Find a member within a project by id or (case-insensitive) display name."""
    by_id = session.get(Member, identifier)
    if by_id is not None and by_id.project_id == project_id:
        return by_id
    return session.scalar(
        select(Member).where(
            Member.project_id == project_id,
            Member.display_name.ilike(identifier),
        )
    )
