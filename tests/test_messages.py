from __future__ import annotations

import pytest
from sqlalchemy import select

from claude_collab.db import session_scope
from claude_collab.models import Member
from claude_collab.services import messages as messages_svc


def _by_name(session):
    return {m.display_name: m for m in session.scalars(select(Member))}


def test_direct_message_then_read(members):
    with session_scope() as session:
        people = _by_name(session)
        messages_svc.send_message(
            session, people["Bob"], "Please review auth.py", to="Alice"
        )

    with session_scope() as session:
        alice = _by_name(session)["Alice"]
        items = messages_svc.inbox(session, alice)
        assert len(items) == 1
        assert items[0].from_name == "Bob"
        assert not items[0].is_broadcast
        assert not items[0].is_read
        msg_id = items[0].message.id

    with session_scope() as session:
        alice = _by_name(session)["Alice"]
        assert messages_svc.mark_read(session, alice, [msg_id]) == 1
        assert messages_svc.inbox(session, alice, unread_only=True) == []
        assert len(messages_svc.inbox(session, alice, unread_only=False)) == 1


def test_broadcast_reaches_others_not_self(members):
    with session_scope() as session:
        alice = _by_name(session)["Alice"]
        messages_svc.send_message(session, alice, "Standup in 5", to=None)

    with session_scope() as session:
        bob = _by_name(session)["Bob"]
        items = messages_svc.inbox(session, bob)
        assert len(items) == 1
        assert items[0].is_broadcast

    with session_scope() as session:
        alice = _by_name(session)["Alice"]
        # Sender does not receive their own broadcast.
        assert messages_svc.inbox(session, alice) == []


def test_unknown_recipient_raises(members):
    with session_scope() as session:
        alice = _by_name(session)["Alice"]
        with pytest.raises(ValueError):
            messages_svc.send_message(session, alice, "hi", to="Nobody")


def test_related_paths_roundtrip(members):
    with session_scope() as session:
        people = _by_name(session)
        messages_svc.send_message(
            session, people["Bob"], "see this", to="Alice", related_paths=["x.py"]
        )

    with session_scope() as session:
        alice = _by_name(session)["Alice"]
        item = messages_svc.inbox(session, alice)[0]
        assert item.message.context["related_paths"] == ["x.py"]
