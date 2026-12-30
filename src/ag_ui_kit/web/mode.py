"""The button that switches a page between light and dark, and the choice that it leaves."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, cast

from nicegui import ui

from ag_ui_kit.client.labels import Labels
from ag_ui_kit.web.elements import icon_button
from ag_ui_kit.web.theme import load_styles

COOKIE = "agk-mode"
"""Keeps the choice in the browser. The server reads it, so a page is never seen in the other
mode first."""

# The browser knows whether the page is dark now, because it may follow the system
_SWITCH = f"""() => {{
    const isDark = !document.body.classList.contains("body--dark");
    const mode = isDark ? "dark" : "light";
    document.cookie = `{COOKIE}=${{mode}}; path=/; max-age=31536000; samesite=lax`;
    emit(isDark);
}}"""


def chosen_mode(cookies: Mapping[str, str]) -> Literal["light", "dark"] | None:
    """Return the mode that the user has chosen with the button.

    Args:
        cookies: The cookies of a request.

    Returns:
        The mode, or None for that of the system.
    """
    value = cookies.get(COOKIE)
    if value in ("light", "dark"):
        return cast('Literal["light", "dark"]', value)
    return None


class ModeSwitch:
    """The mode of one page, and the button that changes it."""

    def __init__(self) -> None:
        """Set the mode of the current page to the one that the user chose before."""
        try:
            cookies = ui.context.client.request.cookies
        except RuntimeError:  # a page that NiceGUI builds before anybody asks for it
            cookies = {}
        mode = chosen_mode(cookies)
        self._dark = ui.dark_mode(None if mode is None else mode == "dark")

    def draw(self, labels: Labels) -> None:
        """Draw the button at the current place.

        Args:
            labels: The texts of the chat, for the name of the button.
        """
        button = icon_button("sym_r_dark_mode", labels.switch_theme)
        button.classes("agk-mode-button")
        with button:
            ui.icon("sym_r_light_mode").classes("agk-sun")
        button.on(
            "click",
            lambda event: self._dark.set_value(bool(event.args)),
            js_handler=_SWITCH,
        )


def draw_mode_button(labels: Labels | None = None) -> None:
    """Draw a button that switches the page between light and dark.

    The page follows the system of the user until the first click. The browser keeps the
    choice for a year, for every page of the same server. `web.run` draws the button itself.

    Args:
        labels: The texts of the chat. `switch_theme` is the name of the button.

    Example:
        ```python
        with ui.header():
            web.draw_mode_button()
        web.chat("http://127.0.0.1:8000/", layout="popup")
        ```
    """
    load_styles()
    with ui.element("div").classes("agk"):
        ModeSwitch().draw(labels or Labels())
