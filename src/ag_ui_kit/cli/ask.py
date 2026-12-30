"""`ag-ui-kit ask`: one question to an agent, for a script."""

import asyncio
import json
import sys
from pathlib import Path
from typing import Annotated

import typer

from ag_ui_kit.cli._common import (
    JsonOption,
    check_address,
    read_headers,
    refuse,
    show,
    show_document,
)
from ag_ui_kit.client.ask import Answer, ask

FAILED = 1
WAITING = 3
"""The exit code when the agent waits for an answer that a script cannot give."""

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Print the answer as it arrives[/dim]\n
  $ [bold cyan]ag-ui-kit ask http://127.0.0.1:8000/ "Which orders are late?"[/bold cyan]\n\n
  [dim]# Take the question from a file, and give a script the whole result[/dim]\n
  $ [bold cyan]ag-ui-kit ask http://127.0.0.1:8000/ --json < question.txt[/bold cyan]
"""


def register(app: typer.Typer) -> None:
    """Add the `ask` command to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.command("ask", rich_help_panel="Chat", epilog=_EPILOG)(_ask)


def _ask(
    url: Annotated[
        str,
        typer.Argument(
            help="Address of the agent's AG-UI endpoint, with http:// or https://.",
            metavar="URL",
        ),
    ],
    question: Annotated[
        str | None,
        typer.Argument(
            help="The question. Without it, or with -, it is read from standard input.",
            metavar="QUESTION",
        ),
    ] = None,
    as_json: JsonOption = False,
    headers_file: Annotated[
        Path | None,
        typer.Option(
            help="File with a line Name: value for each header that the agent needs, "
            "such as a token. The variable AG_UI_KIT_HEADERS holds the same lines.",
            envvar="AG_UI_KIT_HEADERS_FILE",
        ),
    ] = None,
) -> None:
    """Ask the AG-UI agent at URL one question and print its answer.

    The answer goes to standard output as it arrives, and everything
    else to standard error. With --json, one document at the end holds
    the answer, the tool calls and the tokens. Exits with 1 when the run
    fails, with 2 when the command cannot start, and with 3 when the
    agent asks for an approval. Nothing is approved then.
    """
    check_address(url)
    try:
        headers = read_headers(headers_file)
        text = _read_question(question)
    except ValueError as error:
        refuse(str(error))
    printed: list[str] = []

    def take(piece: str) -> None:
        printed.append(piece)
        show(piece, ends_line=False)

    result = asyncio.run(
        ask(url, text, headers=headers, on_text=None if as_json else take)
    )
    if as_json:
        show_document(result)
    elif printed:
        show("")
    _explain(result)
    if result.status != "done":
        raise typer.Exit(code=WAITING if result.status == "waiting" else FAILED)


def _read_question(given: str | None) -> str:
    """Take the question from the command, or from standard input."""
    if given is None and sys.stdin.isatty():
        raise ValueError("there is no question. Write it behind the address")
    if given in (None, "-"):
        try:
            given = sys.stdin.read()
        except UnicodeDecodeError:
            raise ValueError("the question on standard input is not UTF-8") from None
    text = (given or "").strip()
    if not text:
        raise ValueError("the question is empty")
    return text


def _explain(result: Answer) -> None:
    """Say on standard error why there is no whole answer."""
    if result.error is not None:
        show(f"Error: {result.error}", to_error=True)
    for asked in result.approvals:
        call = f" {asked.tool} {json.dumps(asked.arguments, ensure_ascii=False)}"
        words = " ".join(part for part in (asked.message, call.strip()) if part)
        show(f"The agent waits for an answer: {words}", to_error=True)
    if result.approvals:
        show("Nothing was approved. Open a chat to answer.", to_error=True)
