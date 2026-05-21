"""Async message / handoff tools."""

from __future__ import annotations

from ..services import messages as messages_svc
from . import acting_member, message_dict


def send_message(
    body: str,
    to: str | None = None,
    related_paths: list[str] | None = None,
    thread_id: str | None = None,
) -> dict:
    """Leave an async note or handoff for a teammate's Claude session to pick up
    later. Use this to share context, ask a question, or hand off work.

    Args:
        body: The message text.
        to: Teammate's name to address it to. Omit to broadcast to the whole team.
        related_paths: Optional repo-relative paths this message is about.
        thread_id: Optional id to group a reply with an earlier message.
    """
    with acting_member() as (session, member):
        message = messages_svc.send_message(
            session, member, body, to=to, related_paths=related_paths, thread_id=thread_id
        )
        return {
            "id": message.id,
            "to": to or "everyone",
            "thread_id": message.thread_id or message.id,
        }


def inbox(unread_only: bool = True, limit: int = 20) -> dict:
    """Read messages teammates have sent you (direct or broadcast).

    Call this at the start of a session to pick up handoffs and questions. By
    default returns only unread messages; pass ``unread_only=False`` for history.
    After acting on messages, call ``mark_read`` with their ids.
    """
    with acting_member() as (session, member):
        items = messages_svc.inbox(session, member, unread_only=unread_only, limit=limit)
        return {"messages": [message_dict(i) for i in items]}


def mark_read(message_ids: list[str]) -> dict:
    """Mark messages as read so they stop appearing in your unread inbox."""
    with acting_member() as (session, member):
        count = messages_svc.mark_read(session, member, message_ids)
        return {"marked_read": count}
