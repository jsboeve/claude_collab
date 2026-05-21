from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

from claude_collab.db import session_scope
from claude_collab.models import Claim, Member, utcnow
from claude_collab.services import claims as claims_svc


def _members(session):
    return {m.display_name: m for m in session.scalars(select(Member))}


def test_claim_then_conflict_then_release(members):
    with session_scope() as session:
        people = _members(session)
        alice, bob = people["Alice"], people["Bob"]

        created, conflicts = claims_svc.claim_paths(session, alice, ["src/app.py"])
        assert [c.path for c in created] == ["src/app.py"]
        assert conflicts == []

    # Bob claims the same path -> Alice's claim is reported as a conflict.
    with session_scope() as session:
        people = _members(session)
        bob = people["Bob"]
        created, conflicts = claims_svc.claim_paths(session, bob, ["src/app.py"])
        assert len(conflicts) == 1
        assert conflicts[0].member_id == people["Alice"].id

    # Alice releases; Bob then sees no conflict.
    with session_scope() as session:
        people = _members(session)
        alice = people["Alice"]
        assert claims_svc.release_paths(session, alice, ["src/app.py"]) == 1

    with session_scope() as session:
        people = _members(session)
        bob = people["Bob"]
        # Re-claim by Bob: only Bob's own (refreshed) claim active, no conflict.
        _, conflicts = claims_svc.claim_paths(session, bob, ["src/app.py"])
        assert conflicts == []


def test_path_normalization_unifies_separators(members):
    with session_scope() as session:
        people = _members(session)
        alice, bob = people["Alice"], people["Bob"]
        claims_svc.claim_paths(session, alice, ["src\\app.py"])

    with session_scope() as session:
        people = _members(session)
        bob = people["Bob"]
        _, conflicts = claims_svc.claim_paths(session, bob, ["./src/app.py"])
        assert len(conflicts) == 1


def test_expired_claim_is_not_a_conflict(members):
    with session_scope() as session:
        people = _members(session)
        alice = people["Alice"]
        # Manually insert an already-expired claim for Alice.
        session.add(
            Claim(
                project_id=alice.project_id,
                member_id=alice.id,
                path="src/old.py",
                expires_at=utcnow() - timedelta(minutes=1),
            )
        )

    with session_scope() as session:
        people = _members(session)
        bob = people["Bob"]
        _, conflicts = claims_svc.claim_paths(session, bob, ["src/old.py"])
        assert conflicts == []


def test_reclaiming_own_path_refreshes_not_duplicates(members):
    with session_scope() as session:
        people = _members(session)
        alice = people["Alice"]
        claims_svc.claim_paths(session, alice, ["a.py"], ttl_minutes=10)
        claims_svc.claim_paths(session, alice, ["a.py"], ttl_minutes=60, note="wip")

    with session_scope() as session:
        active = claims_svc.active_claims(session, _members(session)["Alice"].project_id)
        a_claims = [c for c in active if c.path == "a.py"]
        assert len(a_claims) == 1
        assert a_claims[0].note == "wip"


def test_release_all(members):
    with session_scope() as session:
        people = _members(session)
        alice = people["Alice"]
        claims_svc.claim_paths(session, alice, ["a.py", "b.py", "c.py"])

    with session_scope() as session:
        alice = _members(session)["Alice"]
        assert claims_svc.release_paths(session, alice, None) == 3
        assert claims_svc.active_claims(session, alice.project_id) == []
