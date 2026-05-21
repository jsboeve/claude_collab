"""MCP tool definitions.

Tools are plain annotated functions (their docstrings become the descriptions
Claude reads). They are registered on the FastMCP instance in ``server.py``.
Each tool resolves the caller from the verified bearer token, so no tool takes
a project or member id.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session

from ..auth import current_identity
from ..db import session_scope
from ..models import Claim, KnowledgeEntry, Member, Message
from ..services import presence as presence_svc


@contextmanager
def acting_member() -> Iterator[tuple[Session, Member]]:
    """Open a transactional session and yield ``(session, member)`` for the
    authenticated caller, refreshing their presence heartbeat."""
    member_id, _project_id = current_identity()
    with session_scope() as session:
        member = session.get(Member, member_id)
        if member is None:
            raise PermissionError("Authenticated member no longer exists.")
        presence_svc.touch(session, member)
        yield session, member


def _iso(dt) -> str | None:
    return dt.isoformat() + "Z" if dt is not None else None


def claim_dict(session: Session, claim: Claim) -> dict:
    owner = session.get(Member, claim.member_id)
    return {
        "id": claim.id,
        "path": claim.path,
        "kind": claim.kind,
        "note": claim.note,
        "held_by": owner.display_name if owner else "unknown",
        "expires_at": _iso(claim.expires_at),
    }


def message_dict(item) -> dict:
    msg: Message = item.message
    return {
        "id": msg.id,
        "from": item.from_name,
        "broadcast": item.is_broadcast,
        "body": msg.body,
        "related_paths": (msg.context or {}).get("related_paths", []),
        "thread_id": msg.thread_id,
        "read": item.is_read,
        "sent_at": _iso(msg.created_at),
    }


def knowledge_dict(entry: KnowledgeEntry) -> dict:
    return {
        "id": entry.id,
        "title": entry.title,
        "body": entry.body,
        "tags": entry.tags or [],
        "related_paths": entry.related_paths or [],
        "updated_at": _iso(entry.updated_at),
    }
