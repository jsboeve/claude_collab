"""SQLAlchemy ORM models for claude-collab.

A single service instance can host multiple projects; a member's bearer token
scopes every operation to exactly one project, so tools never take a project id.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    """Naive UTC timestamp. All stored datetimes are naive UTC for portable
    comparisons across SQLite and Postgres."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(), default=utcnow)

    members: Mapped[list["Member"]] = relationship(back_populates="project")


class Member(Base):
    __tablename__ = "members"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    display_name: Mapped[str] = mapped_column(String(120))

    # token_prefix is the indexed lookup key; token_hash is sha256 of the full token.
    token_prefix: Mapped[str] = mapped_column(String(16), index=True)
    token_hash: Mapped[str] = mapped_column(String(64))

    current_status: Mapped[str] = mapped_column(String(200), default="")
    current_task: Mapped[str] = mapped_column(String(400), default="")
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime())
    created_at: Mapped[datetime] = mapped_column(DateTime(), default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime())

    project: Mapped[Project] = relationship(back_populates="members")

    __table_args__ = (
        Index("ix_members_project_name", "project_id", "display_name"),
    )


class Claim(Base):
    """A soft, advisory lock on a path. Never hard-blocks an edit."""

    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), index=True)

    path: Mapped[str] = mapped_column(String(500))
    kind: Mapped[str] = mapped_column(String(10), default="file")  # file | dir | glob
    note: Mapped[str] = mapped_column(String(400), default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime())
    released_at: Mapped[datetime | None] = mapped_column(DateTime())

    __table_args__ = (
        Index("ix_claims_project_path", "project_id", "path"),
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    from_member_id: Mapped[str] = mapped_column(ForeignKey("members.id"))
    # None => broadcast to the whole project.
    to_member_id: Mapped[str | None] = mapped_column(ForeignKey("members.id"), index=True)

    body: Mapped[str] = mapped_column(Text)
    context: Mapped[dict] = mapped_column(JSON, default=dict)  # related_paths, branch, ...
    thread_id: Mapped[str | None] = mapped_column(String(32), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(), default=utcnow)


class MessageRead(Base):
    __tablename__ = "message_reads"

    message_id: Mapped[str] = mapped_column(ForeignKey("messages.id"), primary_key=True)
    member_id: Mapped[str] = mapped_column(ForeignKey("members.id"), primary_key=True)
    read_at: Mapped[datetime] = mapped_column(DateTime(), default=utcnow)


class KnowledgeEntry(Base):
    __tablename__ = "knowledge_entries"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    author_member_id: Mapped[str] = mapped_column(ForeignKey("members.id"))

    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    tags: Mapped[list] = mapped_column(JSON, default=list)  # list[str]
    related_paths: Mapped[list] = mapped_column(JSON, default=list)  # list[str]

    created_at: Mapped[datetime] = mapped_column(DateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), default=utcnow, onupdate=utcnow
    )
    superseded_by_id: Mapped[str | None] = mapped_column(
        ForeignKey("knowledge_entries.id")
    )
