"""Small elements that more than one part of the web channel draws."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from nicegui import ui
from nicegui.events import ValueChangeEventArguments

from ag_ui_kit.web.theme import chart_theme

ON_ENTER = """(event) => {
    if (event.isComposing || event.keyCode === 229) return;
    const isListOpen = event.target.getAttribute("aria-expanded") === "true";
    if (matchMedia("(pointer: coarse)").matches && !isListOpen) return;
    event.preventDefault();
    emit();
}"""
"""Enter sends, unless it only picks a word of an input method, as for Korean or Japanese. On a
phone it starts a new line, because the keyboard there has no Shift and Enter."""

ON_SHORT_ENTER = """(event) => {
    if (event.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    emit();
}"""
"""Enter ends a box with a single line, on a phone too, unless it only picks a word."""

ON_ESCAPE = """(event) => {
    const inner = '[role="combobox"][aria-expanded="true"], .agk-app-full';
    if (!event.isComposing && !event.target.closest(inner)) emit();
}"""
"""Escape closes what is around the focus, unless it closes an open list or a page in full
screen there, or gives up a word of an input method."""

_ON_MENU_KEY = """(event) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    const entries = [...event.currentTarget.querySelectorAll('[role="menuitem"]')];
    const now = entries.indexOf(document.activeElement);
    const next = now < 0 && step < 0 ? entries.length - 1 : now + step;
    entries[(next + entries.length) % entries.length]?.focus();
}"""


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
    classes, style = _look_around(select)
    select.props["popup-content-class"] = classes
    if style:
        select.props["popup-content-style"] = style


def draw_menu(name: str, entries: Iterable[tuple[str, Callable[[], Any]]]) -> ui.button:
    """Draw a button that opens a menu with the look of the chat around it.

    Args:
        name: The name of the button.
        entries: The text of each entry, and what it calls.

    Returns:
        The button.
    """
    button = icon_button("sym_r_more_horiz", name)
    button.props["aria-haspopup"] = "menu"
    button.props["aria-expanded"] = "false"

    def show(event: ValueChangeEventArguments) -> None:
        # The pointer is on the menu then, and the button has to stay where it is
        button.props["aria-expanded"] = str(bool(event.value)).lower()

    with button, ui.menu() as menu:
        # The browser draws it at the end of the page, outside the chat
        classes, style = _look_around(button)
        menu.classes(classes).style.update(style)
        menu.props["role"] = "menu"
        menu.props["aria-label"] = name
        menu.on("keydown", js_handler=_ON_MENU_KEY)
        for text, act in entries:
            ui.menu_item(text, act).props["role"] = "menuitem"
        menu.on_value_change(show)
    return button


def _look_around(element: ui.element) -> tuple[str, dict[str, str]]:
    """Return the classes and the variables of the theme for what stands outside the chat."""
    around = next(
        (e for e in element.ancestors() if {"agk-chat", "agk-frame"} & {*e.classes}),
        None,
    )
    if around is None:
        return "agk agk-menu", {}
    mode = [name for name in ("agk-light", "agk-dark") if name in around.classes]
    return " ".join(["agk agk-menu", *mode]), dict(around.style)


def style_charts(place: ui.element) -> None:
    """Give each chart of the application the colours of the chat.

    Args:
        place: The element around the charts. One with a theme of its own keeps it.
    """
    for element in place.descendants():
        if isinstance(element, ui.echart) and element.props.get("theme") is None:
            element.props["theme"] = chart_theme()
            # Only as SVG can a chart follow the CSS variables of the theme
            element.props["renderer"] = "svg"


def switch(element: ui.element, name: str, *, on: bool) -> None:
    """Give an element a class, or take it away.

    Args:
        element: The element.
        name: The class.
        on: Whether the element has it from now on.
    """
    element.classes(add=name if on else "", remove="" if on else name)


def focus(element: ui.element, *, on_touch: bool = True) -> None:
    """Put the focus on an element, once the page shows it.

    An Enter within half a second belongs to the element before, and does nothing here. A
    double Enter in a box would otherwise also press what gets the focus after it.

    Args:
        element: The element. A box takes the focus in its field.
        on_touch: Whether also on a touch screen, where a box opens the keyboard.
    """
    # A hidden element takes no focus, and the browser shows it with the next picture. A box
    # in a tab that just opened needs a few more.
    skips = "false" if on_touch else 'matchMedia("(pointer: coarse)").matches'
    element.client.run_javascript(
        f"""const go = (tries) => requestAnimationFrame(() => {{
            const place = getHtmlElement({element.id});
            if (!place && tries) go(tries - 1);
            const box = place?.querySelector("input:not(.hidden), textarea") ?? place;
            if (!box || box === document.activeElement) return;
            box.focus();
            const since = performance.now();
            const skip = (event) => {{
                const isEarly = event.repeat || performance.now() - since < 500;
                if (event.key === "Enter" && isEarly) {{
                    event.preventDefault();
                    event.stopImmediatePropagation();
                }} else {{
                    document.removeEventListener("keydown", skip, true);
                }}
            }};
            document.addEventListener("keydown", skip, true);
        }});
        if (!{skips}) go(20);"""
    )
