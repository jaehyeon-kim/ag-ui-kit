"""Draws the widgets that show text."""

from __future__ import annotations

import json
from typing import Any

from nicegui import ui

from ag_ui_kit import models
from ag_ui_kit.client.interrupts import in_order
from ag_ui_kit.web.cards.base import Draw, Drawing, draw_sign, draw_title
from ag_ui_kit.web.elements import icon_button
from ag_ui_kit.web.markdown import code_html, draw_markdown


def _draw_text(widget: models.Text, drawing: Drawing) -> None:
    """Draw plain text, with its line ends."""
    ui.label(widget.text).classes(f"agk-text agk-text-{widget.style}")


def _draw_markdown(widget: models.Markdown, drawing: Drawing) -> None:
    """Draw formatted text."""
    draw_markdown(widget.text)


def _draw_header(widget: models.Header, drawing: Drawing) -> None:
    """Draw the title of a card."""
    with ui.column().classes("agk-heading"):
        ui.label(widget.text).classes("agk-heading-text").props(
            "role=heading aria-level=2"
        )
        if widget.subtitle:
            ui.label(widget.subtitle).classes("agk-small")


def _draw_section(widget: models.Section, drawing: Drawing) -> None:
    """Draw a titled paragraph."""
    with ui.column().classes("agk-section"):
        draw_title(widget.title)
        if widget.text:
            ui.label(widget.text).classes("agk-text")


def _draw_fields(widget: models.Fields, drawing: Drawing) -> None:
    """Draw labels beside their values."""
    with ui.grid().classes("agk-fields"):
        for entry in widget.fields:
            ui.label(entry.label).classes("agk-field-name")
            ui.label(in_order(entry.value)).classes("agk-text")


def _draw_alert(widget: models.Alert, drawing: Drawing) -> None:
    """Draw a box in the colour of its meaning, with a sign."""
    with ui.row().classes(f"agk-alert agk-alert-{widget.style}") as place:
        place.props["role"] = "note"
        draw_sign(widget.style, getattr(drawing.labels, f"alert_{widget.style}"))
        with ui.column().classes("agk-alert-words"):
            ui.label(widget.title).classes("agk-section-title")
            if widget.text:
                ui.label(widget.text).classes("agk-text")


def _draw_badges(widget: models.Badges, drawing: Drawing) -> None:
    """Draw the words side by side, as in a table."""
    with ui.element("ul").classes("agk-badges"):
        for badge in widget.items:
            with ui.element("li"):
                ui.label(badge.text).classes(f"agk-badge agk-badge-{badge.style}")


def _draw_code(widget: models.Code, drawing: Drawing) -> None:
    """Draw code in the colours of its language, with a button that copies it."""
    with ui.column().classes("agk-code"):
        if widget.title:
            ui.label(widget.title).classes("agk-code-title")
        with ui.element("div").classes("agk-code-place"):
            labels = drawing.labels
            copy = icon_button("sym_r_content_copy", labels.copy_code)
            copy.classes("agk-code-copy")
            texts = json.dumps([widget.text, labels.copied])
            copy.on("click", js_handler=f"(event) => agk.press(event, ...{texts})")
            # The colours come as HTML, which `code_html` makes from text alone
            block = ui.html(code_html(widget.text, widget.language), sanitize=False)
            block.classes("agk-markdown")
            # A long line scrolls, which the keyboard needs the focus for
            block.props["tabindex"] = "0"
            block.props["role"] = "region"
            block.props["aria-label"] = widget.title or widget.language or "Code"


DRAW: dict[type[Any], Draw] = {
    models.Text: _draw_text,
    models.Markdown: _draw_markdown,
    models.Header: _draw_header,
    models.Section: _draw_section,
    models.Fields: _draw_fields,
    models.Alert: _draw_alert,
    models.Badges: _draw_badges,
    models.Code: _draw_code,
}
