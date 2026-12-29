"""Draws a card as Textual widgets, one function for each widget.

The text of a card can come from an agent, so it is never read as Textual markup: each
string becomes a `Content` or a Rich `Text` as it is, without its control characters.
"""

import contextlib
import os
import shutil
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar

from markdown_it.token import Token
from pydantic import JsonValue
from rich import box
from rich.cells import cell_len
from rich.console import Console, ConsoleOptions, RenderableType, RenderResult
from rich.style import Style
from rich.table import Table as RichTable
from rich.text import Text as RichText
from textual.app import App, ComposeResult
from textual.await_complete import AwaitComplete
from textual.binding import Binding, BindingType
from textual.containers import HorizontalGroup, VerticalGroup
from textual.content import Content
from textual.geometry import Offset, Size
from textual.layout import ArrangeResult, Layout, WidgetPlacement
from textual.layouts.horizontal import HorizontalLayout
from textual.message import Message
from textual.validation import Function
from textual.widget import Widget
from textual.widgets import (
    Button,
    Input,
    Label,
    Markdown,
    OptionList,
    Rule,
    Select,
    Static,
    TextArea,
)
from textual.widgets._markdown import MarkdownFence, MarkdownTable
from textual.widgets.button import ButtonVariant
from textual.widgets.markdown import MarkdownBlock

from ag_ui_kit import models
from ag_ui_kit.client.labels import Labels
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

    def __init__(self, select: models.Select, labels: Labels) -> None:
        """
        Draw a list.

        Args:
            select (models.Select): The select of the card.
            labels (Labels): The texts of the interface.
        """
        chosen = select.value if isinstance(select.value, str) else None
        super().__init__(
            [(content(option.label), option.value) for option in select.options],
            prompt=plain(labels.choose),
            value=Select.NULL if chosen is None else chosen,
            name=select.id,
            classes="card-field",
            compact=True,
        )
        self.sent = chosen


class CardBoxes(OptionList):
    """The check boxes of a card. `sent` is the choice that the agent or the card knows."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("space", "select", show=False)]

    class Changed(Message):
        """The user ticked a box, or took the tick away."""

        def __init__(self, boxes: "CardBoxes") -> None:
            """
            Hold the boxes.

            Args:
                boxes (CardBoxes): The boxes.
            """
            super().__init__()
            self.boxes = boxes

    def __init__(self, select: models.Select) -> None:
        """
        Draw a box for each option.

        Args:
            select (models.Select): The select of the card, with `multiple`.
        """
        self._options_of_card = select.options
        self.sent = list(select.value or [])
        self._chosen = set(self.sent)
        super().__init__(
            *self._prompts(),
            name=select.id,
            classes="card-field",
            markup=False,
            compact=True,
        )

    @property
    def chosen(self) -> list[str]:
        """The values of the ticked boxes, in the order of the options."""
        values = [option.value for option in self._options_of_card]
        return [value for value in values if value in self._chosen]

    def choose(self, values: list[str]) -> None:
        """
        Tick these boxes and no others, without a message.

        Args:
            values (list[str]): The values of the options.
        """
        self._chosen = set(values)
        for number, line in enumerate(self._prompts()):
            self.replace_option_prompt_at_index(number, line)

    def _prompts(self) -> list[Content]:
        # A letter and not only a colour, which some terminals and users do not have
        return [
            Content(f"[{'x' if option.value in self._chosen else ' '}] ")
            + content(" ".join(option.label.split()))
            for option in self._options_of_card
        ]

    def on_focus(self) -> None:
        """Start at the first box."""
        if self.highlighted is None:
            self.highlighted = 0

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        """
        Turn the box that the user pressed.

        Args:
            event (OptionList.OptionSelected): The key or the click.
        """
        event.stop()
        value = self._options_of_card[event.option_index].value
        self.choose(list(self._chosen ^ {value}))
        self.post_message(self.Changed(self))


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


class CodeBlock(MarkdownFence, can_focus=True):
    """Code in an answer, with a key that copies it."""

    def __init__(self, markdown: Markdown, token: Token, code: str) -> None:
        """
        Draw the code in the colours of its language.

        Args:
            markdown (Markdown): The text that holds the code.
            token (Token): What the Markdown parser found.
            code (str): The code.
        """
        super().__init__(markdown, token, code)
        labels = markdown.labels if isinstance(markdown, SafeMarkdown) else Labels()
        self._copied = labels.copied
        self._bindings.bind("c", "copy_code", labels.copy_code)

    def action_copy_code(self) -> None:
        """Copy the code."""
        copy_text(self.app, self.code, self._copied)


def copy_text(app: App[Any], text: str, done: str) -> None:
    """
    Put a text on the clipboard of the user, and say so.

    Args:
        app (App[Any]): The app, whose terminal gets the text.
        text (str): The text.
        done (str): What to say.
    """
    # A control character in a pasted text could start a command in a shell
    text = plain(text)
    app.copy_to_clipboard(text)
    # The Terminal of macOS does not take a text from a program, but the system does
    program = shutil.which("pbcopy")
    if program and "SSH_CONNECTION" not in os.environ and not app.is_headless:
        # Without it, a shell that sets no language would damage other letters than a to z
        language = {**os.environ, "LC_ALL": "en_US.UTF-8"}
        # The chat stands still during the call
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            subprocess.run(
                [program], input=text.encode(), check=False, env=language, timeout=2
            )
    app.notify(plain(done), timeout=2, markup=False)


class SafeMarkdown(Markdown):
    """Markdown that opens web and mail addresses only, and no other link."""

    DEFAULT_CSS = """
    SafeMarkdown {
        padding: 0;
        & > MarkdownBlock.-last { margin-bottom: 0; }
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
        MarkdownFence:ansi { margin: 1 0; }
        MarkdownFence:ansi > Label { padding: 0 1; }
        CodeBlock:focus > Label { border-left: heavy $border; padding: 0 1 0 0; }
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

    def __init__(self, text: str = "", labels: Labels | None = None) -> None:
        """
        Draw a text.

        Args:
            text (str): The Markdown source.
            labels (Labels | None): The texts of the interface.
        """
        super().__init__(plain(text), open_links=False)
        self.labels = labels or Labels()
        self._last: Widget | None = None

    def update(self, markdown: str) -> AwaitComplete:
        """
        Show another text.

        Args:
            markdown (str): The Markdown source.

        Returns:
            AwaitComplete: Ends when the text is on the screen.
        """
        return AwaitComplete(self._mark_last(super().update(plain(markdown))))

    def append(self, markdown: str) -> AwaitComplete:
        """
        Add to the text.

        Args:
            markdown (str): The next part of the Markdown source.

        Returns:
            AwaitComplete: Ends when the text is on the screen.
        """
        return AwaitComplete(self._mark_last(super().append(plain(markdown))))

    async def _mark_last(self, change: AwaitComplete) -> None:
        """Give the last part a class. With `:last-child`, each new part styles all again."""
        await change
        last = self.children[-1] if self.children else None
        if last is not self._last:
            if self._last is not None:
                self._last.remove_class("-last")
            if last is not None:
                last.add_class("-last")
            self._last = last

    def get_block_class(self, block_name: str) -> type[MarkdownBlock]:
        """
        Draw a table as in a card, let code be copied, and draw the rest as Textual does.

        Args:
            block_name (str): The kind of the part, as the Markdown parser names it.

        Returns:
            type[MarkdownBlock]: The widget for the part.
        """
        if block_name == "table_open":
            return _MarkdownRows
        if block_name in ("fence", "code_block"):
            return CodeBlock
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


class CardControl(VerticalGroup):
    """A list or a box of a card with its label above, which knows its answer."""

    def __init__(
        self, box: models.Box, control: Widget, read: Callable[[], Any]
    ) -> None:
        """
        Put the label above the control. A single check box has its text beside it.

        Args:
            box (models.Box): The widget of the card.
            control (Widget): What the user picks or types in.
            read (Callable[[], Any]): Returns what the control holds.
        """
        lines = [Label(content(box.label))] if box.label.strip() else []
        super().__init__(*lines, control, classes="card-control")
        self.box = box
        self._read = read

    def answer(self) -> JsonValue:
        """
        Read what the user gave.

        Returns:
            JsonValue: The answer, as a button sends it.
        """
        return self.box.answer(self._read())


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
        CardButton.-error { color: $text-error; }
        CardButton:hover { background: $primary 40%; }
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
        Label { color: $text-muted; }
        .card-control { width: 1fr; min-width: 20; max-width: 60; }
        .card-actions .card-control { margin: 0 2 0 0; }
        TextArea { height: 5; background: transparent; border: round $border-blurred; }
        TextArea:focus { border: round $border; }
    }
    """


class _LinesLayout(HorizontalLayout):
    """From left to right, and on a next line what has no room."""

    def arrange(
        self, parent: Widget, children: list[Widget], size: Size, greedy: bool = True
    ) -> ArrangeResult:
        """Fill one line after the other, with an empty line between them."""
        lines: list[list[Widget]] = [[]]
        left = size.width
        for child in children:
            needed = self._needed(parent, child, size)
            if needed > left and lines[-1]:
                lines.append([])
                left = size.width
            lines[-1].append(child)
            left -= needed + child.styles.margin.right
        placed: ArrangeResult = []
        top = 0
        for line in lines:
            row = super().arrange(parent, line, size, greedy)
            placed += WidgetPlacement.translate(row, Offset(0, top))
            top += max((p.region.bottom for p in row), default=0) + 1
        return placed

    def _needed(self, parent: Widget, child: Widget, size: Size) -> int:
        """Return the least width that a button or a field takes."""
        width, least = child.styles.width, child.styles.min_width
        if width is not None and width.is_fraction:
            return int(least.value) if least is not None else 1
        (alone,) = super().arrange(parent, [child], size)
        return alone.region.width


class _Lines(HorizontalGroup):
    """The buttons and fields of a row."""

    _in_lines = _LinesLayout()

    @property
    def layout(self) -> Layout:
        """Take a next line where one is too short. CSS knows only the layouts of Textual."""
        return self._in_lines


def draw_card(card: models.Card, labels: Labels | None = None) -> Widget:
    """
    Draw a card.

    Args:
        card (models.Card): The card.
        labels (Labels | None): The texts of the interface, for another language.

    Returns:
        Widget: One widget that holds the drawn card.
    """
    labels = labels or Labels()
    drawn = [_DRAW[type(widget)](widget, labels) for widget in card.widgets]
    return CardGroup(*drawn, classes="card")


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


def forget_passwords(card: Widget) -> None:
    """
    Empty the boxes for a password in a drawn card.

    Args:
        card (Widget): The widget that holds the drawn card.
    """
    for typed in card.query(".card-field"):
        if isinstance(typed, Input) and typed.password:
            typed.clear()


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


def _text(widget: models.Text, labels: Labels) -> Widget:
    return Static(content(widget.text), classes=f"card-text -{widget.style}")


def _markdown(widget: models.Markdown, labels: Labels) -> Widget:
    return SafeMarkdown(widget.text, labels)


def _header(widget: models.Header, labels: Labels) -> Widget:
    lines: list[Widget] = [Static(content(widget.text), classes="card-title")]
    if widget.subtitle:
        lines.append(Static(content(widget.subtitle), classes="card-text -muted"))
    return VerticalGroup(*lines)


def _section(widget: models.Section, labels: Labels) -> Widget:
    lines: list[Widget] = [Static(content(widget.title), classes="card-section")]
    if widget.text:
        lines.append(Static(content(widget.text)))
    return VerticalGroup(*lines)


def _fields(widget: models.Fields, labels: Labels) -> Widget:
    return CardTable(widget)


def _image(widget: models.Image, labels: Labels) -> Widget:
    # A terminal cannot be relied on to draw a picture, so it says what the picture shows
    lines = [f"[{labels.image}] {widget.alt}"]
    if widget.caption:
        lines.append(widget.caption)
    if not widget.url.lower().startswith("data:"):
        lines.append(widget.url)
    return Static(content("\n".join(lines)), classes="card-text -muted")


def _divider(widget: models.Divider, labels: Labels) -> Widget:
    return Rule()


def _table(widget: models.Table, labels: Labels) -> Widget:
    return VerticalGroup(*_rows(widget, labels, widget.caption))


def _rows(table: models.Table, labels: Labels, below: str | None) -> list[Widget]:
    """The rows of a table, and the line below them."""
    lines: list[Widget] = [CardTable(table)]
    if not table.rows:
        lines.append(Static(content(labels.no_rows), classes="card-text -muted"))
    if below:
        lines.append(Static(content(below), classes="card-text -muted"))
    return lines


def _series(widget: models.SeriesChart, labels: Labels) -> Widget:
    unit = f" ({widget.unit})" if widget.unit else ""
    names = [f"{one.name}{unit}" for one in widget.series]
    return _chart(widget, names, [one.values for one in widget.series], labels)


def _pie(widget: models.PieChart, labels: Labels) -> Widget:
    return _chart(widget, [widget.unit or ""], [widget.values], labels)


def _chart(
    widget: models.SeriesChart | models.PieChart,
    names: list[str],
    columns: Sequence[Sequence[models.Cell]],
    labels: Labels,
) -> Widget:
    """The numbers of a chart as a table, with one column for each series."""
    rows = [list(row) for row in zip(widget.labels, *columns, strict=True)]
    table = models.Table(columns=["", *names], rows=rows)
    lines: list[Widget] = []
    if widget.title:
        lines.append(Static(content(widget.title), classes="card-section"))
    return VerticalGroup(*lines, *_rows(table, labels, widget.text))


def _button(widget: models.Button, labels: Labels) -> Widget:
    return CardButton(widget)


def _select(widget: models.Select, labels: Labels) -> Widget:
    if widget.multiple:
        boxes = CardBoxes(widget)
        return CardControl(widget, boxes, lambda: boxes.chosen)
    menu = CardSelect(widget, labels)
    return CardControl(
        widget, menu, lambda: None if menu.is_blank() else str(menu.value)
    )


def _input(widget: models.Input, labels: Labels) -> Widget:
    if not widget.multiline:
        return _line(widget, widget.value, widget.placeholder)
    box = TextArea(
        plain(widget.value),
        placeholder=content(widget.placeholder),
        name=widget.id,
        classes="card-field",
    )
    return CardControl(widget, box, lambda: box.text)


def _number_box(widget: models.NumberInput, labels: Labels) -> Widget:
    value = "" if widget.value is None else str(widget.value)
    return _line(widget, value, is_number=True)


def _date(widget: models.DateInput, labels: Labels) -> Widget:
    form = "YYYY-MM-DDTHH:MM" if widget.time else "YYYY-MM-DD"
    return _line(widget, widget.value or "", form)


def _time(widget: models.TimeInput, labels: Labels) -> Widget:
    return _line(widget, widget.value or "", "HH:MM")


def _password(widget: models.PasswordInput, labels: Labels) -> Widget:
    return _line(widget, "", widget.placeholder, is_hidden=True)


def _line(
    widget: models.Box,
    value: str,
    placeholder: str = "",
    *,
    is_number: bool = False,
    is_hidden: bool = False,
) -> Widget:
    """A box with one line, which is red while it holds no answer of the right type."""

    def is_readable(text: str) -> bool:
        return not text.strip() or widget.answer(text) is not None

    box = Input(
        plain(value),
        placeholder=plain(placeholder),
        type="number" if is_number else "text",
        password=is_hidden,
        validators=[Function(is_readable)],
        valid_empty=True,
        name=widget.id,
        classes="card-field",
        compact=True,
    )
    return CardControl(widget, box, lambda: box.value)


def _actions(widget: models.Actions, labels: Labels) -> Widget:
    drawn = [_DRAW[type(item)](item, labels) for item in widget.items]
    return _Lines(*drawn, classes="card-actions")


_DRAW: dict[type[Any], Callable[[Any, Labels], Widget]] = {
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
    models.NumberInput: _number_box,
    models.DateInput: _date,
    models.TimeInput: _time,
    models.PasswordInput: _password,
    models.Table: _table,
    models.BarChart: _series,
    models.LineChart: _series,
    models.PieChart: _pie,
}
