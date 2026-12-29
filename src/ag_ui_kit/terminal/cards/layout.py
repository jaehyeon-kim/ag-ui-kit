"""Draws the widgets that divide a card."""

from __future__ import annotations

from typing import Any

from textual.containers import HorizontalGroup, VerticalGroup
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

    def on_mount(self) -> None:
        """Choose the form for the width of the terminal."""
        self.on_resize()

    def on_resize(self) -> None:
        """Choose the form again when the terminal changes its width."""
        self.set_class(self.app.size.width < _WIDE, "-narrow")


def _columns(widget: models.Columns, drawing: Drawing) -> Widget:
    path = drawing.path
    widths = widget.widths or [1] * len(widget.columns)
    whole = sum(widths)
    columns = []
    for (place, widgets), width in zip(widget.groups(), widths, strict=True):
        drawn = drawing.draw(widgets, (*path, *place))
        inside = VerticalGroup(*drawn, classes="card-widgets")
        # As a share, because Textual reads no number such as 1e-05
        inside.styles.width = f"{max(width / whole * 100, 0.01):.2f}fr"
        columns.append(inside)
    return CardColumns(*columns, classes="card-columns")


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
    models.Tabs: _tabs,
    models.Collapsible: _collapsible,
}
