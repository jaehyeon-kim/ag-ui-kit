"""The settings of the agent: a button beside the message box, and the card that it opens."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from ag_ui_kit.client import ComponentRegistry
from ag_ui_kit.client.session import ChatSession
from ag_ui_kit.web.cards import draw_again
from ag_ui_kit.web.elements import ON_ESCAPE, focus


class SettingsPanel:
    """The card above the message box, which is hidden until the button opens it."""

    def __init__(
        self,
        session: ChatSession,
        *,
        components: ComponentRegistry,
        on_save: Callable[[dict[str, Any]], None],
    ) -> None:
        """Draw the closed panel at the current place of the page.

        Args:
            session: The chat, which knows the settings.
            components: Functions that draw widgets of the application.
            on_save: Called with the values once each box takes its own.
        """
        self._session = session
        self._components = components
        self._on_save = on_save
        self._thread_id = session.thread_id
        self._button: ui.button | None = None
        self._panel = ui.column().classes("agk-settings")
        self._panel.props["role"] = "group"
        self._panel.props["aria-label"] = session.labels.settings
        self._panel.on("keydown.escape.stop", self._leave, js_handler=ON_ESCAPE)
        self._panel.set_visibility(False)

    def draw_button(self) -> None:
        """Draw the button at the current place of the page."""
        self._button = ui.button(
            icon="sym_r_tune", color=None, on_click=self._open_or_close
        )
        self._button.classes("agk-button agk-button-quiet agk-settings-button")
        self._button.props("no-caps unelevated")
        self.show()

    def show(self) -> None:
        """Show what is chosen now, and close the card of another conversation."""
        if self._button is None:
            return
        if self._thread_id != self._session.thread_id:
            self._thread_id = self._session.thread_id
            self._close()
        name, chosen = self._session.labels.settings, self._session.settings_summary()
        self._button.set_text(chosen)
        title = f"{name}: {chosen}" if chosen else name
        self._button.props["aria-label"] = self._button.props["title"] = title
        self._button.props["aria-expanded"] = str(self._panel.visible).lower()

    def _open_or_close(self) -> None:
        if self._panel.visible:
            self._close()
            return
        card, kept = self._session.settings_card()
        with self._panel:
            _, drawing = draw_again(
                card,
                lambda _widget, _value, values: self._save(values),
                labels=self._session.labels,
                components=self._components,
                media=self._session.media,
                before=kept,
            )
        self._panel.set_visibility(True)
        self.show()
        focus(next(iter(drawing.controls.values())).element)

    def _save(self, values: dict[str, Any]) -> None:
        self._close()
        self._on_save(values)

    def _leave(self) -> None:
        """Close the card without a change, and go back to the button."""
        self._close()
        if self._button is not None:
            focus(self._button)

    def _close(self) -> None:
        self._panel.set_visibility(False)
        self._panel.clear()
        if self._button is not None:
            self._button.props["aria-expanded"] = "false"
