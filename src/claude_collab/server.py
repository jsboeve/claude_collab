"""FastMCP server: registers collaboration tools behind token auth and exposes
a Streamable-HTTP app for remote Claude Code clients.

Stateless HTTP is used so every request re-verifies its bearer token (fresh
identity per call) and the server scales horizontally without sticky sessions.
"""

from __future__ import annotations

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from .auth import CollabTokenVerifier
from .db import init_db
from .tools import knowledge, messages, presence

INSTRUCTIONS = """\
claude-collab lets teammates who each use Claude Code collaborate on one project.
At the start of a session, call `inbox` to read handoffs and `list_activity` to
see who's working where. Before editing files, call `claim_paths` and surface any
conflicts to the user. Record non-obvious findings with `add_knowledge`, and
search it with `search_knowledge` before investigating something yourself.
"""

TOOLS = [
    presence.list_activity,
    presence.claim_paths,
    presence.release_paths,
    presence.update_status,
    messages.send_message,
    messages.inbox,
    messages.mark_read,
    knowledge.add_knowledge,
    knowledge.search_knowledge,
    knowledge.update_knowledge,
]


def build_server() -> FastMCP:
    mcp = FastMCP(
        name="claude-collab",
        instructions=INSTRUCTIONS,
        auth=CollabTokenVerifier(),
    )
    for tool in TOOLS:
        mcp.tool(tool)

    @mcp.custom_route("/health", methods=["GET"])
    async def health(_request: Request) -> JSONResponse:  # noqa: ANN202
        return JSONResponse({"status": "ok"})

    return mcp


mcp = build_server()


def create_http_app():
    """Build the ASGI app. Ensures tables exist before serving."""
    init_db()
    return mcp.http_app(stateless_http=True)


# Importable ASGI app for `uvicorn claude_collab.server:app`.
app = create_http_app()
