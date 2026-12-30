"""The list of commands above the message box, which opens with a slash."""

from __future__ import annotations

from functools import partial

from nicegui import ui
from nicegui.events import GenericEventArguments

from ag_ui_kit.client.commands import Command
from ag_ui_kit.client.session import ChatSession
from ag_ui_kit.web.elements import focus


class CommandList:
    """The commands that fit to what the user types, with one of them chosen by the keys."""

    def __init__(self, session: ChatSession, box: ui.textarea) -> None:
        """Draw the closed list at the current place of the page.

        Args:
            session: The conversation, which knows the commands.
            box: The message box, whose keys move through the list.
        """
        self._session = session
        self._box = box
        self._found: list[Command] = []
        self._chosen = 0
        # What the box held when the user closed the list, which stays closed for it
        self._closed_for: str | None = None
        self._list = ui.element("div").classes("agk-commands")
        self._list.props("role=listbox")
        self._list.props["aria-label"] = session.labels.commands
        box.props("role=combobox aria-autocomplete=list aria-expanded=false")
        box.props["aria-controls"] = f"c{self._list.id}"
        box.on(
            "keydown",
            self._press,
            js_handler="(event) => window.agk?.listKey(event, emit)",
        )
        box.on_value_change(self.show)

    def show(self) -> None:
        """Offer the commands that begin with what is in the box."""
        text = self._box.value or ""
        if text != self._closed_for:
            self._closed_for = None
        found = [] if self._closed_for else self._session.find_commands(text)
        if found != self._found:
            self._found, self._chosen = found, 0
            self._draw()

    def complete(self) -> bool:
        """Write the chosen command into the box, for the Enter key.

        Returns:
            Whether it did. A command that is typed in full can be sent, and a closed list
            has nothing to write.
        """
        if not self._found:
            return False
        name = self._found[self._chosen].name
        if self._box.value == f"/{name}":
            return False
        self._write(name)
        return True

    def _write(self, name: str) -> None:
        """Put a command into the box, with a space for what follows it."""
        self._box.value = f"/{name} "
        focus(self._box)

    def _press(self, event: GenericEventArguments) -> None:
        """Move through the list, take a command or close the list."""
        if not self._found:
            return
        match event.args:
            case "ArrowDown":
                self._chosen = (self._chosen + 1) % len(self._found)
            case "ArrowUp":
                self._chosen = (self._chosen - 1) % len(self._found)
            case "Tab":
                self._write(self._found[self._chosen].name)
                return
            case "Escape":
                self._closed_for = self._box.value
                self._found = []
        self._draw()

    def _draw(self) -> None:
        """Draw the commands, and tell a screen reader which one is chosen."""
        self._list.clear()
        self._box.props["aria-expanded"] = str(bool(self._found)).lower()
        self._box.props.pop("aria-activedescendant", None)
        with self._list:
            for place, command in enumerate(self._found):
                is_chosen = place == self._chosen
                line = ui.element("div").classes("agk-command").props("role=option")
                line.props["aria-selected"] = str(is_chosen).lower()
                # The box keeps the focus
                line.on("mousedown.prevent", js_handler="() => {}")
                line.on("click", partial(self._write, command.name))
                with line:
                    ui.label(f"/{command.name}").classes("agk-command-name")
                    ui.label(command.description).classes("agk-command-text")
                if is_chosen:
                    self._box.props["aria-activedescendant"] = f"c{line.id}"
                    line.client.run_javascript(
                        f"getHtmlElement({line.id})?.scrollIntoView({{ block: 'nearest' }})"
                    )
