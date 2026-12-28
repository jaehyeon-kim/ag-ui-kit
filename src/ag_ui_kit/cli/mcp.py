"""`ag-ui-kit mcp`: serves the commands as MCP tools on standard input and output."""

from typing import Annotated

import typer

from ag_ui_kit.cli._common import refuse
from ag_ui_kit.client.errors import MissingExtraError

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Serve the tools that only read, as an MCP client starts the server[/dim]\n
  $ [bold cyan]ag-ui-kit mcp[/bold cyan]\n\n
  [dim]# Also let check_stream post a message to a live agent[/dim]\n
  $ [bold cyan]ag-ui-kit mcp --allow-changes[/bold cyan]
"""


def register(app: typer.Typer) -> None:
    """Add the `mcp` command to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.command("mcp", rich_help_panel="Assistants", epilog=_EPILOG)(_mcp)


def _mcp(
    allow_changes: Annotated[
        bool,
        typer.Option(
            "--allow-changes",
            help="Also let check_stream post a message to a live agent, which then runs its "
            "tools and may call a paid model.",
        ),
    ] = False,
) -> None:
    """Serve the commands as tools to an AI assistant.

    An MCP client starts the server as a process and exchanges messages
    with it over its standard input and output. Each tool returns the
    document that its command prints with --json. Needs the mcp extra.
    """
    try:
        from ag_ui_kit.mcp_server import build_server
    except MissingExtraError:
        refuse(str(MissingExtraError("ag-ui-kit mcp", "mcp")))
    build_server(allow_changes).run()
