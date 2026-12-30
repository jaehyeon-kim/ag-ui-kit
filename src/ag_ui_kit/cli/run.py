"""`ag-ui-kit run`: a chat with an agent in the terminal."""

from typing import Annotated

import typer

from ag_ui_kit.cli._common import check_address, refuse
from ag_ui_kit.client.errors import MissingExtraError

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Chat with an agent on this computer[/dim]\n
  $ [bold cyan]ag-ui-kit run http://127.0.0.1:8000/[/bold cyan]
"""


def register(app: typer.Typer) -> None:
    """Add the `run` command to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.command("run", rich_help_panel="Chat", epilog=_EPILOG)(_run)


# Each command is private: typer shows its docstring as the help text, so it carries no Args
# section, and register() gives the command its name
def _run(
    url: Annotated[
        str,
        typer.Argument(
            help="Address of the agent's AG-UI endpoint, with http:// or https://.",
            metavar="URL",
        ),
    ],
    times: Annotated[
        bool,
        typer.Option("--times", help="Show when each message was written."),
    ] = False,
    notices: Annotated[
        bool,
        typer.Option(
            help="Ring and mark the title of the window when an answer is ready while "
            "the user looks at another one."
        ),
    ] = True,
) -> None:
    """Chat with the AG-UI agent at URL in the terminal.

    Messages, tool calls and approvals of any agent are shown. Cards for
    its results and its state need a few lines of Python, with
    ag_ui_kit.terminal.run. Needs the terminal extra.
    """
    check_address(url)
    try:
        from ag_ui_kit import terminal
    except MissingExtraError:
        refuse(str(MissingExtraError("ag-ui-kit run", "terminal")))
    terminal.run(url, times=times, notices=notices)
