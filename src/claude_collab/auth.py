"""API-token authentication for the collaboration MCP server.

Each member is issued a single high-entropy bearer token of the form
``ccol_<random>``. Only its sha256 hash (plus a short prefix used as an indexed
lookup key) is stored. The token both identifies the member and scopes every
operation to that member's project, so MCP tools never accept a project id.
"""

from __future__ import annotations

import hashlib
import secrets

from fastmcp.server.auth import AccessToken, TokenVerifier
from fastmcp.server.dependencies import get_access_token
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import session_scope
from .models import Member, utcnow

TOKEN_PREFIX_LEN = 12


def generate_token() -> str:
    """Return a fresh, opaque member token."""
    return "ccol_" + secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def token_prefix(token: str) -> str:
    return token[:TOKEN_PREFIX_LEN]


def lookup_member(session: Session, token: str) -> Member | None:
    """Resolve a raw token to a non-revoked member, or None."""
    candidates = session.scalars(
        select(Member).where(Member.token_prefix == token_prefix(token))
    ).all()
    digest = hash_token(token)
    for member in candidates:
        if member.revoked_at is None and secrets.compare_digest(member.token_hash, digest):
            return member
    return None


class CollabTokenVerifier(TokenVerifier):
    """Validates a member bearer token against the database."""

    async def verify_token(self, token: str) -> AccessToken | None:
        with session_scope() as session:
            member = lookup_member(session, token)
            if member is None:
                return None
            # Heartbeat: every authenticated request marks the member active.
            member.last_seen_at = utcnow()
            return AccessToken(
                token=token,
                client_id=member.id,
                scopes=[],
                claims={"member_id": member.id, "project_id": member.project_id},
            )


def current_identity() -> tuple[str, str]:
    """Return ``(member_id, project_id)`` for the authenticated caller.

    Raises ``PermissionError`` if there is no authenticated token (should not
    happen when the server is configured with ``CollabTokenVerifier``).
    """
    access = get_access_token()
    if access is None:
        raise PermissionError("No authenticated member; a valid bearer token is required.")
    return access.claims["member_id"], access.claims["project_id"]
