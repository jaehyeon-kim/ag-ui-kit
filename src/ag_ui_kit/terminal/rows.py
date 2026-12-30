"""Draws rows of data in the colours of the theme, in the width that there is."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import ClassVar

from rich import box
from rich.cells import cell_len
from rich.color import Color as RichColor
from rich.console import Console, ConsoleOptions, RenderableType, RenderResult
from rich.style import Style
from rich.table import Table as RichTable
from rich.text import Text as RichText
from textual.color import Color
from textual.widget import Widget
from textual.widgets import Static

from ag_ui_kit import models
from ag_ui_kit.terminal.text import plain

Shades = Mapping[tuple[int, int], float]
"""How strong the ground of a cell is, from 0 to 1, by row and column."""


def colors(widget: Widget, prefix: str) -> dict[str, Style]:
    """
    Read the colours of the parts of a widget.

    Args:
        widget (Widget): The widget.
        prefix (str): What its component classes start with, before the two dashes.

    Returns:
        dict[str, Style]: The colour of each part by the last part of its name.
    """
    # Only the full style knows a quiet colour, which Textual mixes with the ground
    return {
        name.removeprefix(f"{prefix}--"): Style(
            color=widget.get_component_rich_style(name).color
        )
        for name in widget.COMPONENT_CLASSES
        if name.startswith(f"{prefix}--")
    }


class CardTable(Static):
    """The rows of a table or of fields, in the colours of the theme."""

    COMPONENT_CLASSES: ClassVar[set[str]] = {
        "card-table--label",
        "card-table--line",
        "card-table--muted",
        "card-table--success",
        "card-table--warning",
        "card-table--danger",
        "card-table--info",
        "card-table--shade",
    }
    DEFAULT_CSS = """
    CardTable {
        height: auto;
        & > .card-table--label { color: $text-muted; }
        & > .card-table--line { color: $foreground 30%; }
        & > .card-table--muted { color: $text-muted; }
        & > .card-table--success { color: $text-success; }
        & > .card-table--warning { color: $text-warning; }
        & > .card-table--danger { color: $text-error; }
        & > .card-table--info { color: $text-primary; }
        & > .card-table--shade { color: $primary; }
    }
    """

    def __init__(
        self, rows: models.Table | models.Fields, shades: Shades | None = None
    ) -> None:
        """
        Draw a table, or fields with their labels.

        Args:
            rows (models.Table | models.Fields): The widget of the card.
            shades (Shades | None): How strong the ground of each cell is.
        """
        super().__init__()
        self._rows = rows
        self._shades = shades or {}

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
        styles = colors(self, "card-table")
        if isinstance(self._rows, models.Fields):
            pairs = [
                (field.label, rich_text(field.value)) for field in self._rows.fields
            ]
            return _pairs(pairs, styles["label"])
        grounds = {cell: self._ground(shade) for cell, shade in self._shades.items()}
        return _Rows(self._rows, styles, grounds)

    def _ground(self, shade: float) -> Style:
        """Mix the ground of the card with the first colour of the theme."""
        ground, _ = self.background_colors
        strong = self.get_component_styles("card-table--shade").color
        mixed: Color = ground.blend(strong, shade, 1)
        return Style(bgcolor=RichColor.from_rgb(*mixed.rgb))


@dataclass
class _Rows:
    """A table, or a block of labels and values for each row where a table has no room."""

    table: models.Table
    styles: dict[str, Style]
    grounds: Mapping[tuple[int, int], Style] = field(default_factory=dict)

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> RenderResult:
        """Choose the form that fits, and draw it."""
        cells = [
            [self._cell(cell, self.grounds.get((r, c))) for c, cell in enumerate(row)]
            for r, row in enumerate(self.table.rows)
        ]
        heads = [rich_text(name) for name in self.table.columns]
        gap = 1 if self.grounds else 3
        shaded = {column for _, column in self.grounds}
        # The ground stands one space out at both sides of the number
        least = dict.fromkeys(shaded, self._widest + 2) if shaded else {}
        if widths := _widths([heads, *cells], options.max_width, gap, least):
            yield self._as_table(heads, cells, widths)
            return
        for number, row in enumerate(cells):
            if number:
                yield RichText("─" * options.max_width, style=self.styles["line"])
            pairs = list(zip(self.table.columns, row, strict=True))
            yield _pairs(pairs, self.styles["label"])

    @property
    def _widest(self) -> int:
        """The width of the longest shaded cell, so that the grounds make a grid."""
        rows = self.table.rows
        return max(cell_len(str(rows[row][column])) for row, column in self.grounds)

    def _as_table(
        self, heads: list[RichText], cells: list[list[RichText]], widths: list[int]
    ) -> RichTable:
        table = RichTable(
            box=box.SIMPLE_HEAD,
            show_edge=False,
            pad_edge=False,
            # Shaded cells touch each other nearly, and more columns fit
            padding=0 if self.grounds else (0, 1),
            header_style=self.styles["label"],
            border_style=self.styles["line"],
        )
        for column, (head, width) in enumerate(zip(heads, widths, strict=True)):
            right = self.table.is_numeric(column)
            table.add_column(head, width=width, justify="right" if right else "left")
        for row in cells:
            table.add_row(*row)
        return table

    def _cell(self, cell: models.Cell, ground: Style | None) -> RichText:
        text = rich_text("" if cell is None else str(cell))
        if ground is not None:
            text = RichText(f" {text.plain.rjust(self._widest)} ")
            text.stylize(ground)
        if meaning := self.table.badges.get(str(cell)):
            text.stylize(self.styles[meaning])
        return text


def _widths(
    rows: list[list[RichText]], room: int, gap: int, least: Mapping[int, int]
) -> list[int]:
    """
    Divide the room between the columns, so that text wraps and no word is cut.

    Args:
        rows (list[list[RichText]]): The cells, with the heads first.
        room (int): The width for the whole table.
        gap (int): The spaces between two columns.
        least (Mapping[int, int]): The width that a column needs at least, by its number.

    Returns:
        list[int]: The width of each column, or nothing when the longest words need more.
    """
    columns = list(zip(*rows, strict=True))
    widths = [
        max(
            [
                least.get(number, 1),
                *(cell_len(w) for cell in column for w in cell.plain.split()),
            ]
        )
        for number, column in enumerate(columns)
    ]
    wanted = [max([1, *(cell.cell_len for cell in column)]) for column in columns]
    left = room - sum(widths) - gap * (len(columns) - 1)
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
        grid.add_row(rich_text(name), value)
    return grid


def rich_text(text: str) -> RichText:
    """A text for a table, which Rich draws.

    Args:
        text: The text, which may hold markup or codes for a terminal.

    Returns:
        The text without its codes, and with its markup as letters.
    """
    return RichText(plain(text))
