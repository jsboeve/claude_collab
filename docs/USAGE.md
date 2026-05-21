# Using claude-collab from Claude Code

This guide is for **teammates** joining a project that already has a running
`claude-collab` server. You only need two things from whoever runs the server:

1. The server URL (e.g. `https://collab.your-team.dev/mcp`)
2. Your personal bearer token (looks like `ccol_…`)

## 1. Register the server

```bash
claude mcp add --transport http claude-collab https://collab.your-team.dev/mcp \
  --header "Authorization: Bearer ccol_your_token_here"
```

To keep your token out of shell history / config files, store it in an environment
variable and reference it:

```bash
export CLAUDE_COLLAB_TOKEN=ccol_your_token_here
claude mcp add --transport http claude-collab https://collab.your-team.dev/mcp \
  --header "Authorization: Bearer ${CLAUDE_COLLAB_TOKEN}"
```

Verify it connected:

```bash
claude mcp list
```

## 2. Tell Claude to use it

The collaboration tools only help if Claude actually calls them. Add a snippet like this to
your project's **`CLAUDE.md`** (commit it so the whole team shares it):

```markdown
## Team collaboration (claude-collab)

This project uses the `claude-collab` MCP server so we don't step on each other.

- At the **start of a session**, call `inbox` to read handoffs/messages, and
  `list_activity` to see who is working on what.
- **Before editing files**, call `claim_paths` with the paths you're about to change.
  If the response lists `conflicts` (a teammate already claimed a path), tell me before
  proceeding.
- When you finish with files or hand off, call `release_paths`.
- When you learn something non-obvious about this codebase (a build quirk, a decision,
  where something lives), record it with `add_knowledge`. Before investigating something
  unfamiliar, try `search_knowledge` first.
- Use `send_message` to leave a teammate a note or question; set `to` to their name, or
  omit it to broadcast to the team.
```

## What the tools do

- **`list_activity`** — active teammates (with status/task) and all active file claims.
- **`claim_paths(paths, note?, ttl_minutes?)`** — advisory claim; returns conflicting claims
  held by others. Never blocks anyone — it's about visibility.
- **`release_paths(paths?)`** — release some/all of your claims.
- **`update_status(status, task?)`** — broadcast what you're focused on.
- **`send_message(body, to?, related_paths?, thread_id?)`** — async note; `to` omitted = broadcast.
- **`inbox(unread_only?, limit?)`** / **`mark_read(message_ids)`** — read and clear messages.
- **`add_knowledge` / `search_knowledge` / `update_knowledge`** — the shared knowledge base.

Claims are **advisory**: they never prevent an edit. Their value is letting your session
warn you that a teammate is already in a file.
