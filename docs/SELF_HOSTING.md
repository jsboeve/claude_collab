# Self-hosting claude-collab

`claude-collab` is one small service. Run it anywhere reachable by your team (a VM, a small
container host, etc.) and hand each teammate a token.

## Option A: Docker (recommended)

```bash
git clone https://github.com/jsboeve/claude_collab.git
cd claude_collab

docker compose up -d                          # SQLite, persisted in ./data

# Create a project and mint tokens (run inside the container):
docker compose exec app claude-collab create-project "My Team"
docker compose exec app claude-collab add-member my-team "Alice"
docker compose exec app claude-collab add-member my-team "Bob"
```

The server now listens on port 8000 and serves MCP at `/mcp`. Put it behind a reverse proxy
(Caddy, nginx, Traefik) to terminate TLS so teammates connect over HTTPS.

### Using Postgres instead of SQLite

```bash
# Start the bundled Postgres and the app together:
docker compose --profile postgres up -d
```

Then set the app's database URL (uncomment the line in `docker-compose.yml`):

```yaml
environment:
  CLAUDE_COLLAB_DATABASE_URL: postgresql+psycopg://collab:collab@db:5432/claude_collab
```

## Option B: Bare Python

```bash
pip install ".[postgres]"          # omit [postgres] for SQLite-only

export CLAUDE_COLLAB_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/claude_collab
claude-collab create-project "My Team"
claude-collab add-member my-team "Alice"
claude-collab serve --host 0.0.0.0 --port 8000
```

## Configuration

All settings are environment variables prefixed `CLAUDE_COLLAB_` (see `.env.example`):

| Variable | Default | Meaning |
|----------|---------|---------|
| `CLAUDE_COLLAB_DATABASE_URL` | `sqlite:///./claude_collab.db` | SQLAlchemy URL (SQLite or Postgres) |
| `CLAUDE_COLLAB_HOST` | `0.0.0.0` | Bind host for `serve` |
| `CLAUDE_COLLAB_PORT` | `8000` | Bind port for `serve` |
| `CLAUDE_COLLAB_PRESENCE_TTL_MIN` | `15` | Minutes before a member is considered inactive |
| `CLAUDE_COLLAB_DEFAULT_CLAIM_TTL_MIN` | `120` | Default claim lifetime |

## Admin CLI reference

```
claude-collab init-db                         # create tables (also done automatically)
claude-collab create-project NAME [--slug]    # create a project
claude-collab add-member SLUG NAME            # add a member, print their token (once)
claude-collab list-members SLUG               # list members + activity
claude-collab revoke-token SLUG NAME|ID       # revoke a member's token
claude-collab serve [--host] [--port]         # run the MCP server
```

## Security notes

- Tokens are stored only as SHA-256 hashes; the raw token is shown once at creation.
- Always run behind HTTPS in production so bearer tokens aren't sent in cleartext.
- Revoke a token with `revoke-token` if a teammate leaves or a token leaks.
- A health check is exposed at `GET /health`.
