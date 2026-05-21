"""Presence and soft file-claim tools."""

from __future__ import annotations

from ..config import get_settings
from ..services import claims as claims_svc
from ..services import presence as presence_svc
from . import acting_member, claim_dict


def list_activity() -> dict:
    """Show which teammates are currently active on this project and what files
    they have claimed.

    Call this at the START of a working session, and again before making large
    changes, so you can avoid editing files a teammate is already working on.
    Returns active members (with their status/current task) and all active file
    claims. If a path you intend to edit appears here under another member, tell
    the user before proceeding.
    """
    settings = get_settings()
    with acting_member() as (session, member):
        members = presence_svc.active_members(
            session, member.project_id, settings.presence_ttl_min
        )
        active = claims_svc.active_claims(session, member.project_id)
        return {
            "you": member.display_name,
            "active_members": [
                {
                    "name": m.display_name,
                    "status": m.current_status,
                    "task": m.current_task,
                    "is_you": m.id == member.id,
                }
                for m in members
            ],
            "active_claims": [claim_dict(session, c) for c in active],
        }


def claim_paths(paths: list[str], note: str = "", ttl_minutes: int = 0) -> dict:
    """Announce that you are about to work on one or more files or directories.

    Call this BEFORE editing files so teammates' sessions can see you're working
    on them. Claims are advisory (they never block anyone) and expire after
    ``ttl_minutes``. The response includes ``conflicts``: active claims that
    other teammates already hold on the same paths. If ``conflicts`` is
    non-empty, surface it to the user before editing.

    Args:
        paths: Repo-relative paths (files or directories) you intend to edit.
        note: Optional short note about what you're doing (shown to teammates).
        ttl_minutes: How long the claim lasts; 0 uses the server default.
    """
    settings = get_settings()
    ttl = ttl_minutes or settings.default_claim_ttl_min
    with acting_member() as (session, member):
        created, conflicts = claims_svc.claim_paths(
            session, member, paths, note=note, ttl_minutes=ttl
        )
        # Flush so generated ids/paths are populated for serialization.
        session.flush()
        return {
            "claimed": [{"path": c.path, "expires_at": c.expires_at.isoformat() + "Z"} for c in created],
            "conflicts": [claim_dict(session, c) for c in conflicts],
        }


def release_paths(paths: list[str] | None = None) -> dict:
    """Release file claims you previously made (e.g. when you finish editing or
    hand off). Pass specific ``paths`` to release just those, or omit to release
    all of your active claims.
    """
    with acting_member() as (session, member):
        count = claims_svc.release_paths(session, member, paths)
        return {"released": count}


def update_status(status: str, task: str = "") -> dict:
    """Update your presence so teammates know what you're focused on.

    Args:
        status: Short status, e.g. "online", "reviewing PR", "away".
        task: Optional description of the task you're currently working on.
    """
    with acting_member() as (session, member):
        presence_svc.set_status(session, member, status, task)
        return {"status": member.current_status, "task": member.current_task}
