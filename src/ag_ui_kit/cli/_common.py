"""What more than one `ag-ui-kit` command uses: output, error exits and the `--json` option."""

import re
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from pydantic import BaseModel

# Every control character but the tab and the line end. Text of a file or an agent could
# otherwise move the cursor or change the colours of the terminal
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_LINE_END = re.compile(r"[\n\x0b\x0c\r\x85\u2028\u2029]+")

JsonOption = Annotated[
    bool,
    typer.Option("--json", help="Print the result as a JSON document."),
]


def show(text: str) -> None:
    """Print text without its control characters.

    Args:
        text: The text, which may come from a file or an agent.
    """
    typer.echo(_CONTROL.sub("", text))


def show_line(text: str) -> None:
    """Print text on one line, so that a name in it cannot add a line of its own.

    Args:
        text: The text, which may come from a file or an agent.
    """
    show(_LINE_END.sub(" ", text))


def show_document(document: BaseModel) -> None:
    """Print a result as the JSON document that the MCP tool of the command returns.

    Args:
        document: The result.
    """
    typer.echo(document.model_dump_json(indent=2))


def refuse(message: str) -> NoReturn:
    """Print an error on stderr and exit with 2, for an input that cannot be used.

    Args:
        message: What is wrong and what to do.

    Raises:
        typer.Exit: Always.
    """
    typer.echo(f"Error: {_CONTROL.sub('', message)}", err=True)
    raise typer.Exit(code=2)


def read_file(file: Path) -> str:
    """Read a text file.

    Args:
        file: The file.

    Returns:
        Its text.

    Raises:
        ValueError: The file cannot be read, or is not text.
    """
    try:
        return file.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise ValueError(f"{file} cannot be read: {error.strerror}") from None
    except UnicodeDecodeError:
        raise ValueError(f"{file} is not a text file in UTF-8") from None
