"""Draws the widgets that show text."""

from __future__ import annotations

from typing import Any

from textual.containers import VerticalGroup
from textual.widget import Widget
from textual.widgets import Static

from ag_ui_kit import models
from ag_ui_kit.terminal.cards.base import (
    SIGNS,
    Draw,
    Drawing,
    Lines,
    LinesLayout,
    muted,
    title,
)
from ag_ui_kit.terminal.markdown import SafeMarkdown, code_block
from ag_ui_kit.terminal.rows import CardTable
from ag_ui_kit.terminal.text import content


def _text(widget: models.Text, drawing: Drawing) -> Widget:
    return Static(content(widget.text), classes=f"card-text -{widget.style}")


def _markdown(widget: models.Markdown, drawing: Drawing) -> Widget:
    return SafeMarkdown(widget.text, drawing.labels)


def _header(widget: models.Header, drawing: Drawing) -> Widget:
    lines: list[Widget] = [Static(content(widget.text), classes="card-title")]
    if widget.subtitle:
        lines.append(muted(widget.subtitle))
    return VerticalGroup(*lines)


def _section(widget: models.Section, drawing: Drawing) -> Widget:
    lines: list[Widget] = [title(widget.title)]
    if widget.text:
        lines.append(Static(content(widget.text)))
    return VerticalGroup(*lines)


def _fields(widget: models.Fields, drawing: Drawing) -> Widget:
    return CardTable(widget)


def _alert(widget: models.Alert, drawing: Drawing) -> Widget:
    """A frame in the colour of the meaning."""
    lines: list[Widget] = [title(f"{SIGNS[widget.style]}{widget.title}")]
    if widget.text:
        lines.append(Static(content(widget.text)))
    return VerticalGroup(*lines, classes=f"card-alert -{widget.style}")


class _WordsLayout(LinesLayout):
    gap = 0


class _Words(Lines):
    """Short words side by side."""

    _in_lines = _WordsLayout()


def _badges(widget: models.Badges, drawing: Drawing) -> Widget:
    return _Words(
        *(
            Static(content(f" {badge.text} "), classes=f"card-badge -{badge.style}")
            for badge in widget.items
        )
    )


def _code(widget: models.Code, drawing: Drawing) -> Widget:
    code = code_block(widget.text, widget.language or "", drawing.labels)
    return VerticalGroup(*([title(widget.title)] if widget.title else []), code)


DRAW: dict[type[Any], Draw] = {
    models.Text: _text,
    models.Markdown: _markdown,
    models.Header: _header,
    models.Section: _section,
    models.Fields: _fields,
    models.Alert: _alert,
    models.Badges: _badges,
    models.Code: _code,
}
