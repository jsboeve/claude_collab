"""Admin command-line interface for self-hosting claude-collab.

Used by whoever runs the server to create the database, define a project, and
mint per-teammate tokens. Teammates themselves only need the token + the
``claude mcp add`` command (see docs/USAGE.md).
"""

from __future__ import annotations

import typer

from .config import get_settings
from .db import init_db, session_scope
from .services import admin

app = typer.Typer(
    add_completion=False,
    help="Admin CLI for the claude-collab MCP server.",
    no_args_is_help=True,
)


@app.command("init-db")
def init_db_cmd() -> None:
    """Create database tables (idempotent)."""
    init_db()
    typer.echo(f"Database ready at {get_settings().database_url}")


@app.command("create-project")
def create_project_cmd(
    name: str = typer.Argument(..., help="Human-readable project name."),
    slug: str = typer.Option(None, help="URL-safe id; derived from name if omitted."),
) -> None:
    """Create a new collaboration project."""
    init_db()
    with session_scope() as session:
        project = admin.create_project(session, name, slug=slug)
        typer.echo(f"Created project '{project.name}' (slug: {project.slug})")


@app.command("add-member")
def add_member_cmd(
    project_slug: str = typer.Argument(..., help="Slug of the project."),
    display_name: str = typer.Argument(..., help="Teammate's display name."),
) -> None:
    """Add a teammate and print their bearer token (shown only once)."""
    init_db()
    with session_scope() as session:
        project = admin.get_project_by_slug(session, project_slug)
        member, token = admin.add_member(session, project, display_name)
        member_id = member.id
    typer.echo(f"Added '{display_name}' to '{project_slug}' (member id: {member_id})")
    typer.echo("")
    typer.secho("  Bearer token (store securely - it will not be shown again):", fg="yellow")
    typer.secho(f"  {token}", fg="green", bold=True)


@app.command("list-members")
def list_members_cmd(
    project_slug: str = typer.Argument(..., help="Slug of the project."),
) -> None:
    """List members of a project."""
    init_db()
    with session_scope() as session:
        project = admin.get_project_by_slug(session, project_slug)
        members = admin.list_members(session, project)
        if not members:
            typer.echo("(no members yet)")
            return
        for m in members:
            state = "REVOKED" if m.revoked_at else "active"
            seen = m.last_seen_at.isoformat() if m.last_seen_at else "never"
            typer.echo(f"  {m.display_name:20} {state:8} last seen: {seen}  id={m.id}")


@app.command("revoke-token")
def revoke_token_cmd(
    project_slug: str = typer.Argument(..., help="Slug of the project."),
    member: str = typer.Argument(..., help="Member display name or id."),
) -> None:
    """Revoke a member's token."""
    init_db()
    with session_scope() as session:
        project = admin.get_project_by_slug(session, project_slug)
        revoked = admin.revoke_member(session, project, member)
        typer.echo(f"Revoked token for '{revoked.display_name}'.")


@app.command("serve")
def serve_cmd(
    host: str = typer.Option(None, help="Bind host (default from config)."),
    port: int = typer.Option(None, help="Bind port (default from config)."),
) -> None:
    """Run the MCP server over Streamable HTTP."""
    import uvicorn

    settings = get_settings()
    init_db()
    typer.echo(
        f"Serving claude-collab MCP at http://{host or settings.host}:{port or settings.port}/mcp"
    )
    uvicorn.run(
        "claude_collab.server:app",
        host=host or settings.host,
        port=port or settings.port,
    )


if __name__ == "__main__":
    app()
