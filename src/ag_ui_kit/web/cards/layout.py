"""Draws the widgets that divide a card."""

from __future__ import annotations

from functools import partial
from typing import Any

from nicegui import ui

from ag_ui_kit import models
from ag_ui_kit.web.cards.base import Draw, Drawing, opened
from ag_ui_kit.web.elements import icon_button


def _draw_divider(widget: models.Divider, drawing: Drawing) -> None:
    """Draw a line."""
    ui.separator().classes("agk-line")


def _draw_columns(widget: models.Columns, drawing: Drawing) -> None:
    """Draw widgets side by side, or below each other in a narrow card."""
    path = drawing.path
    widths = widget.widths or [1] * len(widget.columns)
    with (
        ui.element("div").classes("agk-columns-place"),
        ui.element("div").classes("agk-columns") as columns,
    ):
        # The numbers are checked by the model. A long word may not widen its column.
        shares = " ".join(f"minmax(0, {float(width)}fr)" for width in widths)
        columns.style["--agk-widths"] = shares
        for place, widgets in widget.groups():
            with ui.column().classes("agk-column-widgets"):
                drawing.draw(widgets, (*path, *place))


# At either end, the row goes on from the other one
_MOVE = """(event) => {
    const row = event.target.closest(".agk-carousel").querySelector(".agk-slides");
    const last = row.scrollWidth - row.clientWidth;
    const step = STEP * (row.firstElementChild.offsetWidth + 12);
    const isAtEnd = STEP > 0 ? row.scrollLeft >= last - 4 : row.scrollLeft <= 4;
    row.scrollTo({left: isAtEnd ? (STEP > 0 ? 0 : last) : row.scrollLeft + step});
}"""


def _draw_carousel(widget: models.Carousel, drawing: Drawing) -> None:
    """Draw small cards in a row that scrolls, with two buttons that move it."""
    path, labels = drawing.path, drawing.labels
    count = len(widget.slides)
    with ui.element("div").classes(f"agk-carousel agk-carousel-{min(count, 4)}"):
        with ui.element("ul").classes("agk-slides") as row:
            # The row takes the keyboard, because its cards may have no button
            row.props["role"] = "list"
            row.props["tabindex"] = "0"
            for place, widgets in widget.groups():
                with (
                    ui.element("li").classes("agk-slide"),
                    ui.column().classes("agk-column-widgets"),
                ):
                    drawing.draw(widgets, (*path, *place))
        with ui.element("div").classes("agk-slide-buttons"):
            sides = (
                ("sym_r_chevron_left", labels.earlier, "-1"),
                ("sym_r_chevron_right", labels.further, "1"),
            )
            for icon, name, step in sides:
                button = icon_button(icon, name)
                button.on("click", js_handler=_MOVE.replace("STEP", step))


def _draw_tabs(widget: models.Tabs, drawing: Drawing) -> None:
    """Draw a row of tabs, and the widgets of the one that is open."""
    path = drawing.path
    first = drawing.before.tab(path, widget)
    # Two tabs may have the same label, so the place is the name
    with ui.tabs().classes("agk-tabs") as tabs:
        for number, tab in enumerate(widget.tabs):
            ui.tab(str(number), tab.label).props("no-caps")
    tabs.props("dense align=left outside-arrows mobile-arrows")
    with ui.tab_panels(tabs, value=str(first), animated=False).classes("agk-panels"):
        for number, (place, widgets) in enumerate(widget.groups()):
            opener = partial(tabs.set_value, str(number))
            with (
                ui.tab_panel(str(number)).classes("agk-panel-widgets"),
                opened(drawing, opener),
            ):
                drawing.draw(widgets, (*path, *place))
    drawing.tabs[path] = (widget, lambda: int(tabs.value or 0))


def _draw_collapsible(widget: models.Collapsible, drawing: Drawing) -> None:
    """Draw a line that opens and closes the widgets below it."""
    path = drawing.path
    is_open = drawing.before.is_open(path, widget)
    part = ui.expansion(widget.title, value=is_open).classes("agk-collapsible")
    part.props("dense header-class=agk-collapsible-line")
    part.props("expand-icon=sym_r_expand_more")
    # Without it, Quasar adds a word in the language of its own
    part.props["toggle-aria-label"] = widget.title
    inside = ui.column().classes("agk-collapsible-widgets")
    inside.move(part)
    with opened(drawing, part.open), inside:
        for place, widgets in widget.groups():
            drawing.draw(widgets, (*path, *place))
    drawing.parts[path] = (widget, lambda: bool(part.value))


DRAW: dict[type[Any], Draw] = {
    models.Divider: _draw_divider,
    models.Columns: _draw_columns,
    models.Carousel: _draw_carousel,
    models.Tabs: _draw_tabs,
    models.Collapsible: _draw_collapsible,
}
