"""The earlier messages of the user: a search in them, and the editor for a long one."""

import asyncio
import os
import shlex
import tempfile
from collections.abc import Sequence
from pathlib import Path

from textual import events, on
from textual.app import ComposeResult
from textual.screen import ModalScreen
from textual.widgets import Input, OptionList, Static
from textual.widgets.option_list import Option

from ag_ui_kit.client.labels import Labels
from ag_ui_kit.client.store import fold
from ag_ui_kit.terminal.lists import KeyLine
from ag_ui_kit.terminal.text import content, plain


class EarlierScreen(ModalScreen[str | None]):
    """The messages of the user that hold some words. It returns the one they choose."""

    def __init__(self, messages: Sequence[str], labels: Labels) -> None:
        """
        Prepare the list.

        Args:
            messages (Sequence[str]): What the user wrote, the oldest message first.
            labels (Labels): The texts of the interface.
        """
        super().__init__(classes="over earlier")
        self._messages = list(reversed(messages))
        self._labels = labels
        self._found: list[str] = []
        self._bindings.bind("escape", "leave", plain(labels.back))

    def compose(self) -> ComposeResult:
        """
        Put the box for the words above the list.

        Yields:
            Widget: The title, the box, the list and the keys.
        """
        yield Static(content(self._labels.earlier_messages), classes="over-title")
        yield Input(placeholder=plain(self._labels.search), compact=True)
        yield OptionList(markup=False, compact=True)
        yield KeyLine()

    def on_mount(self) -> None:
        """Show all messages, and keep the keys in the box."""
        self.query_one(OptionList).can_focus = False
        self.query_one(Input).focus()
        self._show("")

    def on_key(self, event: events.Key) -> None:
        """
        Move through the list with Up and Down, while the user types.

        Args:
            event (events.Key): The key that the user pressed.
        """
        lines = self.query_one(OptionList)
        if event.key == "up":
            lines.action_cursor_up()
        elif event.key == "down":
            lines.action_cursor_down()
        else:
            return
        event.stop()
        event.prevent_default()

    @on(Input.Changed)
    def _search(self, event: Input.Changed) -> None:
        self._show(event.value)

    def _show(self, search: str) -> None:
        """List the messages that hold each of the words."""
        words = fold(search).split()
        self._found = [
            text for text in self._messages if all(word in fold(text) for word in words)
        ]
        lines = self.query_one(OptionList)
        lines.set_options([Option(content(" ".join(t.split()))) for t in self._found])
        lines.highlighted = 0 if self._found else None

    @on(Input.Submitted)
    def _take(self) -> None:
        place = self.query_one(OptionList).highlighted
        # A second key can come before the list is gone
        if place is not None and self.is_current:
            self.dismiss(self._found[place])

    @on(OptionList.OptionSelected)
    def _click(self, event: OptionList.OptionSelected) -> None:
        if self.is_current:
            self.dismiss(self._found[event.option_index])

    def action_leave(self) -> None:
        """Go back to the message box, which stays as it is."""
        if self.is_current:
            self.dismiss(None)


def editor_command() -> list[str]:
    """
    Read which editor the user has chosen for their programs.

    Returns:
        list[str]: The program and its options, from `VISUAL` or else `EDITOR`. It is empty
            without both.
    """
    command = os.environ.get("VISUAL") or os.environ.get("EDITOR") or ""
    is_posix = os.name != "nt"
    try:
        words = shlex.split(command, posix=is_posix)
        # The rules of Windows leave the quotes around a path with a space
        return words if is_posix else [_without_quotes(word) for word in words]
    except ValueError:
        # A quote without its end
        return [command]


def _without_quotes(word: str) -> str:
    is_quoted = len(word) > 1 and word[0] == word[-1] and word[0] in "\"'"
    return word[1:-1] if is_quoted else word


async def edit_text(command: Sequence[str], text: str) -> str | None:
    """
    Open a text in an editor, and wait until the user closes it.

    Args:
        command (Sequence[str]): The editor and its options.
        text (str): What the editor shows.

    Returns:
        str | None: The text as the user left it. None when the editor reports an error, as
            `:cq` in Vim does to leave the text as it was.

    Raises:
        OSError: The editor does not start, or its file cannot be read.
    """
    # Only the user can read the file, and it is gone once the editor closes
    with tempfile.TemporaryDirectory(prefix="ag-ui-kit-") as folder:
        path = Path(folder) / "message.md"
        path.write_text(text, encoding="utf-8")
        process = await asyncio.create_subprocess_exec(*command, str(path))
        if await process.wait():
            return None
        # An editor ends the last line, which is no part of the message
        return path.read_text(encoding="utf-8", errors="replace").rstrip("\n")
