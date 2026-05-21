"""Soft file claims with conflict detection and TTL expiry.

Claims are advisory: claiming a path never prevents anyone from editing it. The
value is visibility — a session can see that a teammate is already working on a
path and surface that to the user.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Claim, Member, utcnow


def _normalize(path: str) -> str:
    """Normalize to a forward-slash relative path for stable comparison."""
    return path.strip().replace("\\", "/").lstrip("./").rstrip("/")


def active_claims(session: Session, project_id: str) -> list[Claim]:
    now = utcnow()
    return list(
        session.scalars(
            select(Claim)
            .where(
                Claim.project_id == project_id,
                Claim.released_at.is_(None),
                Claim.expires_at > now,
            )
            .order_by(Claim.created_at)
        )
    )


def claim_paths(
    session: Session,
    member: Member,
    paths: list[str],
    kind: str = "file",
    note: str = "",
    ttl_minutes: int = 120,
) -> tuple[list[Claim], list[Claim]]:
    """Claim ``paths`` for ``member``.

    Returns ``(created, conflicts)`` where ``conflicts`` are active claims on the
    same paths currently held by *other* members. Claiming still succeeds even
    when conflicts exist (claims are advisory).
    """
    now = utcnow()
    expires_at = now + timedelta(minutes=ttl_minutes)
    existing = active_claims(session, member.project_id)

    created: list[Claim] = []
    conflicts: list[Claim] = []
    for raw in paths:
        path = _normalize(raw)
        if not path:
            continue
        for other in existing:
            if other.path == path and other.member_id != member.id:
                conflicts.append(other)

        # Refresh the member's own existing claim on this path instead of dupes.
        own = next(
            (c for c in existing if c.path == path and c.member_id == member.id), None
        )
        if own is not None:
            own.expires_at = expires_at
            own.note = note or own.note
            own.kind = kind
            created.append(own)
        else:
            claim = Claim(
                project_id=member.project_id,
                member_id=member.id,
                path=path,
                kind=kind,
                note=note,
                expires_at=expires_at,
            )
            session.add(claim)
            created.append(claim)
            existing.append(claim)

    return created, conflicts


def release_paths(
    session: Session, member: Member, paths: list[str] | None = None
) -> int:
    """Release the member's active claims. ``None`` releases all of them.

    Returns the number of claims released.
    """
    now = utcnow()
    targets = {_normalize(p) for p in paths} if paths is not None else None
    released = 0
    for claim in active_claims(session, member.project_id):
        if claim.member_id != member.id:
            continue
        if targets is not None and claim.path not in targets:
            continue
        claim.released_at = now
        released += 1
    return released
