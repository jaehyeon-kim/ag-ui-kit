"""The message box, and what stands above it: commands, files and messages that wait."""

import asyncio
import os
import shlex
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import ClassVar

from textual import events, on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import VerticalGroup
from textual.content import Content
from textual.message import Message
from textual.widgets import Input, OptionList, Static, TextArea
from textual.widgets.option_list import Option

from ag_ui_kit.client import ChatSession
from ag_ui_kit.client.attachments import size_text
from ag_ui_kit.client.commands import Command
from ag_ui_kit.client.errors import AttachmentError
from ag_ui_kit.client.items import Attachment, WaitingMessage
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.terminal.text import content, plain

_MOST_PATHS = 100
"""How many files the completion of a path offers."""


class Choices(OptionList, can_focus=False):
    """What fits to the text in a box, whose keys move through it. The box keeps the focus."""

    def __init__(self, *, id: str | None = None) -> None:
        """
        Prepare the closed list.

        Args:
            id (str | None): The id of the widget, for CSS.
        """
        super().__init__(id=id, classes="choices", markup=False, compact=True)
        self._entries: list[tuple[str, Content]] = []
        self.display = False

    @property
    def chosen(self) -> str | None:
        """The text that the chosen line stands for, or None while the list is closed."""
        if not self._entries:
            return None
        return self._entries[self.highlighted or 0][0]

    def offer(self, entries: list[tuple[str, Content]]) -> None:
        """
        Show other lines, and choose the first one.

        Args:
            entries (list[tuple[str, Content]]): What each line stands for, and what it
                shows. None of them closes the list.
        """
        if entries == self._entries:
            return
        self._entries = entries
        self.set_options([Option(line) for _, line in entries])
        self.display = bool(entries)
        self.highlighted = 0 if entries else None

    def move(self, key: str) -> bool:
        """
        Go to another line with the keys Up and Down.

        Args:
            key (str): The key that the user pressed.

        Returns:
            bool: Whether the list took the key.
        """
        if not self._entries or key not in ("up", "down"):
            return False
        step = 1 if key == "down" else -1
        self.highlighted = ((self.highlighted or 0) + step) % len(self._entries)
        return True


class MessageBox(TextArea):
    """The box for a message, which keeps the lines of a pasted text."""

    # A message has a few lines, so these keys move through the chat
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("pageup", "app.scroll_chat('up')", show=False),
        Binding("pagedown", "app.scroll_chat('down')", show=False),
    ]

    class Submitted(Message):
        """The user pressed Enter."""

    def __init__(
        self,
        text: str = "",
        *,
        placeholder: str = "",
        id: str | None = None,
        find_commands: Callable[[str], list[Command]] | None = None,
        choices: Choices | None = None,
        earlier: Callable[[], Sequence[str]] | None = None,
    ) -> None:
        """
        Prepare the box.

        Args:
            text (str): What it holds at the start.
            placeholder (str): What an empty box shows.
            id (str | None): The id of the widget, for CSS.
            find_commands (Callable[[str], list[Command]] | None): Returns the commands to
                offer for a text.
            choices (Choices | None): The list that shows them.
            earlier (Callable[[], Sequence[str]] | None): Returns the messages that the key
                Up brings back, the oldest one first.
        """
        super().__init__(
            plain(text),
            placeholder=content(placeholder),
            id=id,
            highlight_cursor_line=False,
        )
        self._find_commands = find_commands
        self._choices = choices
        # What the box held when the user closed the list, which stays closed for it
        self._closed_for: str | None = None
        # The text that the list belongs to
        self._offered_for = ""
        self._earlier = earlier
        # How many messages back the user has gone, and what the box held before
        self._back = 0
        self._begun = ""

    def on_mount(self) -> None:
        """Put the cursor behind the text."""
        self.move_cursor(self.document.end)

    def write(self, text: str) -> None:
        """
        Show another text, with the cursor behind it.

        Args:
            text (str): The text.
        """
        self.text = plain(text)
        self.move_cursor(self.document.end)

    def on_key(self, event: events.Key) -> None:
        """
        Send with Enter, start a new line with Ctrl+J, and move through the commands.

        Args:
            event (events.Key): The key that the user pressed.
        """
        if self._use_list(event.key):
            pass
        elif event.key == "enter":
            self.post_message(self.Submitted())
        elif event.key == "ctrl+j":
            self.insert("\n")
        elif event.key in ("up", "down") and self._go_through(event.key):
            pass
        else:
            return
        event.prevent_default()
        event.stop()

    def _go_through(self, key: str) -> bool:
        """Show an earlier message with Up in the first line, and a later one with Down."""
        if self._earlier is None or not self.selection.is_empty:
            return False
        line = self.wrapped_document.location_to_offset(self.cursor_location).y
        if line != (0 if key == "up" else self.wrapped_document.height - 1):
            return False
        messages = self._earlier()
        if (
            not self._back
            or self._back > len(messages)
            or (self.text != plain(messages[-self._back]))
        ):
            # What the user has changed is a message of its own
            self._back, self._begun = 0, self.text
        wanted = self._back + (1 if key == "up" else -1)
        if not 0 <= wanted <= len(messages):
            return False
        self._back = wanted
        self.write(messages[-wanted] if wanted else self._begun)
        return True

    def _use_list(self, key: str) -> bool:
        """Pass a key to the open list of commands, and tell whether it took it."""
        choices = self._choices
        if choices is not None and self._offered_for != self.text:
            # The keys were faster than the message about the change
            self._show_commands()
        if choices is None or choices.chosen is None:
            return False
        if choices.move(key):
            return True
        if key == "escape":
            self._closed_for = self.text
            choices.offer([])
            return True
        # Enter on a name that is typed in full runs it
        if key == "tab" or (key == "enter" and self.text != choices.chosen):
            self.write(f"{choices.chosen} ")
            return True
        return False

    @on(TextArea.Changed)
    def _show_commands(self) -> None:
        """Offer the commands that begin with what is in the box."""
        if self._find_commands is None or self._choices is None:
            return
        self._offered_for = self.text
        if self.text != self._closed_for:
            self._closed_for = None
        found = [] if self._closed_for else self._find_commands(self.text)
        width = max((len(command.name) for command in found), default=0)
        self._choices.offer(
            [
                (
                    f"/{command.name}",
                    Content.assemble(
                        (f"/{command.name.ljust(width)}", "bold"),
                        "   ",
                        (plain(command.description), "$text-muted"),
                    ),
                )
                for command in found
            ]
        )


class EditBox(MessageBox):
    """The box that stands in place of a sent message while the user changes it."""

    class Cancelled(Message):
        """The user left the message as it is."""

    def __init__(self, text: str, labels: Labels) -> None:
        """
        Put a message into the box.

        Args:
            text (str): The message.
            labels (Labels): The texts of the interface.
        """
        super().__init__(text)
        # `on_key` takes Enter before this, which is only for the footer
        self._bindings.bind("enter", "submit", plain(labels.send))
        # The footer names one way to change a message, and here that is Enter
        self._bindings.bind("ctrl+b", "app.to_own_message", show=False)
        self._bindings.bind("escape", "cancel", plain(labels.cancel))

    def action_submit(self) -> None:
        """Send the changed message."""
        self.post_message(self.Submitted())

    def action_cancel(self) -> None:
        """Leave the message as it is."""
        self.post_message(self.Cancelled())


class BoxLine(Static, can_focus=True):
    """A line above the message box that the user can take away."""

    class Removed(Message):
        """The user wants to take the line away."""

        def __init__(self, line: "BoxLine") -> None:
            """
            Hold the line.

            Args:
                line (BoxLine): The line.
            """
            super().__init__()
            self.line = line

    def __init__(self, text: str, labels: Labels) -> None:
        """
        Draw the line.

        Args:
            text (str): What it says.
            labels (Labels): The texts of the interface.
        """
        super().__init__(content(text))
        self._bindings.bind("escape", "app.to_message", plain(labels.back))
        self._bindings.bind("delete,backspace", "remove_line", plain(labels.remove))

    def action_remove_line(self) -> None:
        """Take the line away."""
        self.post_message(self.Removed(self))


class FileLine(BoxLine):
    """A file that goes with the next message."""

    def __init__(self, file: Attachment, labels: Labels) -> None:
        """
        Draw the file.

        Args:
            file (Attachment): The file.
            labels (Labels): The texts of the interface.
        """
        super().__init__(f"+ {file_text(file)}", labels)
        self.file = file


class WaitingLine(BoxLine):
    """A message that goes out when the run ends."""

    class Changed(Message):
        """The user wants to change the message."""

        def __init__(self, line: "WaitingLine") -> None:
            """
            Hold the line.

            Args:
                line (WaitingLine): The line.
            """
            super().__init__()
            self.line = line

    def __init__(self, message: WaitingMessage, labels: Labels) -> None:
        """
        Draw the message.

        Args:
            message (WaitingMessage): The message.
            labels (Labels): The texts of the interface.
        """
        names = [file.name for file in message.attachments]
        parts = [" ".join(message.text.split()), *names]
        super().__init__(" · ".join(part for part in parts if part), labels)
        self.message = message
        self._bindings.bind("enter", "change_line", plain(labels.edit))
        self._bindings.bind("ctrl+b", "app.to_own_message", show=False)

    def action_change_line(self) -> None:
        """Move the message back into the message box."""
        self.post_message(self.Changed(self))


class PathBox(VerticalGroup):
    """A line for the path of a file, with the files that fit to what is typed."""

    class Chosen(Message):
        """The user chose a file, which the chat takes."""

        def __init__(self, file: Attachment) -> None:
            """
            Hold the file.

            Args:
                file (Attachment): The file.
            """
            super().__init__()
            self.file = file

    class Closed(Message):
        """The user needs no other file."""

    def __init__(self, session: ChatSession, *, id: str | None = None) -> None:
        """
        Prepare the closed line.

        Args:
            session (ChatSession): The chat, which knows the files that it takes.
            id (str | None): The id of the widget, for CSS.
        """
        super().__init__(id=id)
        self._session = session
        self._choices = Choices()
        self._input = Input(placeholder=plain(session.labels.attach), compact=True)
        self._bindings.bind("escape", "close", plain(session.labels.back))
        self.count = 1
        """How many files the message has with the next one."""
        # The text that the list belongs to
        self._listed: str | None = None
        # A second Enter can arrive before the chat has closed the line
        self._is_done = False
        self.display = False

    def compose(self) -> ComposeResult:
        """
        Put the list above the line.

        Yields:
            Widget: The list and the line.
        """
        yield self._choices
        yield self._input

    def open(self) -> None:
        """Show the line, and take the keys."""
        self.display = True
        self._is_done = False
        self._input.value = ""
        self._input.focus()
        self._show_paths()

    def close(self) -> None:
        """Hide the line."""
        self.display = False

    def action_close(self) -> None:
        """Go back to the message box."""
        self.post_message(self.Closed())

    def on_key(self, event: events.Key) -> None:
        """
        Move through the files with Up and Down, and write the chosen one with Tab.

        Args:
            event (events.Key): The key that the user pressed.
        """
        chosen = self._choices.chosen
        if event.key == "tab":
            if chosen is not None:
                self._write(chosen)
        elif not self._choices.move(event.key):
            return
        event.prevent_default()
        event.stop()

    @on(Choices.OptionSelected)
    def _click(self, event: Choices.OptionSelected) -> None:
        event.stop()
        self._write(self._choices.chosen or "")
        self._input.focus()

    def _write(self, path: str) -> None:
        self._input.value = path
        self._input.cursor_position = len(path)

    @on(Input.Changed)
    def _show_paths(self) -> None:
        """Read the folder in the background, because it can be on a slow network."""
        self.run_worker(self._read(self._input.value), exclusive=True)

    async def _read(self, begun: str) -> None:
        found = await asyncio.to_thread(paths_for, begun)
        fitting = [
            path
            for path in found
            if path.endswith(os.sep)
            or not self._session.file_refusal(Path(path).name, None, 1)
        ]
        self._choices.offer([(path, content(path)) for path in fitting[:_MOST_PATHS]])
        self._listed = begun

    @on(Input.Submitted)
    async def _take(self, event: Input.Submitted) -> None:
        """Open the chosen folder, or add the file."""
        event.stop()
        if self._is_done:
            return
        if self._listed != event.value:
            # The list still belongs to an earlier text, and would add another file
            await self._read(event.value)
        chosen, typed = self._choices.chosen, event.value.strip()
        path = _as_typed(typed)
        if chosen is not None and not os.path.isfile(path):
            if chosen.endswith(os.sep):
                self._write(chosen)
                return
            path = Path(chosen)
        elif not typed:
            self.action_close()
            return
        try:
            file = await self._session.attach_path(path, count=self.count)
        except AttachmentError as error:
            self.app.notify(plain(str(error)), severity="warning", markup=False)
        else:
            self._is_done = True
            self.post_message(self.Chosen(file))


def paths_for(begun: str) -> list[str]:
    """
    List the files and folders whose path begins with a text.

    Args:
        begun (str): What the user has typed so far. `~` is the folder of the user.

    Returns:
        list[str]: The paths, written as the user began them. A folder ends with a slash. A
            hidden one is there only when the user typed its dot.
    """
    folder, name = os.path.split(begun)
    if begun == "~":
        return [f"~{os.sep}"]
    try:
        with os.scandir(Path(folder).expanduser() if folder else ".") as entries:
            found = [
                (entry.name, _is_folder(entry))
                for entry in entries
                if entry.name.lower().startswith(name.lower())
                and (name.startswith(".") or not entry.name.startswith("."))
                # A name with a control character could not be shown as it is
                and plain(entry.name) == entry.name
            ]
    except (OSError, ValueError, RuntimeError):
        return []
    found.sort(key=lambda entry: entry[0].lower())
    return [
        os.path.join(folder, entry) + (os.sep if is_folder else "")
        for entry, is_folder in found
    ]


def _is_folder(entry: os.DirEntry[str]) -> bool:
    """Tell whether an entry is a folder. A link that leads nowhere is none."""
    try:
        return entry.is_dir()
    except OSError:
        return False


def _as_typed(text: str) -> Path:
    """Read a path that the user typed, or that the terminal wrote for a dropped file."""
    path = _expanded(text)
    # `Path.exists` raises an error for a path that is too long
    if not os.path.exists(path):
        if os.name == "nt":
            # A backslash is a part of the path there, so only the quotes go
            return _expanded(text.strip("\"'"))
        # A dropped file has quotes, or a backslash before each space
        try:
            words = shlex.split(text)
        except ValueError:
            return path
        if len(words) == 1:
            return _expanded(words[0])
    return path


def _expanded(text: str) -> Path:
    try:
        return Path(text).expanduser()
    except RuntimeError:
        # `~name` for a user that does not exist
        return Path(text)


def file_text(file: Attachment) -> str:
    """
    Write a file as one line.

    Args:
        file (Attachment): The file.

    Returns:
        str: Its name, and its size when the chat has the content.
    """
    return f"{file.name} · {size_text(file.size)}" if file.size else file.name


def file_lines(files: Iterable[Attachment]) -> list[Static]:
    """
    Draw the files of a sent message.

    Args:
        files (Iterable[Attachment]): The files.

    Returns:
        list[Static]: A line for each file.
    """
    return [Static(content(f"+ {file_text(file)}"), classes="file") for file in files]
