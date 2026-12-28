"""`ag-ui-kit validate`: checks a card that was written as JSON."""

import json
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
from ag_ui_kit.client.json_text import load_json
from ag_ui_kit.models import CardCheck, validate_card

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Check a card[/dim]\n
  $ [bold cyan]ag-ui-kit validate card.json[/bold cyan]\n\n
  [dim]# The same result as a JSON document, for a script[/dim]\n
  $ [bold cyan]ag-ui-kit validate card.json --json[/bold cyan]
"""

_GIVEN_LENGTH = 80
"""How much of a wrong value a line shows, so that a whole table does not fill the screen."""


def register(app: typer.Typer) -> None:
    """Add the `validate` command to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.command("validate", rich_help_panel="Build and Check", epilog=_EPILOG)(
        _validate
    )


def validate_file(file: Path) -> CardCheck:
    """Check the card in a JSON file.

    Args:
        file: The file, with a card or a single widget.

    Returns:
        Whether the card is valid, and its mistakes.

    Raises:
        ValueError: The file cannot be read, or is not JSON.
    """
    text = read_file(file)
    try:
        data = load_json(text)
    except ValueError as error:
        raise ValueError(f"{file} is not JSON: {error}") from None
    except RecursionError:
        raise ValueError(f"{file} is nested too deeply to be a card") from None
    return validate_card(data)


def _validate(
    file: Annotated[
        Path,
        typer.Argument(
            help="A JSON file with a card, or with one widget.", metavar="FILE"
        ),
    ],
    as_json: JsonOption = False,
) -> None:
    """Check that the card in FILE is valid.

    Prints each mistake with its place in the card, what was expected
    and what was given. Exits with 1 when there is a mistake, and with 2
    when FILE cannot be read.
    """
    try:
        result = validate_file(file)
    except ValueError as error:
        refuse(str(error))
    if as_json:
        show_document(result)
    elif result.valid:
        show_line(f"ok {file}")
    else:
        for mistake in result.errors:
            given = json.dumps(mistake.given, ensure_ascii=False)
            if len(given) > _GIVEN_LENGTH:
                given = f"{given[:_GIVEN_LENGTH]}..."
            place = mistake.path or "card"
            show_line(f"{file}: {place}: {mistake.expected}, given {given}")
    if not result.valid:
        raise typer.Exit(code=1)
