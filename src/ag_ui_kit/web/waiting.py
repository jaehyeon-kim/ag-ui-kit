"""The messages above the message box that go out when the run ends."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from nicegui import ui

from ag_ui_kit.client.items import WaitingMessage
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.web.elements import icon_button


class Waiting:
    """A line for each message that waits, which the user can change or remove."""

    def __init__(
        self,
        labels: Labels,
        *,
        on_change: Callable[[str], None],
        on_remove: Callable[[str], None],
    ) -> None:
        """Draw the empty list at the current place of the page.

        Args:
            labels: The texts of the interface.
            on_change: Called with the id of a message that the user wants to change.
            on_remove: Called with the id of a message that the user takes back.
        """
        self._labels = labels
        self._buttons = (
            ("sym_r_edit", labels.edit, on_change),
            ("sym_r_close", labels.remove, on_remove),
        )
        self._drawn: list[WaitingMessage] = []
        self._place = ui.column().classes("agk-waiting")
        self._place.set_visibility(False)

    def draw(self, messages: list[WaitingMessage]) -> None:
        """Draw the messages, if they are not on the page already.

        Args:
            messages: The messages that wait now.
        """
        if messages == self._drawn:
            return
        self._drawn = messages.copy()
        self._place.clear()
        self._place.set_visibility(bool(messages))
        with self._place:
            ui.label(self._labels.waiting_messages).classes("agk-small")
            for message in messages:
                with ui.row().classes("agk-waiting-line"):
                    names = [file.name for file in message.attachments]
                    text = " · ".join([message.text, *names] if message.text else names)
                    ui.label(text).classes("agk-waiting-text")
                    for icon, label, act in self._buttons:
                        icon_button(icon, label, partial(act, message.id))
