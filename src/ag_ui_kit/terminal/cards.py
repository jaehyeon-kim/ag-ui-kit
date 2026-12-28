"""Draws a card as Textual widgets, one function for each of the twelve widgets.

The text of a card can come from an agent, so it is never read as Textual markup: each
string becomes a `Content` or a Rich `Text` as it is, without its control characters.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar

from pydantic import JsonValue
from rich import box
from rich.cells import cell_len
from rich.console import Console, ConsoleOptions, RenderableType, RenderResult
from rich.style import Style
from rich.table import Table as RichTable
from rich.text import Text as RichText
from textual.app import ComposeResult
from textual.containers import HorizontalGroup, VerticalGroup
from textual.widget import Widget
from textual.widgets import (
    Button,
    Input,
    Label,
    Markdown,
    Rule,
    Select,
    Static,
    TextArea,
)
from textual.widgets._markdown import MarkdownTable
from textual.widgets.button import ButtonVariant
from textual.widgets.markdown import MarkdownBlock

from ag_ui_kit import models
from ag_ui_kit.terminal.text import content, plain

_BUTTON_VARIANTS: dict[str, ButtonVariant] = {
    "default": "default",
    "primary": "primary",
    "danger": "error",
}


class CardButton(Button):
    """A button of a card, with the name and the value that a click carries."""

    def __init__(self, button: models.Button) -> None:
        """
        Draw a button.

        Args:
            button (models.Button): The button of the card.
        """
        super().__init__(
            content(button.label), variant=_BUTTON_VARIANTS[button.style], compact=True
        )
        self.widget_id = button.id
        self.widget_value: JsonValue = button.value


class CardSelect(Select[str]):
    """A list of a card. `sent` is the choice that the agent or the card already knows."""

    def __init__(self, select: models.Select) -> None:
        """
        Draw a list.

        Args:
            select (models.Select): The select of the card.
        """
        super().__init__(
            [(content(option.label), option.value) for option in select.options],
            prompt="Choose",
            value=Select.NULL if select.value is None else select.value,
            name=select.id,
            classes="card-field",
            compact=True,
        )
        self.sent = select.value


class _MarkdownRows(MarkdownTable):
    """A table in an answer."""

    def compose(self) -> ComposeResult:
        """Draw the rows that have arrived so far."""
        yield CardTable(self._table())

    def _table(self) -> models.Table:
        heads, rows = self._get_headers_and_rows()
        return models.Table(
            columns=[head.plain for head in heads],
            rows=[[_number(cell.plain) for cell in row] for row in rows],
        )

    async def _update_from_block(self, block: MarkdownBlock) -> None:
        """Show the rows of a later version, which the stream has read further."""
        if isinstance(block, _MarkdownRows):
            self._blocks = block._blocks
            self.query_one(CardTable).show(self._table())
        else:
            await super()._update_from_block(block)


def _number(text: str) -> models.Cell:
    """The number that a text writes, so that its column is aligned to the right."""
    try:
        number = float(text) if "." in text else int(text)
    except ValueError:
        return text
    return number if str(number) == text else text


class SafeMarkdown(Markdown):
    """Markdown that opens web and mail addresses only, and no other link."""

    DEFAULT_CSS = """
    SafeMarkdown {
        padding: 0;
        & > MarkdownBlock:last-child { margin-bottom: 0; }
        MarkdownHeader {
            content-align: left middle;
            width: 1fr;
            margin: 1 0 1 0;
            color: $foreground;
            background: transparent;
            text-style: bold;
        }
        & > MarkdownHeader:first-child { margin: 0 0 1 0; }
        MarkdownBullet { color: $text-muted; }
        MarkdownFence, MarkdownFence:light { background: $panel; color: $foreground; }
        MarkdownFence > Label { width: 1fr; padding: 0 1; }
        MarkdownBlock:dark > .code_inline { background: $panel; color: $foreground; }
        MarkdownBlock:light > .code_inline { background: $panel; color: $foreground; }
        MarkdownTable, MarkdownTable:light { background: transparent; }
        MarkdownBlockQuote, MarkdownBlockQuote:light {
            border-left: heavy $border-blurred;
            background: transparent;
        }
        MarkdownBlock { link-color: $text-primary; }
    }
    """

    def __init__(self, text: str = "") -> None:
        """
        Draw a text.

        Args:
            text (str): The Markdown source.
        """
        super().__init__(plain(text), open_links=False)

    def get_block_class(self, block_name: str) -> type[MarkdownBlock]:
        """
        Draw a table as in a card, and every other part as Textual does.

        Args:
            block_name (str): The kind of the part, as the Markdown parser names it.

        Returns:
            type[MarkdownBlock]: The widget for the part.
        """
        if block_name == "table_open":
            return _MarkdownRows
        return super().get_block_class(block_name)

    def on_markdown_link_clicked(self, event: Markdown.LinkClicked) -> None:
        """
        Open the link that the user clicked, unless it could start something else.

        Args:
            event (Markdown.LinkClicked): The click, with the address.
        """
        event.stop()
        if event.href.lower().startswith(("https://", "http://", "mailto:")):
            self.app.open_url(event.href)


class CardGroup(VerticalGroup):
    """The widgets of one card, with their styles, so that a card fits into any app."""

    DEFAULT_CSS = """
    CardGroup {
        height: auto;
        & > * { margin: 1 0 0 0; }
        & > *:first-child { margin: 0; }
        .card-title { text-style: bold; }
        .card-section { text-style: bold; }
        .card-text.-muted { color: $text-muted; }
        .card-text.-success { color: $text-success; }
        .card-text.-warning { color: $text-warning; }
        .card-text.-danger { color: $text-error; }
        SafeMarkdown { padding: 0; }
        Rule.-horizontal { margin: 1 0 0 0; color: $border-blurred 50%; }
        CardButton {
            min-width: 0;
            margin-right: 1;
            padding: 0 1;
            background: $panel;
            color: $foreground;
        }
        CardButton.-primary {
            background: $primary;
            color: $button-color-foreground;
        }
        CardButton.-error { color: $text-error; }
        CardButton:hover { background: $primary 40%; }
        CardButton:focus { text-style: bold reverse; }
        CardButton.-primary:ansi { text-style: bold reverse; }
        CardButton:ansi:focus { text-style: bold reverse underline; }
        SelectCurrent, Input { background: $panel; padding: 0 1; }
        Label { color: $text-muted; }
        .card-control { width: 1fr; max-width: 60; }
        .card-actions .card-control { margin: 0 2 0 0; }
        TextArea { height: 5; background: transparent; border: round $border-blurred; }
        TextArea:focus { border: round $border; }
    }
    """


def draw_card(card: models.Card) -> Widget:
    """
    Draw a card.

    Args:
        card (models.Card): The card.

    Returns:
        Widget: One widget that holds the drawn card.
    """
    drawn = [_DRAW[type(widget)](widget) for widget in card.widgets]
    return CardGroup(*drawn, classes="card")


def card_values(card: Widget) -> dict[str, JsonValue]:
    """
    Read what the user chose and typed in a drawn card.

    Args:
        card (Widget): The widget that holds the drawn card.

    Returns:
        dict[str, JsonValue]: The value of each select and input by its id. A select with
            no choice is None.
    """
    values: dict[str, JsonValue] = {}
    for field in card.query(".card-field"):
        name = field.name or ""
        if isinstance(field, Select):
            values[name] = None if field.is_blank() else str(field.value)
        elif isinstance(field, TextArea):
            values[name] = field.text
        elif isinstance(field, Input):
            values[name] = field.value
    return values


class CardTable(Static):
    """The rows of a table or of fields, in the colours of the theme."""

    COMPONENT_CLASSES: ClassVar[set[str]] = {
        "card-table--label",
        "card-table--line",
        "card-table--muted",
        "card-table--success",
        "card-table--warning",
        "card-table--danger",
    }
    DEFAULT_CSS = """
    CardTable {
        height: auto;
        & > .card-table--label { color: $text-muted; }
        & > .card-table--line { color: $border-blurred 60%; }
        & > .card-table--muted { color: $text-muted; }
        & > .card-table--success { color: $text-success; }
        & > .card-table--warning { color: $text-warning; }
        & > .card-table--danger { color: $text-error; }
    }
    """

    def __init__(self, rows: models.Table | models.Fields) -> None:
        """
        Draw a table, or fields with their labels.

        Args:
            rows (models.Table | models.Fields): The widget of the card.
        """
        super().__init__()
        self._rows = rows

    def show(self, rows: models.Table) -> None:
        """
        Draw other rows in the place of these.

        Args:
            rows (models.Table): The table as it is now.
        """
        self._rows = rows
        self.refresh(layout=True)

    def render(self) -> RenderableType:
        """
        Lay out the rows.

        Returns:
            RenderableType: What Rich draws in the width that the card has.
        """
        styles = {
            part: self.get_component_rich_style(f"card-table--{part}", partial=True)
            for part in ("label", "line", "muted", "success", "warning", "danger")
        }
        if isinstance(self._rows, models.Fields):
            pairs = [(field.label, _rich(field.value)) for field in self._rows.fields]
            return _pairs(pairs, styles["label"])
        return _Rows(self._rows, styles)


@dataclass
class _Rows:
    """A table, or a block of labels and values for each row where a table has no room."""

    table: models.Table
    styles: dict[str, Style]

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> RenderResult:
        """Choose the form that fits, and draw it."""
        cells = [[self._cell(cell) for cell in row] for row in self.table.rows]
        heads = [_rich(name) for name in self.table.columns]
        if widths := _widths([heads, *cells], options.max_width):
            yield self._as_table(heads, cells, widths)
            return
        for number, row in enumerate(cells):
            if number:
                yield RichText("─" * options.max_width, style=self.styles["line"])
            pairs = list(zip(self.table.columns, row, strict=True))
            yield _pairs(pairs, self.styles["label"])

    def _as_table(
        self, heads: list[RichText], cells: list[list[RichText]], widths: list[int]
    ) -> RichTable:
        table = RichTable(
            box=box.SIMPLE_HEAD,
            show_edge=False,
            pad_edge=False,
            header_style=self.styles["label"],
            border_style=self.styles["line"],
        )
        for column, (head, width) in enumerate(zip(heads, widths, strict=True)):
            right = self.table.is_numeric(column)
            table.add_column(head, width=width, justify="right" if right else "left")
        for row in cells:
            table.add_row(*row)
        return table

    def _cell(self, cell: models.Cell) -> RichText:
        text = _rich("" if cell is None else str(cell))
        if meaning := self.table.badges.get(str(cell)):
            text.stylize(self.styles[meaning])
        return text


def _widths(rows: list[list[RichText]], room: int) -> list[int]:
    """
    Divide the room between the columns, so that text wraps and no word is cut.

    Args:
        rows (list[list[RichText]]): The cells, with the heads first.
        room (int): The width for the whole table.

    Returns:
        list[int]: The width of each column, or nothing when the longest words need more.
    """
    columns = list(zip(*rows, strict=True))
    widths = [
        max((cell_len(w) for cell in column for w in cell.plain.split()), default=1)
        for column in columns
    ]
    wanted = [max(1, *(cell.cell_len for cell in column)) for column in columns]
    # Three spaces lie between two columns
    left = room - sum(widths) - 3 * (len(columns) - 1)
    if left < 0 and len(rows) > 1:
        return []
    while left > 0 and any(w < full for w, full in zip(widths, wanted, strict=True)):
        # The column that lacks most gets the next space
        column = max(range(len(widths)), key=lambda c: wanted[c] - widths[c])
        widths[column] += 1
        left -= 1
    return widths


def _pairs(pairs: list[tuple[str, RichText]], label: Style) -> RichTable:
    """Labels and values in two columns."""
    grid = RichTable.grid(padding=(0, 3, 0, 0))
    grid.add_column(style=label)
    grid.add_column(overflow="fold")
    for name, value in pairs:
        grid.add_row(_rich(name), value)
    return grid


def _rich(text: str) -> RichText:
    """A text for a table, which Rich draws."""
    return RichText(plain(text))


def _text(widget: models.Text) -> Widget:
    return Static(content(widget.text), classes=f"card-text -{widget.style}")


def _markdown(widget: models.Markdown) -> Widget:
    return SafeMarkdown(widget.text)


def _header(widget: models.Header) -> Widget:
    lines: list[Widget] = [Static(content(widget.text), classes="card-title")]
    if widget.subtitle:
        lines.append(Static(content(widget.subtitle), classes="card-text -muted"))
    return VerticalGroup(*lines)


def _section(widget: models.Section) -> Widget:
    lines: list[Widget] = [Static(content(widget.title), classes="card-section")]
    if widget.text:
        lines.append(Static(content(widget.text)))
    return VerticalGroup(*lines)


def _fields(widget: models.Fields) -> Widget:
    return CardTable(widget)


def _image(widget: models.Image) -> Widget:
    # A terminal cannot be relied on to draw a picture, so it says what the picture shows
    lines = [f"[Image] {widget.alt}"]
    if widget.caption:
        lines.append(widget.caption)
    if not widget.url.lower().startswith("data:"):
        lines.append(widget.url)
    return Static(content("\n".join(lines)), classes="card-text -muted")


def _divider(widget: models.Divider) -> Widget:
    return Rule()


def _table(widget: models.Table) -> Widget:
    lines: list[Widget] = [CardTable(widget)]
    if widget.caption:
        lines.append(Static(content(widget.caption), classes="card-text -muted"))
    return VerticalGroup(*lines)


def _button(widget: models.Button) -> Widget:
    return CardButton(widget)


def _select(widget: models.Select) -> Widget:
    select = CardSelect(widget)
    return VerticalGroup(Label(content(widget.label)), select, classes="card-control")


def _input(widget: models.Input) -> Widget:
    box: Widget
    if widget.multiline:
        box = TextArea(
            plain(widget.value),
            placeholder=content(widget.placeholder),
            name=widget.id,
            classes="card-field",
        )
    else:
        box = Input(
            plain(widget.value),
            placeholder=plain(widget.placeholder),
            name=widget.id,
            classes="card-field",
            compact=True,
        )
    return VerticalGroup(Label(content(widget.label)), box, classes="card-control")


def _actions(widget: models.Actions) -> Widget:
    drawn = [_DRAW[type(item)](item) for item in widget.items]
    return HorizontalGroup(*drawn, classes="card-actions")


_DRAW: dict[type[Any], Callable[[Any], Widget]] = {
    models.Text: _text,
    models.Markdown: _markdown,
    models.Header: _header,
    models.Section: _section,
    models.Fields: _fields,
    models.Image: _image,
    models.Divider: _divider,
    models.Actions: _actions,
    models.Button: _button,
    models.Select: _select,
    models.Input: _input,
    models.Table: _table,
}
