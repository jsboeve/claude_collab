# claude-collab

A small, open-source [MCP](https://modelcontextprotocol.io) server that lets teammates who
each use **Claude Code** collaborate on the same project. When several people run independent
Claude sessions against one codebase, they normally can't see each other — so they edit the
same files at once, rediscover the same things, and lose context between sessions.

`claude-collab` gives every session a shared, lightweight backchannel:

- **Edit-conflict awareness** — see who's active and what files they've *claimed* before you edit.
- **Shared knowledge base** — pool learnings, decisions and gotchas so every teammate's Claude benefits.
- **Async messages & handoffs** — leave notes a teammate's Claude session picks up later.

It runs as a **single self-hostable service** that exposes a remote MCP endpoint over HTTP.
Each teammate connects with a bearer token. No accounts, no SaaS required.

## How it works

```
Claude Code (Alice) ─┐
Claude Code (Bob)   ─┼─ HTTPS + bearer token ─► claude-collab ─► SQLite / Postgres
Claude Code (Carol) ─┘        (FastMCP /mcp)
```

A member's token identifies them *and* their project, so every tool call is automatically
scoped — Claude never has to pass a project or user id.

## Quick start (local)

```bash
pip install -e .

claude-collab create-project "My Team"          # -> slug: my-team
claude-collab add-member my-team "Alice"         # prints Alice's token (once!)
claude-collab add-member my-team "Bob"           # prints Bob's token
claude-collab serve                              # http://0.0.0.0:8000/mcp
```

Then each teammate registers the server with Claude Code:

```bash
claude mcp add --transport http claude-collab http://YOUR_HOST:8000/mcp \
  --header "Authorization: Bearer <your-token>"
```

See **[docs/USAGE.md](docs/USAGE.md)** for the recommended `CLAUDE.md` snippet that gets
Claude to actually use these tools, and **[docs/SELF_HOSTING.md](docs/SELF_HOSTING.md)** for
Docker / Postgres deployment.

## MCP tools

| Tool | Purpose |
|------|---------|
| `list_activity` | Who's active and which paths they've claimed |
| `claim_paths` / `release_paths` | Announce/clear soft (advisory) claims on files |
| `update_status` | Set your status / current task |
| `send_message` / `inbox` / `mark_read` | Async direct or broadcast messages |
| `add_knowledge` / `search_knowledge` / `update_knowledge` | Shared, searchable knowledge base |

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT — see [LICENSE](LICENSE).
