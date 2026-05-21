from __future__ import annotations

import pytest

from claude_collab.auth import CollabTokenVerifier, generate_token, hash_token, token_prefix
from claude_collab.db import session_scope
from claude_collab.models import utcnow
from claude_collab.services import admin


def test_token_hash_is_deterministic_and_prefixed():
    token = generate_token()
    assert token.startswith("ccol_")
    assert hash_token(token) == hash_token(token)
    assert token_prefix(token) == token[:12]


@pytest.mark.asyncio
async def test_verify_valid_token_returns_identity(members):
    alice_id, alice_token = members["Alice"]
    verifier = CollabTokenVerifier()
    access = await verifier.verify_token(alice_token)
    assert access is not None
    assert access.claims["member_id"] == alice_id
    assert access.client_id == alice_id


@pytest.mark.asyncio
async def test_verify_bad_token_rejected(members):
    verifier = CollabTokenVerifier()
    assert await verifier.verify_token("ccol_not-a-real-token") is None


@pytest.mark.asyncio
async def test_verify_revoked_token_rejected(project, members):
    _, slug = project
    alice_id, alice_token = members["Alice"]
    with session_scope() as session:
        proj = admin.get_project_by_slug(session, slug)
        admin.revoke_member(session, proj, "Alice")

    verifier = CollabTokenVerifier()
    assert await verifier.verify_token(alice_token) is None


@pytest.mark.asyncio
async def test_verify_updates_last_seen(members):
    alice_id, alice_token = members["Alice"]
    verifier = CollabTokenVerifier()
    before = utcnow()
    await verifier.verify_token(alice_token)
    from claude_collab.db import SessionLocal
    from claude_collab.models import Member

    with SessionLocal() as session:
        member = session.get(Member, alice_id)
        assert member.last_seen_at is not None
        assert member.last_seen_at >= before
