"""Draws a card as NiceGUI elements, one function for each widget.

The text of a card can come from an agent. It is set as text, which the browser never reads
as HTML, and Markdown keeps only the HTML that Markdown itself makes. The functions stand in
the same six files as the models: `text`, `charts`, `data`, `layout`, `forms` and `media`.
"""

from __future__ import annotations

from dataclasses import replace

from nicegui import ui

from ag_ui_kit import models
from ag_ui_kit.client.kept import Kept
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.client.media import Media
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.web.cards import charts, data, forms, layout, media, text
from ag_ui_kit.web.cards.base import Drawing, OnAction
from ag_ui_kit.web.theme import load_styles

__all__ = ["DRAW", "Drawing", "OnAction", "draw_again", "draw_card"]

DRAW = {
    **text.DRAW,
    **charts.DRAW,
    **data.DRAW,
    **layout.DRAW,
    **forms.DRAW,
    **media.DRAW,
}
"""The drawing function of each widget."""


def draw_card(
    card: models.Card,
    on_action: OnAction | None = None,
    *,
    no_rows: str | None = None,
    labels: Labels | None = None,
    components: ComponentRegistry | None = None,
    media: Media | None = None,
) -> ui.card:
    """Draw a card at the current place of the page.

    Args:
        card: The card.
        on_action: Called when the user clicks a button, or makes a choice in a card without
            a button.
        no_rows: What an empty table or chart says. Without it, the text of `labels`.
        labels: The texts of the interface, for another language.
        components: Functions that draw widgets of your own.
        media: From which server the images of a map come.

    Returns:
        The NiceGUI element that holds the card.
    """
    labels = labels or Labels()
    if no_rows is not None:
        labels = replace(labels, no_rows=no_rows)
    element, _ = draw_again(
        card, on_action, labels=labels, components=components, media=media
    )
    return element


def draw_again(
    card: models.Card,
    on_action: OnAction | None = None,
    *,
    labels: Labels | None = None,
    components: ComponentRegistry | None = None,
    media: Media | None = None,
    before: Kept | None = None,
) -> tuple[ui.card, Drawing]:
    """Draw a card with what the user did in its last drawing.

    Args:
        card: The card.
        on_action: Called for a click or a choice.
        labels: The texts of the interface.
        components: Functions that draw widgets of the application.
        media: From which server the images of a map come.
        before: What the last drawing kept.

    Returns:
        The element that holds the card, and the drawing, whose `kept` is for the next one.
    """
    drawing = Drawing(
        DRAW,
        on_action,
        any(isinstance(widget, models.Button) for widget in card.actions()),
        labels or Labels(),
        components or ComponentRegistry(),
        media or Media(),
        before or Kept(),
    )
    load_styles()
    with ui.card().classes("agk agk-card").props("flat") as element:
        drawing.draw(card.widgets)
    return element, drawing
