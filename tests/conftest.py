"""Test fixtures.

Points the service at a throwaway SQLite file (env var set *before* importing
the package so the cached settings/engine use it) and resets the schema between
tests. Also provides an in-process uvicorn server for HTTP/auth integration tests.
"""

from __future__ import annotations

import os
import pathlib
import socket
import tempfile
import threading
import time

import pytest

_DB_FILE = pathlib.Path(tempfile.gettempdir()) / "claude_collab_test.db"
_DB_FILE.unlink(missing_ok=True)
os.environ["CLAUDE_COLLAB_DATABASE_URL"] = f"sqlite:///{_DB_FILE.as_posix()}"

from claude_collab.db import Base, engine, session_scope  # noqa: E402
from claude_collab.services import admin  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    """Reset the schema before each test for isolation."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def project():
    with session_scope() as session:
        proj = admin.create_project(session, "Demo Project")
        return proj.id, proj.slug


@pytest.fixture
def members(project):
    """Create Alice and Bob; return {name: (member_id, token)}."""
    project_id, slug = project
    out = {}
    with session_scope() as session:
        proj = admin.get_project_by_slug(session, slug)
        for name in ("Alice", "Bob"):
            member, token = admin.add_member(session, proj, name)
            out[name] = (member.id, token)
    return out


def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="session")
def base_url():
    """Run the MCP server in a background thread; yield its base URL."""
    import uvicorn

    from claude_collab.server import app

    class _Server(uvicorn.Server):
        def install_signal_handlers(self) -> None:  # don't hijack signals in a thread
            pass

    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = _Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("Test server failed to start")

    yield f"http://127.0.0.1:{port}"

    server.should_exit = True
    thread.join(timeout=5)
