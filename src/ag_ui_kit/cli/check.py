"""`ag-ui-kit check`: checks a saved stream of an agent against the rules of AG-UI."""

from pathlib import Path
from typing import Annotated

import typer

from ag_ui_kit.cli._common import (
    JsonOption,
    read_file,
    refuse,
    show_document,
    show_line,
)
from ag_ui_kit.client.check import StreamCheck, check_stream
from ag_ui_kit.client.errors import StreamError

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Check the saved answer of an agent[/dim]\n
  $ [bold cyan]ag-ui-kit check answer.sse[/bold cyan]\n\n
  [dim]# The same result as a JSON document, for a script[/dim]\n
  $ [bold cyan]ag-ui-kit check answer.sse --json[/bold cyan]
"""


def register(app: typer.Typer) -> None:
    """Add the `check` command to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.command("check", rich_help_panel="Build and Check", epilog=_EPILOG)(_check)


def check_file(file: Path) -> StreamCheck:
    """Check the Server-Sent Events in a file.

    Args:
        file: The saved answer of an agent.

    Returns:
        What the stream holds and each rule it breaks.

    Raises:
        ValueError: The file cannot be read, or holds no event.
    """
    try:
        return check_stream(read_file(file))
    except StreamError as error:
        raise ValueError(f"{file}: {error}") from None


def _check(
    file: Annotated[
        Path,
        typer.Argument(
            help="The Server-Sent Events of one answer, as curl --no-buffer saves them.",
            metavar="FILE",
        ),
    ],
    as_json: JsonOption = False,
) -> None:
    """Check that the agent's stream in FILE follows the rules of AG-UI.

    Prints how often each event type occurs, how the run ended, the tool
    calls without a result, the open interrupts, and each broken rule
    with the number of its event. Exits with 1 when a rule is broken,
    and with 2 when FILE cannot be read.
    """
    try:
        result = check_file(file)
    except ValueError as error:
        refuse(str(error))
    if as_json:
        show_document(result)
    else:
        _show(file, result)
    if not result.valid:
        raise typer.Exit(code=1)


def _show(file: Path, result: StreamCheck) -> None:
    """Print a result as lines."""
    show_line("Events:")
    width = max(map(len, result.events), default=0)
    for name, count in result.events.items():
        show_line(f"  {name:<{width}}  {count}")
    show_line(f"Run ended: {result.ended or 'no'}")
    for call in result.calls_without_result:
        show_line(f"Tool call without a result: {call.name} ({call.id})")
    for interrupt in result.open_interrupts:
        asked = f": {interrupt.message}" if interrupt.message else ""
        show_line(f"Open interrupt: {interrupt.reason} ({interrupt.id}){asked}")
    for warning in result.warnings:
        show_line(f"Warning: event {warning.event}: {warning.message}")
    for problem in result.errors:
        show_line(f"Error: event {problem.event}: {problem.message}")
    if result.valid:
        show_line(f"ok {file}")
