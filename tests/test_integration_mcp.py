"""End-to-end test: real HTTP server + token auth + MCP tool calls.

Mirrors the manual verification flow from the plan with two members.
"""

from __future__ import annotations

import httpx
import pytest
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport


def _client(base_url: str, token: str) -> Client:
    transport = StreamableHttpTransport(
        f"{base_url}/mcp", headers={"Authorization": f"Bearer {token}"}
    )
    return Client(transport)


def test_health_endpoint(base_url):
    resp = httpx.get(f"{base_url}/health", timeout=5)
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_unauthenticated_is_rejected(base_url):
    # Connecting without a bearer token fails (401 during initialization).
    with pytest.raises(Exception):
        async with Client(StreamableHttpTransport(f"{base_url}/mcp")) as client:
            await client.list_tools()


@pytest.mark.asyncio
async def test_full_collaboration_flow(base_url, members):
    _, alice_token = members["Alice"]
    _, bob_token = members["Bob"]

    async with _client(base_url, alice_token) as alice, _client(base_url, bob_token) as bob:
        # Tools are discoverable.
        names = {t.name for t in await alice.list_tools()}
        assert {"list_activity", "claim_paths", "send_message", "add_knowledge"} <= names

        # Alice claims a file with no conflict.
        res = await alice.call_tool("claim_paths", {"paths": ["src/app.py"], "note": "refactor"})
        assert res.data["conflicts"] == []
        assert res.data["claimed"][0]["path"] == "src/app.py"

        # Bob claiming the same file sees Alice's claim as a conflict.
        res = await bob.call_tool("claim_paths", {"paths": ["src/app.py"]})
        assert len(res.data["conflicts"]) == 1
        assert res.data["conflicts"][0]["held_by"] == "Alice"

        # Activity shows both members active and the claims.
        activity = (await alice.call_tool("list_activity", {})).data
        assert {m["name"] for m in activity["active_members"]} == {"Alice", "Bob"}
        assert len(activity["active_claims"]) >= 1

        # Bob sends Alice a handoff; Alice reads it then marks it read.
        await bob.call_tool("send_message", {"to": "Alice", "body": "Took over src/app.py"})
        inbox = (await alice.call_tool("inbox", {})).data["messages"]
        assert len(inbox) == 1
        assert inbox[0]["from"] == "Bob"
        await alice.call_tool("mark_read", {"message_ids": [inbox[0]["id"]]})
        assert (await alice.call_tool("inbox", {})).data["messages"] == []

        # Knowledge round-trips and is searchable by the other member.
        await alice.call_tool(
            "add_knowledge",
            {"title": "Run tests with pytest", "body": "use the venv", "tags": ["test"]},
        )
        hits = (await bob.call_tool("search_knowledge", {"query": "pytest"})).data["entries"]
        assert len(hits) == 1
        assert hits[0]["title"] == "Run tests with pytest"
