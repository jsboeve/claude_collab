"""Presence: heartbeats, status, and listing recently-active teammates."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Member, utcnow


def touch(session: Session, member: Member) -> None:
    """Record that the member is active right now."""
    member.last_seen_at = utcnow()


def set_status(session: Session, member: Member, status: str, task: str = "") -> Member:
    member.current_status = status
    member.current_task = task
    touch(session, member)
    return member


def active_members(session: Session, project_id: str, ttl_min: int) -> list[Member]:
    """Members in the project seen within the TTL window, most-recent first."""
    cutoff = utcnow() - timedelta(minutes=ttl_min)
    return list(
        session.scalars(
            select(Member)
            .where(
                Member.project_id == project_id,
                Member.revoked_at.is_(None),
                Member.last_seen_at.is_not(None),
                Member.last_seen_at >= cutoff,
            )
            .order_by(Member.last_seen_at.desc())
        )
    )
