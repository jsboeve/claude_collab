"""Shared knowledge-base tools."""

from __future__ import annotations

from ..services import knowledge as knowledge_svc
from . import acting_member, knowledge_dict


def add_knowledge(
    title: str,
    body: str,
    tags: list[str] | None = None,
    related_paths: list[str] | None = None,
) -> dict:
    """Record a learning, decision, gotcha, or convention about this codebase so
    every teammate's Claude session can benefit from it.

    Add an entry whenever you discover something non-obvious that future sessions
    would waste time rediscovering (e.g. "auth tokens are validated in auth.py",
    "the build requires Node 20", "we decided to use sync SQLAlchemy").

    Args:
        title: Short, searchable headline.
        body: The full explanation.
        tags: Optional labels for filtering (e.g. ["build", "auth"]).
        related_paths: Optional repo-relative paths this knowledge concerns.
    """
    with acting_member() as (session, member):
        entry = knowledge_svc.add_knowledge(
            session, member, title, body, tags=tags, related_paths=related_paths
        )
        return knowledge_dict(entry)


def search_knowledge(
    query: str = "",
    tags: list[str] | None = None,
    path: str | None = None,
    limit: int = 10,
) -> dict:
    """Search the team's shared knowledge base before investigating something
    yourself — a teammate may have already documented it.

    Args:
        query: Text to match against entry titles and bodies.
        tags: Only return entries having at least one of these tags.
        path: Only return entries whose related paths overlap this path.
        limit: Maximum number of entries to return.
    """
    with acting_member() as (session, member):
        entries = knowledge_svc.search_knowledge(
            session, member.project_id, query=query, tags=tags, path=path, limit=limit
        )
        return {"entries": [knowledge_dict(e) for e in entries]}


def update_knowledge(
    entry_id: str,
    title: str | None = None,
    body: str | None = None,
    tags: list[str] | None = None,
    related_paths: list[str] | None = None,
    supersede: bool = False,
) -> dict:
    """Update a knowledge entry. By default edits it in place; set
    ``supersede=True`` to create a replacement entry while keeping the original
    for history (use this when a decision changes materially).
    """
    with acting_member() as (session, member):
        entry = knowledge_svc.update_knowledge(
            session,
            member,
            entry_id,
            title=title,
            body=body,
            tags=tags,
            related_paths=related_paths,
            supersede=supersede,
        )
        return knowledge_dict(entry)
