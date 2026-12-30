"""What more than one `ag-ui-kit` command uses: output, error exits and the `--json` option."""

import os
import re
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from pydantic import BaseModel

from ag_ui_kit.client.agent import shown_address, wrong_in_address

# Every control character but the tab and the line end. Text of a file or an agent could
# otherwise move the cursor or change the colours of the terminal
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
_LINE_END = re.compile(r"[\n\x0b\x0c\r\x85\u2028\u2029]+")

_HEADERS = "AG_UI_KIT_HEADERS"
# RFC 9110, sections 5.1 and 5.5: a name is a token, and a value has no control character
HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_HEADER_VALUE = re.compile(r"[\x21-\x7e](?:[\t\x20-\x7e]*[\x21-\x7e])?")
# A run sets these itself, and another value would break it
_OWN_HEADERS = {
    "accept",
    "connection",
    "content-length",
    "content-type",
    "transfer-encoding",
}

JsonOption = Annotated[
    bool,
    typer.Option("--json", help="Print the result as a JSON document."),
]


def show(text: str, *, ends_line: bool = True, to_error: bool = False) -> None:
    """Print text without its control characters.

    Args:
        text: The text, which may come from a file or an agent.
        ends_line: Whether a line end follows. Without it, the text is a piece of a longer
            one.
        to_error: Whether it goes to standard error, on one line.
    """
    if to_error:
        text = _LINE_END.sub(" ", text)
    # Half a pair of UTF-16, which an agent can send, has no form in UTF-8
    clean = _CONTROL.sub("", text).encode("utf-8", "replace").decode()
    typer.echo(clean, nl=ends_line, err=to_error)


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


def check_address(url: str) -> None:
    """Refuse what is no address of an agent.

    Args:
        url: What the user gave.
    """
    if not url.lower().startswith(("http://", "https://")):
        refuse(
            f"{shown_address(url)!r} is not an address. Start it with http:// or https://"
        )
    if reason := wrong_in_address(url):
        refuse(f"{shown_address(url)!r} is not an address: {reason}")


def read_headers(file: Path | None) -> dict[str, str]:
    """Read the headers for the agent, from a file or from the variable `AG_UI_KIT_HEADERS`.

    Args:
        file: The file with a line `Name: value` for each, or None.

    Returns:
        The headers.

    Raises:
        ValueError: A line is no header. The message holds no part of the line, because a
            wrong one may be the token alone.
    """
    text = os.environ.get(_HEADERS, "")
    place = f"the variable {_HEADERS}"
    if file is not None:
        if text.strip():
            raise ValueError(
                f"--headers-file names the headers, so leave out {_HEADERS}"
            )
        text, place = read_file(file), str(file)
    found: dict[str, str] = {}
    for number, line in enumerate(text.split("\n"), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        name, _, value = line.partition(":")
        name, value = name.strip(), value.strip(" \t\r")
        if not HEADER_NAME.fullmatch(name) or not _HEADER_VALUE.fullmatch(value):
            raise ValueError(f"line {number} of {place} is not a header, Name: value")
        if name.lower() in _OWN_HEADERS:
            raise ValueError(f"line {number} of {place} is a header that the chat sets")
        if name.lower() in {other.lower() for other in found}:
            raise ValueError(f"line {number} of {place} names a header a second time")
        found[name] = value
    if file is not None and not found:
        raise ValueError(f"{file} holds no header. Write a line Name: value for each")
    return found
