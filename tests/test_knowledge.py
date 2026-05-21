from __future__ import annotations

from sqlalchemy import select

from claude_collab.db import session_scope
from claude_collab.models import Member
from claude_collab.services import knowledge as knowledge_svc


def _alice(session):
    return session.scalars(select(Member).where(Member.display_name == "Alice")).one()


def test_add_and_search_by_query(members):
    with session_scope() as session:
        alice = _alice(session)
        knowledge_svc.add_knowledge(
            session, alice, "Build needs Node 20", "Use nvm use 20 before npm ci."
        )

    with session_scope() as session:
        alice = _alice(session)
        hits = knowledge_svc.search_knowledge(session, alice.project_id, query="Node")
        assert len(hits) == 1
        assert "Node 20" in hits[0].title
        # Non-matching query returns nothing.
        assert knowledge_svc.search_knowledge(session, alice.project_id, query="zzz") == []


def test_filter_by_tag_and_path(members):
    with session_scope() as session:
        alice = _alice(session)
        knowledge_svc.add_knowledge(
            session, alice, "Auth flow", "tokens in auth.py",
            tags=["auth"], related_paths=["src/auth.py"],
        )
        knowledge_svc.add_knowledge(
            session, alice, "DB notes", "sqlite default", tags=["db"]
        )

    with session_scope() as session:
        alice = _alice(session)
        assert len(knowledge_svc.search_knowledge(session, alice.project_id, tags=["auth"])) == 1
        assert len(knowledge_svc.search_knowledge(session, alice.project_id, path="src/auth.py")) == 1
        assert knowledge_svc.search_knowledge(session, alice.project_id, tags=["nope"]) == []


def test_update_in_place(members):
    with session_scope() as session:
        alice = _alice(session)
        entry = knowledge_svc.add_knowledge(session, alice, "T", "old body")
        entry_id = entry.id

    with session_scope() as session:
        alice = _alice(session)
        knowledge_svc.update_knowledge(session, alice, entry_id, body="new body")

    with session_scope() as session:
        alice = _alice(session)
        hits = knowledge_svc.search_knowledge(session, alice.project_id, query="new body")
        assert len(hits) == 1


def test_supersede_creates_replacement_and_hides_original(members):
    with session_scope() as session:
        alice = _alice(session)
        original = knowledge_svc.add_knowledge(session, alice, "Decision", "use X")
        original_id = original.id

    with session_scope() as session:
        alice = _alice(session)
        knowledge_svc.update_knowledge(
            session, alice, original_id, body="use Y instead", supersede=True
        )

    with session_scope() as session:
        alice = _alice(session)
        # Search returns only the current (non-superseded) entry.
        hits = knowledge_svc.search_knowledge(session, alice.project_id)
        assert len(hits) == 1
        assert hits[0].body == "use Y instead"
