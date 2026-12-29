"""Small elements that more than one part of the web channel draws."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

ON_ENTER = """(event) => {
    if (event.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    emit();
}"""
"""Enter sends, unless it only picks a word of an input method, as for Korean or Japanese."""


def icon_button(
    icon: str,
    label: str,
    on_click: Callable[[], Any] | None = None,
    look: str = "agk-button-quiet",
) -> ui.button:
    """Draw a button with a sign only, whose name a screen reader and the pointer give.

    Args:
        icon: The name of the Material symbol.
        label: The name of the button.
        on_click: Called with each click.
        look: The classes of the kind of button.

    Returns:
        The button.
    """
    button = ui.button(icon=icon, color=None, on_click=on_click)
    button.classes(f"agk-button agk-icon-button {look}").props("unelevated")
    button.props["aria-label"] = button.props["title"] = label
    return button


def style_menu(select: ui.select) -> None:
    """Give the open list of a select the look of the chat around it.

    Args:
        select: The select. The browser draws its list at the end of the page, outside the
            chat.
    """
    select.props("dropdown-icon=sym_r_expand_more")
    chat = next((e for e in select.ancestors() if "agk-chat" in e.classes), None)
    mode = [name for name in ("agk-light", "agk-dark") if chat and name in chat.classes]
    select.props["popup-content-class"] = " ".join(["agk agk-menu", *mode])
    if chat is not None:
        select.props["popup-content-style"] = dict(chat.style)


def switch(element: ui.element, name: str, *, on: bool) -> None:
    """Give an element a class, or take it away.

    Args:
        element: The element.
        name: The class.
        on: Whether the element has it from now on.
    """
    element.classes(add=name if on else "", remove="" if on else name)


def focus(element: ui.element) -> None:
    """Put the focus on an element, once the page shows it.

    Args:
        element: The element. A box takes the focus in its field.
    """
    # A hidden element takes no focus, and the browser shows it with the next picture
    element.client.run_javascript(
        f"""requestAnimationFrame(() => {{
            const place = getHtmlElement({element.id});
            (place?.querySelector("input, textarea") ?? place)?.focus();
        }})"""
    )
