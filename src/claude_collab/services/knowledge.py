"""Shared knowledge base: pooled learnings/decisions about the codebase.

MVP search uses portable case-insensitive substring matching across title/body
plus tag and path filters. Semantic (vector) search is a future enhancement.
"""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..models import KnowledgeEntry, Member, utcnow


def add_knowledge(
    session: Session,
    member: Member,
    title: str,
    body: str,
    tags: list[str] | None = None,
    related_paths: list[str] | None = None,
) -> KnowledgeEntry:
    entry = KnowledgeEntry(
        project_id=member.project_id,
        author_member_id=member.id,
        title=title,
        body=body,
        tags=tags or [],
        related_paths=related_paths or [],
    )
    session.add(entry)
    session.flush()
    return entry


def search_knowledge(
    session: Session,
    project_id: str,
    query: str = "",
    tags: list[str] | None = None,
    path: str | None = None,
    limit: int = 10,
) -> list[KnowledgeEntry]:
    """Return current (non-superseded) entries matching the filters, newest first."""
    stmt = select(KnowledgeEntry).where(
        KnowledgeEntry.project_id == project_id,
        KnowledgeEntry.superseded_by_id.is_(None),
    )
    if query:
        like = f"%{query}%"
        stmt = stmt.where(
            or_(KnowledgeEntry.title.ilike(like), KnowledgeEntry.body.ilike(like))
        )
    stmt = stmt.order_by(KnowledgeEntry.updated_at.desc())

    results: list[KnowledgeEntry] = []
    for entry in session.scalars(stmt):
        if tags and not set(tags) & set(entry.tags or []):
            continue
        if path and not any(path in p or p in path for p in (entry.related_paths or [])):
            continue
        results.append(entry)
        if len(results) >= limit:
            break
    return results


def update_knowledge(
    session: Session,
    member: Member,
    entry_id: str,
    title: str | None = None,
    body: str | None = None,
    tags: list[str] | None = None,
    related_paths: list[str] | None = None,
    supersede: bool = False,
) -> KnowledgeEntry:
    """Edit an entry in place, or (``supersede=True``) create a new entry that
    replaces it while preserving the original for history.
    """
    entry = session.get(KnowledgeEntry, entry_id)
    if entry is None or entry.project_id != member.project_id:
        raise ValueError(f"No knowledge entry '{entry_id}' in this project.")

    if supersede:
        replacement = add_knowledge(
            session,
            member,
            title=title if title is not None else entry.title,
            body=body if body is not None else entry.body,
            tags=tags if tags is not None else list(entry.tags or []),
            related_paths=related_paths
            if related_paths is not None
            else list(entry.related_paths or []),
        )
        entry.superseded_by_id = replacement.id
        return replacement

    if title is not None:
        entry.title = title
    if body is not None:
        entry.body = body
    if tags is not None:
        entry.tags = tags
    if related_paths is not None:
        entry.related_paths = related_paths
    entry.updated_at = utcnow()
    return entry
