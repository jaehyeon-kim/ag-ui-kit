"""Draws a card as Textual widgets, one function for each widget.

The text of a card can come from an agent, so it is never read as Textual markup: each
string becomes a `Content` or a Rich `Text` as it is, without its control characters. The
functions stand in the same six files as the models: `text`, `charts`, `data`, `layout`,
`forms` and `media`.
"""

from __future__ import annotations

from pydantic import JsonValue
from textual.containers import VerticalGroup
from textual.widget import Widget
from textual.widgets import Input

from ag_ui_kit import models
from ag_ui_kit.client.kept import Kept
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.client.media import Media
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.terminal.cards import charts, data, forms, layout, media, text
from ag_ui_kit.terminal.cards.base import CardControl, Drawing
from ag_ui_kit.terminal.cards.forms import CardBoxes, CardButton, CardSelect
from ag_ui_kit.terminal.cards.layout import CardPart, CardTabs
from ag_ui_kit.terminal.markdown import CodeBlock, SafeMarkdown, copy_text
from ag_ui_kit.terminal.rows import CardTable

__all__ = [
    "DRAW",
    "CardBoxes",
    "CardButton",
    "CardControl",
    "CardGroup",
    "CardSelect",
    "CardTable",
    "CodeBlock",
    "SafeMarkdown",
    "card_values",
    "check_card",
    "copy_text",
    "draw_card",
    "forget_passwords",
    "keep_card",
]

DRAW = {
    **text.DRAW,
    **charts.DRAW,
    **data.DRAW,
    **layout.DRAW,
    **forms.DRAW,
    **media.DRAW,
}
"""The drawing function of each widget."""


class CardGroup(VerticalGroup):
    """The widgets of one card, with their styles, so that a card fits into any app."""

    DEFAULT_CSS = """
    CardGroup {
        height: auto;
        & > * { margin: 1 0 0 0; }
        & > *:first-child { margin: 0; }
        .card-widgets { height: auto; padding: 0; }
        .card-widgets > * { margin: 1 0 0 0; }
        .card-widgets > *:first-child { margin: 0; }
        .card-title { text-style: bold; }
        .card-section { text-style: bold; }
        .card-text.-muted { color: $text-muted; }
        .card-text.-info { color: $text-primary; }
        .card-text.-success { color: $text-success; }
        .card-text.-warning { color: $text-warning; }
        .card-text.-danger { color: $text-error; }

        .card-alert { border: round $primary; padding: 0 1; }
        .card-alert.-success { border: round $success; }
        .card-alert.-warning { border: round $warning; }
        .card-alert.-danger { border: round $error; }
        .card-alert.-info .card-section { color: $text-primary; }
        .card-alert.-success .card-section { color: $text-success; }
        .card-alert.-warning .card-section { color: $text-warning; }
        .card-alert.-danger .card-section { color: $text-error; }

        .card-badge { width: auto; margin: 0 1 0 0; background: $panel; }
        .card-badge.-muted { color: $text-muted; }
        .card-badge.-info { background: $primary-muted; color: $text-primary; }
        .card-badge.-success { background: $success-muted; color: $text-success; }
        .card-badge.-warning { background: $warning-muted; color: $text-warning; }
        .card-badge.-danger { background: $error-muted; color: $text-error; }

        SafeMarkdown { padding: 0; }
        Rule.-horizontal { margin: 1 0 0 0; color: $foreground 30%; }

        .card-grid { height: auto; grid-gutter: 1 2; }
        .card-metric Sparkline { width: 1fr; max-width: 30; }
        Sparkline.-muted > .sparkline--max-color { color: $text-muted; }
        Sparkline.-muted > .sparkline--min-color { color: $text-muted 40%; }
        Sparkline.-success > .sparkline--max-color { color: $success; }
        Sparkline.-success > .sparkline--min-color { color: $success 40%; }
        Sparkline.-danger > .sparkline--max-color { color: $error; }
        Sparkline.-danger > .sparkline--min-color { color: $error 40%; }

        .card-name { width: 1fr; }
        .card-beside { width: auto; max-width: 50%; margin: 0 0 0 2; }
        ProgressBar, ProgressBar Bar { width: 1fr; }
        ProgressBar Bar > .bar--bar, ProgressBar Bar > .bar--complete {
            color: $primary;
            background: $border-blurred;
        }
        .-muted Bar > .bar--bar, .-muted Bar > .bar--complete { color: $text-muted; }
        .-success Bar > .bar--bar, .-success Bar > .bar--complete { color: $success; }
        .-warning Bar > .bar--bar, .-warning Bar > .bar--complete { color: $warning; }
        .-danger Bar > .bar--bar, .-danger Bar > .bar--complete { color: $error; }

        CardTree { height: auto; max-height: 20; background: transparent; }
        CardTree:focus { background-tint: transparent; }
        CardTree > .tree--guides { color: $border-blurred; }
        TablePages > .card-pages { color: $text-muted; }
        TablePages:focus > .card-pages { background: $primary 30%; color: $foreground; }

        .card-columns { height: auto; }
        .card-columns > .card-widgets { margin: 0 2 0 0; }
        .card-columns > .card-widgets:last-child { margin: 0; }
        .card-columns.-narrow { layout: vertical; }
        .card-columns.-narrow > .card-widgets { margin: 1 0 0 0; }
        .card-columns.-narrow > .card-widgets:first-child { margin: 0; }
        .card-slides {
            height: auto;
            scrollbar-size-horizontal: 1;
            scrollbar-color: $foreground 25%;
            scrollbar-color-hover: $foreground 40%;
            scrollbar-color-active: $primary;
            scrollbar-background: $foreground 6%;
            scrollbar-background-hover: $foreground 6%;
            scrollbar-background-active: $foreground 6%;
        }
        .card-slides > .card-widgets {
            width: 30;
            margin: 0 1 0 0;
            padding: 0 1;
            border: round $foreground 30%;
        }
        .card-slides:focus > .card-widgets { border: round $primary; }
        CardTabs { height: auto; }
        CardTabs ContentSwitcher { height: auto; }
        CardTabs TabPane.card-widgets { height: auto; padding: 1 0 0 0; }
        Collapsible {
            background: transparent;
            border: none;
            padding: 0;
            &:focus-within { background-tint: transparent; }
            &:ansi { background: transparent; border: none; }
        }
        Collapsible > Contents { padding: 0 0 0 2; }
        CollapsibleTitle { padding: 0; width: 1fr; color: $foreground; }

        .card-picture { width: auto; height: auto; max-width: 100%; max-height: 24; }
        .card-link { color: $text-primary; }
        .card-link:hover { text-style: underline; }
        .card-link:focus { background: $primary 30%; text-style: bold; }

        CardButton {
            min-width: 0;
            max-width: 100%;
            margin-right: 1;
            padding: 0 1;
        }
        CardButton.-style-default { background: $panel; color: $foreground; }
        & > CardButton { margin: 1 0 0 0; }
        & > CardButton:first-child { margin: 0; }
        CardButton.-primary {
            background: $primary;
            color: $button-color-foreground;
        }
        CardButton.-style-default.-error { background: $panel; color: $text-error; }
        CardButton:hover, CardButton.-style-default.-error:hover {
            background: $primary 40%;
        }
        CardButton:focus { text-style: bold reverse; }
        CardButton.-primary:ansi { text-style: bold reverse; }
        CardButton:ansi:focus { text-style: bold reverse underline; }
        SelectCurrent, Input { background: $panel; padding: 0 1; }
        Input.-invalid { color: $text-error; }
        CardBoxes { height: auto; max-height: 10; background: transparent; }
        CardBoxes:focus { background-tint: transparent; }
        CardBoxes > .option-list--option { padding: 0 1; }
        CardBoxes > .option-list--option-highlighted {
            background: transparent;
            color: $foreground;
            text-style: none;
        }
        CardBoxes:focus > .option-list--option-highlighted {
            background: $primary 30%;
            text-style: bold;
        }
        .card-menu CollapsibleTitle { background: $panel; padding: 0 1; }
        .card-menu CollapsibleTitle:focus { background: $primary 30%; }
        .card-menu > Contents { padding: 0; }
        CardCheckbox, CardCheckbox:focus {
            background: transparent;
            background-tint: transparent;
            border: none;
            padding: 0;
        }
        CardCheckbox > .toggle--button, CardCheckbox.-on > .toggle--button {
            background: transparent;
            color: $foreground;
        }
        CardCheckbox:focus > .toggle--label { background: $primary 30%; text-style: bold; }
        Switch, Switch:focus { border: none; padding: 0; height: 1; background: $panel; }
        Switch:focus { background: $primary 30%; }
        Switch > .switch--slider { color: $border-blurred; background: $panel; }
        Switch.-on > .switch--slider { color: $success; }
        .card-stars { color: $text-warning; width: auto; }
        .card-stars:focus { background: $primary 30%; }
        .card-end { width: 8; }
        Label { color: $text-muted; }
        .card-problem { color: $text-error; }
        .card-control { width: 1fr; min-width: 20; max-width: 60; }
        .card-actions .card-control { margin: 0 2 0 0; }
        TextArea { height: 5; background: transparent; border: round $border-blurred; }
        TextArea:focus { border: round $border; }
    }
    """


def draw_card(
    card: models.Card,
    labels: Labels | None = None,
    *,
    components: ComponentRegistry | None = None,
    media: Media | None = None,
    before: Kept | None = None,
) -> Widget:
    """
    Draw a card.

    Args:
        card (models.Card): The card.
        labels (Labels | None): The texts of the interface, for another language.
        components (ComponentRegistry | None): Functions that draw custom widgets.
        media (Media | None): From which servers pictures are loaded.
        before (Kept | None): What `keep_card` read from the last drawing of the card.

    Returns:
        Widget: One widget that holds the drawn card.
    """
    drawing = Drawing(
        DRAW,
        any(isinstance(widget, models.Button) for widget in card.actions()),
        labels or Labels(),
        components or ComponentRegistry(),
        media or Media(),
        before or Kept(),
    )
    return CardGroup(*drawing.draw(card.widgets), classes="card")


def card_values(card: Widget) -> dict[str, JsonValue]:
    """
    Read what the user chose and typed in a drawn card.

    Args:
        card (Widget): The widget that holds the drawn card.

    Returns:
        dict[str, JsonValue]: The answer of each list and box by its id, in the type that
            the model of the widget names.
    """
    return {control.box.id: control.answer() for control in card.query(CardControl)}


def check_card(card: Widget) -> bool:
    """
    Say below each box why it cannot be sent, and go to the first of them.

    Args:
        card (Widget): The widget that holds the drawn card.

    Returns:
        bool: Whether a button can send the answers.
    """
    wrong = [control for control in card.query(CardControl) if not control.check()]
    if wrong:
        wrong[0].show_and_focus()
    return not wrong


def keep_card(card: Widget) -> Kept:
    """
    Read what the user typed and opened, for the next drawing of the same card.

    Args:
        card (Widget): The widget that holds the drawn card.

    Returns:
        Kept: The values of the boxes without passwords, and the open parts.
    """
    kept = Kept()
    for control in card.query(CardControl):
        kept.keep(control.box, control.given())
    for part in card.query(CardPart):
        kept.parts[part.path] = (part.widget, not part.collapsed)
    for tabs in card.query(CardTabs):
        kept.tabs[tabs.path] = (tabs.widget, tabs.number)
    return kept


def forget_passwords(card: Widget) -> None:
    """
    Empty the boxes for a password in a drawn card.

    Args:
        card (Widget): The widget that holds the drawn card.
    """
    for typed in card.query(".card-field"):
        if isinstance(typed, Input) and typed.password:
            typed.clear()
