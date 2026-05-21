"""Async messages and handoffs between teammates, with unread tracking."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..models import Member, Message, MessageRead, utcnow
from .admin import _resolve_member


@dataclass
class InboxItem:
    message: Message
    from_name: str
    is_broadcast: bool
    is_read: bool


def send_message(
    session: Session,
    member: Member,
    body: str,
    to: str | None = None,
    related_paths: list[str] | None = None,
    thread_id: str | None = None,
) -> Message:
    """Send a message. ``to`` is a member id/display name; ``None`` broadcasts.

    Raises ``ValueError`` if a named recipient cannot be resolved.
    """
    to_member_id: str | None = None
    if to is not None:
        recipient = _resolve_member(session, member.project_id, to)
        if recipient is None:
            raise ValueError(f"No teammate named '{to}' in this project.")
        to_member_id = recipient.id

    message = Message(
        project_id=member.project_id,
        from_member_id=member.id,
        to_member_id=to_member_id,
        body=body,
        context={"related_paths": related_paths or []},
        thread_id=thread_id,
    )
    session.add(message)
    session.flush()
    return message


def inbox(
    session: Session, member: Member, unread_only: bool = True, limit: int = 20
) -> list[InboxItem]:
    """Messages addressed to the member or broadcast, newest first.

    A member's own broadcasts are excluded from their inbox.
    """
    read_ids = set(
        session.scalars(
            select(MessageRead.message_id).where(MessageRead.member_id == member.id)
        )
    )
    rows = session.scalars(
        select(Message)
        .where(
            Message.project_id == member.project_id,
            Message.from_member_id != member.id,
            or_(
                Message.to_member_id == member.id,
                Message.to_member_id.is_(None),  # broadcast
            ),
        )
        .order_by(Message.created_at.desc())
    ).all()

    names = {m.id: m.display_name for m in session.scalars(select(Member))}
    items: list[InboxItem] = []
    for msg in rows:
        is_read = msg.id in read_ids
        if unread_only and is_read:
            continue
        items.append(
            InboxItem(
                message=msg,
                from_name=names.get(msg.from_member_id, "unknown"),
                is_broadcast=msg.to_member_id is None,
                is_read=is_read,
            )
        )
        if len(items) >= limit:
            break
    return items


def mark_read(session: Session, member: Member, message_ids: list[str]) -> int:
    """Mark messages read for this member. Returns count newly marked."""
    already = set(
        session.scalars(
            select(MessageRead.message_id).where(
                MessageRead.member_id == member.id,
                MessageRead.message_id.in_(message_ids),
            )
        )
    )
    now = utcnow()
    marked = 0
    for mid in message_ids:
        if mid in already:
            continue
        session.add(MessageRead(message_id=mid, member_id=member.id, read_at=now))
        marked += 1
    return marked
