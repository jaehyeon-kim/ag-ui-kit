"""Draws the widgets that divide a card."""

from __future__ import annotations

from typing import Any

from textual.containers import HorizontalGroup, HorizontalScroll, VerticalGroup
from textual.widget import Widget
from textual.widgets import Collapsible, Rule, TabbedContent, TabPane

from ag_ui_kit import models
from ag_ui_kit.client.kept import Path
from ag_ui_kit.terminal.cards.base import Draw, Drawing
from ag_ui_kit.terminal.text import content

_WIDE = 80
"""In a narrower terminal, columns stand below each other."""


def _divider(widget: models.Divider, drawing: Drawing) -> Widget:
    return Rule()


class CardColumns(HorizontalGroup):
    """Widgets side by side, or below each other in a narrow terminal."""

    def __init__(self, *columns: Widget, widths: list[str]) -> None:
        """
        Prepare the columns.

        Args:
            *columns (Widget): What each column holds.
            widths (list[str]): The width of each column when they are side by side.
        """
        super().__init__(*columns, classes="card-columns")
        self._widths = widths

    def on_mount(self) -> None:
        """Choose the form for the width of the terminal."""
        self.on_resize()

    def on_resize(self) -> None:
        """Choose the form again when the terminal changes its width."""
        is_narrow = self.app.size.width < _WIDE
        self.set_class(is_narrow, "-narrow")
        for column, width in zip(self.children, self._widths, strict=True):
            # Below each other, a share of 40fr would be 40 times the width of the card
            column.styles.width = "1fr" if is_narrow else width


def _columns(widget: models.Columns, drawing: Drawing) -> Widget:
    path = drawing.path
    widths = widget.widths or [1] * len(widget.columns)
    whole = sum(widths)
    columns = [
        VerticalGroup(*drawing.draw(widgets, (*path, *place)), classes="card-widgets")
        for place, widgets in widget.groups()
    ]
    # As a share, because Textual reads no number such as 1e-05
    shares = [f"{max(width / whole * 100, 0.01):.2f}fr" for width in widths]
    return CardColumns(*columns, widths=shares)


class CardSlides(HorizontalScroll):
    """The row of a carousel. An arrow key moves it by one card, and not by one column."""

    def action_scroll_left(self) -> None:
        """Go to the card before."""
        self._go(-1)

    def action_scroll_right(self) -> None:
        """Go to the next card."""
        self._go(1)

    def _go(self, step: int) -> None:
        """Move by some cards from the one that is at the left side."""
        width = self.children[0].outer_size.width + 1
        self.scroll_to(x=(round(self.scroll_target_x / width) + step) * width)


def _carousel(widget: models.Carousel, drawing: Drawing) -> Widget:
    slides = [
        VerticalGroup(
            *drawing.draw(widgets, (*drawing.path, *place)), classes="card-widgets"
        )
        for place, widgets in widget.groups()
    ]
    return CardSlides(*slides, classes="card-slides")


class CardTabs(TabbedContent):
    """The tabs of a card, which know their place in it."""

    def __init__(self, tabs: models.Tabs, path: Path, first: int) -> None:
        """
        Prepare the tabs. `draw` adds what they hold.

        Args:
            tabs (models.Tabs): The widget of the card.
            path (Path): Its place.
            first (int): The number of the tab that is open.
        """
        super().__init__(initial=f"tab-{first}")
        self.widget, self.path = tabs, path
        self._first = first

    @property
    def number(self) -> int:
        """The number of the open tab."""
        _, _, number = self.active.rpartition("-")
        return int(number) if number else self._first


def _tabs(widget: models.Tabs, drawing: Drawing) -> Widget:
    path = drawing.path
    tabs = CardTabs(widget, path, drawing.before.tab(path, widget))
    for number, (place, widgets) in enumerate(widget.groups()):
        inside = drawing.draw(widgets, (*path, *place))
        name = content(" ".join(widget.tabs[number].label.split()))
        pane = TabPane(name, *inside, id=f"tab-{number}", classes="card-widgets")
        tabs.compose_add_child(pane)
    return tabs


class CardPart(Collapsible):
    """A part of a card that opens, which knows its place."""

    def __init__(
        self, part: models.Collapsible, path: Path, *children: Widget, is_open: bool
    ) -> None:
        """
        Draw the line and what is below it.

        Args:
            part (models.Collapsible): The widget of the card.
            path (Path): Its place.
            *children (Widget): What the part holds.
            is_open (bool): Whether it is open.
        """
        # As content, because Textual reads a text as markup
        name: Any = content(" ".join(part.title.split()))
        super().__init__(*children, title=name, collapsed=not is_open)
        self.widget, self.path = part, path


def _collapsible(widget: models.Collapsible, drawing: Drawing) -> Widget:
    path = drawing.path
    is_open = drawing.before.is_open(path, widget)
    inside = [
        one
        for place, widgets in widget.groups()
        for one in drawing.draw(widgets, (*path, *place))
    ]
    group = VerticalGroup(*inside, classes="card-widgets")
    return CardPart(widget, path, group, is_open=is_open)


DRAW: dict[type[Any], Draw] = {
    models.Divider: _divider,
    models.Columns: _columns,
    models.Carousel: _carousel,
    models.Tabs: _tabs,
    models.Collapsible: _collapsible,
}
