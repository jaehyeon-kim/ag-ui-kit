"""The `ag-ui-kit` command.

Each command lives in its own module, which parses the arguments and calls the package. A
module imports a toolkit only when its command runs, so every command shows its help after a
plain install.
"""

import io
import sys
from typing import Annotated

import typer

from ag_ui_kit.cli import (
    apps,
    ask,
    check,
    examples,
    export,
    gallery,
    mcp,
    run,
    serve,
    validate,
    widgets,
)

app = typer.Typer(
    help="Chat with an AG-UI agent in the terminal or in a browser, and check its cards "
    "and its stream.",
    no_args_is_help=True,
    add_completion=False,
    # A traceback with the values of a function could show a password
    pretty_exceptions_show_locals=False,
    epilog="""
[bold underline]Examples:[/bold underline]\n
  [dim]# Chat with the agent at an address[/dim]\n
  $ [bold cyan]ag-ui-kit run http://127.0.0.1:8000/[/bold cyan]\n\n
  [dim]# Serve the same chat for a browser[/dim]\n
  $ [bold cyan]ag-ui-kit serve http://127.0.0.1:8000/[/bold cyan]\n\n
  [dim]# Ask one question from a script[/dim]\n
  $ [bold cyan]ag-ui-kit ask http://127.0.0.1:8000/ "Which orders are late?"[/bold cyan]\n\n
  [dim]# See one widget as JSON and as Python code[/dim]\n
  $ [bold cyan]ag-ui-kit widgets table[/bold cyan]\n\n
  [dim]# Find the event that breaks a rule of AG-UI[/dim]\n
  $ [bold cyan]ag-ui-kit check answer.sse[/bold cyan]\n\n
  [dim]# Download an example agent with its chat[/dim]\n
  $ [bold cyan]ag-ui-kit examples get support-desk[/bold cyan]
""",
)


def _show_version(value: bool) -> None:
    """Print the version and stop, when the option was given."""
    if value:
        from importlib.metadata import version

        typer.echo(version("ag-ui-kit"))
        raise typer.Exit()


@app.callback()
def _main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            help="Print the installed version and exit.",
            callback=_show_version,
            is_eager=True,
        ),
    ] = False,
) -> None:
    """Chat with an AG-UI agent in the terminal or in a browser, and check its cards and its
    stream."""
    _use_utf8()


def _use_utf8() -> None:
    """Read and write UTF-8 in a pipe and in a file, where Windows has another character set."""
    for stream, encoding, errors in (
        (sys.stdin, "utf-8-sig", "strict"),
        (sys.stdout, "utf-8", "strict"),
        (sys.stderr, "utf-8", "replace"),
    ):
        if isinstance(stream, io.TextIOWrapper) and not stream.isatty():
            stream.reconfigure(encoding=encoding, errors=errors)


for _module in (
    run,
    serve,
    ask,
    export,
    gallery,
    apps,
    widgets,
    validate,
    check,
    examples,
    mcp,
):
    _module.register(app)
