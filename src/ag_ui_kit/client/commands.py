"""Commands of the application that the user starts with a slash in the message box."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

_NAME = re.compile(r"\w[\w-]*")
_CALL = re.compile(r"\s*/(\w[\w-]*)(?:\s+(.*))?", re.DOTALL)
_BEGUN = re.compile(r"/([\w-]*)")


@dataclass(frozen=True)
class Command:
    """Something of the application that the user starts with `/name`.

    Example:
        ```python
        def late(argument, session):
            return f"Which orders of {argument or 'all shops'} are late?"

        web.run("http://127.0.0.1:8000/", commands=[Command("late", "Late orders", late)])
        ```
    """

    name: str
    """What the user types after the slash."""
    description: str
    """What the list of commands says about it."""
    run: Callable[[str, Any], Any]
    """Gets the text after the name and the `ChatSession`, and may be async. A text that it
    returns is sent as the user's message."""

    def __post_init__(self) -> None:
        """Check the name.

        Raises:
            ValueError: The name holds a space, a slash or another sign.
        """
        if not _NAME.fullmatch(self.name):
            raise ValueError(
                f"the command {self.name!r} takes a name of letters, digits, _ and -, "
                "without the slash"
            )


def by_name(commands: Iterable[Command]) -> dict[str, Command]:
    """Put commands in a dictionary.

    Args:
        commands: The commands.

    Returns:
        The commands by name, in the same order.

    Raises:
        ValueError: Two of them have the same name.
    """
    found: dict[str, Command] = {}
    for command in commands:
        if command.name in found:
            raise ValueError(f"two commands are named {command.name!r}")
        found[command.name] = command
    return found


def split(text: str) -> tuple[str, str] | None:
    """Read a message that may be a command.

    Args:
        text: The message.

    Returns:
        The name and the text after it, or None when the message starts with no name.
    """
    match = _CALL.fullmatch(text)
    return (match[1], (match[2] or "").strip()) if match else None


def begun_name(text: str) -> str | None:
    """Read the name of a command that the user is still typing.

    Args:
        text: What is in the message box.

    Returns:
        The name so far, empty after the slash alone, or None when the text is no name.
    """
    match = _BEGUN.fullmatch(text)
    return match[1] if match else None
