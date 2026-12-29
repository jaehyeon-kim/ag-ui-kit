"""Draws the charts with blocks and dots of the font, in the width that there is.

Each chart shows its numbers or its axes, and tells its series apart by a sign as well as by
a colour.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from itertools import pairwise
from typing import Any, ClassVar

from rich.cells import cell_len, set_cell_size
from rich.console import Console, ConsoleOptions, RenderableType, RenderResult
from rich.style import Style
from rich.text import Text as RichText
from textual.containers import VerticalGroup
from textual.widget import Widget
from textual.widgets import Static

from ag_ui_kit import models
from ag_ui_kit.terminal.cards.base import (
    SIGNS,
    Draw,
    Drawing,
    as_shown,
    muted,
    title,
)
from ag_ui_kit.terminal.rows import CardTable, colors, rich_text

_MARKS = "●■▲◆○□△◇"
"""The sign of each series, because a colour alone does not reach everybody."""
_BLOCKS = "█▓▒░"
"""The same for the parts of a stacked bar."""
_COLORS = 5
_ROWS = 10
"""The height of a chart with axes, in lines of text."""

_DOTS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))
"""The bit of each dot of a Braille sign, by row and column."""

Line = tuple[str, Sequence[tuple[float, float] | None]]
"""The name of a series and its points. None is a gap."""


class _Plot(Static):
    """Text that is made for the width that there is."""

    COMPONENT_CLASSES: ClassVar[set[str]] = {
        *(f"plot--{number}" for number in range(_COLORS)),
        "plot--muted",
        "plot--info",
        "plot--success",
        "plot--warning",
        "plot--danger",
    }
    DEFAULT_CSS = """
    _Plot {
        height: auto;
        & > .plot--0 { color: $text-primary; }
        & > .plot--1 { color: $text-success; }
        & > .plot--2 { color: $text-warning; }
        & > .plot--3 { color: $text-accent; }
        & > .plot--4 { color: $text-error; }
        & > .plot--muted { color: $text-muted; }
        & > .plot--info { color: $text-primary; }
        & > .plot--success { color: $text-success; }
        & > .plot--warning { color: $text-warning; }
        & > .plot--danger { color: $text-error; }
    }
    """

    def __init__(self, draw: Callable[[int, dict[str, Style]], list[RichText]]) -> None:
        """
        Prepare a chart.

        Args:
            draw (Callable[[int, dict[str, Style]], list[RichText]]): Returns the lines for
                a width, with the styles by the last part of their names.
        """
        super().__init__()
        self._draw = draw

    def render(self) -> RenderableType:
        """
        Draw the chart.

        Returns:
            RenderableType: What Rich draws in the width that the card has.
        """
        styles = colors(self, "plot")
        return _InWidth(self._draw, styles)


class _InWidth:
    """Lines that are made once the width is known."""

    def __init__(
        self,
        draw: Callable[[int, dict[str, Style]], list[RichText]],
        styles: dict[str, Style],
    ) -> None:
        self._draw, self._styles = draw, styles

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> RenderResult:
        yield RichText("\n").join(self._draw(max(options.max_width, 10), self._styles))


def _chart(widget: models.Chart, *parts: Widget, drawing: Drawing) -> Widget:
    """Put the title above a chart, and its text below."""
    lines: list[Widget] = [title(widget.title)] if widget.title else []
    lines += parts
    if widget.text:
        lines.append(muted(widget.text))
    return VerticalGroup(*lines)


def _no_rows(drawing: Drawing) -> Widget:
    return muted(drawing.labels.no_rows)


# Bars


def _bars(widget: models.BarChart, drawing: Drawing) -> Widget:
    """A bar with its number for each value, or one bar for each label with `stacked`."""
    if not widget.labels:
        return _chart(widget, _no_rows(drawing), drawing=drawing)
    many = len(widget.series) > 1
    names = [one.name for one in widget.series]

    if widget.stacked and many:

        def stacked(width: int, styles: dict[str, Style]) -> list[RichText]:
            signs = [_BLOCKS[n % len(_BLOCKS)] for n in range(len(names))]
            rows = [
                (label, [one.values[n] for one in widget.series])
                for n, label in enumerate(widget.labels)
            ]
            return [
                *_legend(names, signs, width, styles),
                *_stacked_lines(rows, signs, widget.unit, width, styles),
            ]

        return _chart(widget, _Plot(stacked), drawing=drawing)

    def beside(width: int, styles: dict[str, Style]) -> list[RichText]:
        rows = [
            (label if not n else "", one.name if many else "", one.values[number], n)
            for number, label in enumerate(widget.labels)
            for n, one in enumerate(widget.series)
        ]
        return _bar_lines(rows, widget.unit, width, styles)

    return _chart(widget, _Plot(beside), drawing=drawing)


def _bar_lines(
    rows: Sequence[tuple[str, str, float | None, int]],
    unit: str | None,
    width: int,
    styles: dict[str, Style],
    texts: Sequence[str] | None = None,
) -> list[RichText]:
    """Write one bar for each row of a label, the name of a series, a value and a colour."""
    texts = texts or [_with_unit(as_shown(value), unit) for _, _, value, _ in rows]
    label_room = _room([row[0] for row in rows], width // 4)
    name_room = _room([row[1] for row in rows], width // 4)
    text_room = _room(texts, max(width // 3, min(20, width // 2)))
    known = [value for _, _, value, _ in rows if value is not None]
    low, high = min(0, *known) if known else 0, max(0, *known) if known else 0
    gaps = 2 + (1 if name_room else 0)
    room = max(4, width - label_room - name_room - text_room - gaps)
    lines = []
    for (label, name, value, color), text in zip(rows, texts, strict=True):
        line = RichText(_fit(label, label_room) + " ")
        if name_room:
            line.append(_fit(name, name_room) + " ", styles["muted"])
        parts = [] if value is None else [(value, "█")]
        style = styles[str(color % _COLORS)]
        line.append(_bar(parts, low, high, room), style)
        line.append(f" {_fit(text, text_room).rstrip()}")
        lines.append(line)
    return lines


def _stacked_lines(
    rows: Sequence[tuple[str, Sequence[float | None]]],
    signs: Sequence[str],
    unit: str | None,
    width: int,
    styles: dict[str, Style],
) -> list[RichText]:
    """Write one bar for each label, whose parts follow each other, and their sum."""
    sums = [
        (
            sum(v for v in values if v is not None and v < 0),
            sum(v for v in values if v is not None and v > 0),
        )
        for _, values in rows
    ]
    low, high = min(one[0] for one in sums), max(one[1] for one in sums)
    texts = [_with_unit(as_shown(below + above), unit) for below, above in sums]
    label_room = _room([label for label, _ in rows], width // 3)
    text_room = _room(texts, max(width // 3, min(20, width // 2)))
    room = max(4, width - label_room - text_room - 2)
    colors = {sign: styles[str(n % _COLORS)] for n, sign in enumerate(signs)}
    lines = []
    for (label, values), text in zip(rows, texts, strict=True):
        parts = [
            (value, sign)
            for value, sign in zip(values, signs, strict=True)
            if value is not None
        ]
        line = RichText(_fit(label, label_room) + " ")
        for sign in _bar(parts, low, high, room):
            line.append(sign, colors.get(sign))
        line.append(f" {_fit(text, text_room).rstrip()}")
        lines.append(line)
        # The numbers of the parts, which a bar alone does not tell
        if len(parts) > 1:
            numbers = " + ".join(f"{sign} {as_shown(value)}" for value, sign in parts)
            below = RichText(f"{' ' * label_room} {numbers}", styles["muted"])
            below.truncate(width, overflow="ellipsis")
            lines.append(below)
    return lines


def _bar(parts: Sequence[tuple[float, str]], low: float, high: float, room: int) -> str:
    """Write a bar whose parts start at zero, the ones below zero to the left."""
    span = (high - low) or 1
    zero = round(-low / span * room)
    cells = [" "] * room
    above = below = 0.0
    for value, sign in parts:
        start = above if value >= 0 else below + value
        end = start + abs(value)
        if value >= 0:
            above = end
        else:
            below = start
        first, last = (round((edge - low) / span * room) for edge in (start, end))
        if first == last and value:
            # A small value is still to be seen
            place = min(first, room - 1) if value > 0 else max(first - 1, 0)
            if cells[place] == " ":
                cells[place] = "▏" if len(parts) == 1 else sign
            continue
        cells[first:last] = sign * (last - first)
    if low < 0 and zero < room and cells[zero] == " ":
        cells[zero] = "│"
    return "".join(cells[:room])


def _pie(widget: models.PieChart, drawing: Drawing) -> Widget:
    """A bar for each part, with its share of the whole."""
    if not widget.labels:
        return _chart(widget, _no_rows(drawing), drawing=drawing)
    whole = sum(value for value in widget.values if value is not None and value > 0)

    def draw(width: int, styles: dict[str, Style]) -> list[RichText]:
        texts = []
        for value in widget.values:
            text = _with_unit(as_shown(value), widget.unit)
            if value is not None and value >= 0 and whole:
                text = f"{value / whole:.0%} ({text})"
            texts.append(text)
        rows = [
            (label, "", value, n)
            for n, (label, value) in enumerate(
                zip(widget.labels, widget.values, strict=True)
            )
        ]
        return _bar_lines(rows, None, width, styles, texts)

    return _chart(widget, _Plot(draw), drawing=drawing)


# Charts with two axes


def _lines(widget: models.LineChart, drawing: Drawing) -> Widget:
    """Lines of dots over the labels, which stop at a gap."""
    if not widget.labels or not widget.series:
        return _chart(widget, _no_rows(drawing), drawing=drawing)
    below = [0.0] * len(widget.labels)
    lines: list[Line] = []
    for one in widget.series:
        points: list[tuple[float, float] | None] = []
        for number, value in enumerate(one.values):
            if value is None:
                points.append(None)
                continue
            if widget.stacked:
                below[number] += value
                value = below[number]
            points.append((number, value))
        lines.append((one.name, points))

    def draw(width: int, styles: dict[str, Style]) -> list[RichText]:
        plot = _Axes(lines, width, from_zero=True, last=len(widget.labels) - 1)
        plot.draw_lines(fills=widget.area)
        return [
            *plot.legend(styles),
            *plot.lines(styles, widget.unit or ""),
            plot.names(widget.labels, styles),
        ]

    return _chart(widget, _Plot(draw), drawing=drawing)


def _points(widget: models.ScatterChart, drawing: Drawing) -> Widget:
    """Dots between two axes with numbers."""
    lines: list[Line] = [
        (one.name, [(point.x, point.y) for point in one.points])
        for one in widget.series
    ]
    if not any(points for _, points in lines):
        return _chart(widget, _no_rows(drawing), drawing=drawing)

    def draw(width: int, styles: dict[str, Style]) -> list[RichText]:
        plot = _Axes(lines, width, from_zero=False)
        plot.draw_points()
        upwards = _with_brackets(widget.y_label or "", widget.unit)
        found = [
            *plot.legend(styles),
            *plot.lines(styles, upwards),
            plot.numbers(styles),
        ]
        if widget.x_label:
            name = _fit(widget.x_label, min(plot.width, cell_len(widget.x_label)))
            found.append(RichText(name.strip().rjust(width), styles["muted"]))
        return found

    return _chart(widget, _Plot(draw), drawing=drawing)


class _Axes:
    """A plane of Braille dots, two in the width and four in the height of each sign."""

    def __init__(
        self, series: list[Line], width: int, *, from_zero: bool, last: int = 0
    ) -> None:
        self.series = series
        points = [point for _, line in series for point in line if point is not None]
        ys = [y for _, y in points] or [0.0]
        if from_zero:
            ys = [0.0, *ys]
        self.ticks = _ticks(min(ys), max(ys), 4)
        self.bottom, self.top = self.ticks[0], self.ticks[-1]
        xs = [x for x, _ in points] or [0.0]
        if from_zero:
            self.x_ticks = [0.0, float(last)]
        else:
            self.x_ticks = _ticks(min(xs), max(xs), 4)
        self.left, self.right = self.x_ticks[0], self.x_ticks[-1]
        self.margin = max(cell_len(as_shown(tick)) for tick in self.ticks)
        self.whole = width
        self.width = max(4, width - self.margin - 2)
        self._dots = [[0] * self.width for _ in range(_ROWS)]
        self._owner: dict[tuple[int, int], int] = {}
        self._marks: dict[tuple[int, int], tuple[str, int]] = {}

    def _place(self, point: tuple[float, float]) -> tuple[int, int]:
        """Return the dot of a point, counted from the left and from the top."""
        x, y = point
        wide, high = self.width * 2 - 1, _ROWS * 4 - 1
        across = (x - self.left) / ((self.right - self.left) or 1)
        if self.right == self.left:
            across = 0.5
        upwards = (y - self.bottom) / ((self.top - self.bottom) or 1)
        return round(across * wide), round((1 - upwards) * high)

    def _dot(self, x: int, y: int, owner: int) -> None:
        row, column = y // 4, x // 2
        if 0 <= row < _ROWS and 0 <= column < self.width:
            self._dots[row][column] |= _DOTS[y % 4][x % 2]
            self._owner.setdefault((row, column), owner)

    def draw_points(self) -> None:
        """Draw each point, with the sign of its series when there are several."""
        for owner, (_, line) in enumerate(self.series):
            for point in line:
                if point is None:
                    continue
                x, y = self._place(point)
                if len(self.series) > 1:
                    mark = _MARKS[owner % len(_MARKS)]
                    self._marks.setdefault((y // 4, x // 2), (mark, owner))
                else:
                    # A single dot is hard to see
                    for across, down in ((0, 0), (1, 0), (0, 1), (1, 1)):
                        self._dot(x // 2 * 2 + across, y // 2 * 2 + down, owner)

    def draw_lines(self, *, fills: bool) -> None:
        """Join the points that follow each other."""
        zero = self._place((self.left, max(self.bottom, min(0.0, self.top))))[1]
        for owner, (_, line) in enumerate(self.series):
            for start, end in pairwise([None, *line, None]):
                if start is None or end is None:
                    if start is not None:
                        self._dot(*self._place(start), owner)
                    continue
                (x0, y0), (x1, y1) = self._place(start), self._place(end)
                steps = max(abs(x1 - x0), abs(y1 - y0), 1)
                for step in range(steps + 1):
                    x = round(x0 + (x1 - x0) * step / steps)
                    y = round(y0 + (y1 - y0) * step / steps)
                    self._dot(x, y, owner)
                    if fills and x % 2 == 0:
                        for down in range(
                            min(y, zero) + min(y, zero) % 2, max(y, zero) + 1, 2
                        ):
                            self._dot(x, down, owner)
            if len(self.series) > 1:
                for point in line:
                    if point is not None:
                        x, y = self._place(point)
                        mark = _MARKS[owner % len(_MARKS)]
                        self._marks.setdefault((y // 4, x // 2), (mark, owner))

    def legend(self, styles: dict[str, Style]) -> list[RichText]:
        """Name the series, when there are several."""
        if len(self.series) < 2:
            return []
        signs = [_MARKS[n % len(_MARKS)] for n in range(len(self.series))]
        return _legend([name for name, _ in self.series], signs, self.whole, styles)

    def lines(self, styles: dict[str, Style], name: str) -> list[RichText]:
        """Write the plane with the axis at its left, under the name of the axis."""
        at = {self._place((self.left, tick))[1] // 4: tick for tick in self.ticks}
        found = [RichText(_fit(name, self.whole).rstrip(), styles["muted"])]
        found = found if name else []
        for row, dots in enumerate(self._dots):
            number = as_shown(at[row]) if row in at else ""
            side = "┤" if row in at else "│"
            line = RichText(f"{number.rjust(self.margin)} {side}", styles["muted"])
            for column, bits in enumerate(dots):
                mark, owner = self._marks.get(
                    (row, column),
                    (
                        chr(0x2800 + bits) if bits else " ",
                        self._owner.get((row, column)),
                    ),
                )
                line.append(
                    mark, None if owner is None else styles[str(owner % _COLORS)]
                )
            found.append(line)
        found.append(
            RichText(f"{' ' * self.margin} └{'─' * self.width}", styles["muted"])
        )
        return found

    def names(self, labels: Sequence[str], styles: dict[str, Style]) -> RichText:
        """Write the labels below their points, as many as have room."""
        places = [(self._place((n, 0))[0] // 2, name) for n, name in enumerate(labels)]
        return self._below(places, styles)

    def numbers(self, styles: dict[str, Style]) -> RichText:
        """Write the numbers of the lower axis."""
        places = [
            (self._place((tick, self.bottom))[0] // 2, as_shown(tick))
            for tick in self.x_ticks
        ]
        return self._below(places, styles)

    def _below(
        self, places: Sequence[tuple[int, str]], styles: dict[str, Style]
    ) -> RichText:
        # Every second name, or every third, so that the ones that stay are evenly spread
        longest = max(cell_len(rich_text(name).plain) for _, name in places)
        longest = min(longest, max(4, self.width // 2))
        apart = places[1][0] - places[0][0] if len(places) > 1 else self.width
        every = max(1, math.ceil((longest + 1) / max(apart, 1)))
        text, end = "", 0
        for place, name in places[::every]:
            name = _fit(name, min(longest, cell_len(rich_text(name).plain)))
            size = cell_len(name)
            start = max(0, min(place - size // 2, self.width - size))
            if start < end:
                continue
            text += " " * (start - end) + name
            end = start + size + 1
            text += " "
        return RichText(f"{' ' * (self.margin + 2)}{text.rstrip()}", styles["muted"])


def _ticks(low: float, high: float, count: int) -> list[float]:
    """Return round numbers that start below the lowest value and end above the highest."""
    if low == high:
        low, high = (low - 1, high + 1) if low else (0.0, 1.0)
    rough = (high - low) / count
    size = 10 ** math.floor(math.log10(rough))
    step = next(size * n for n in (1, 2, 2.5, 5, 10) if size * n >= rough * 0.999)
    first, last = math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9)
    # Rounded, because 3 * 0.1 is 0.30000000000000004
    return [float(f"{n * step:.10g}") for n in range(first, last + 1)]


# Charts that are read as numbers


def _radar(widget: models.RadarChart, drawing: Drawing) -> Widget:
    """The numbers as a table, because a shape needs a finer drawing than a terminal has."""
    names = [_with_brackets(one.name, widget.unit) for one in widget.series]
    values = [one.values for one in widget.series]
    rows = [list(row) for row in zip(widget.labels, *values, strict=True)]
    parts: list[Widget] = [CardTable(models.Table(columns=["", *names], rows=rows))]
    if not rows:
        parts.append(_no_rows(drawing))
    if widget.max is not None:
        parts.append(muted(f"0 – {as_shown(widget.max)}"))
    return _chart(widget, *parts, drawing=drawing)


def _gauge(widget: models.GaugeChart, drawing: Drawing) -> Widget:
    """A bar between two ends, in the colour of the limit that the number has passed."""
    style = "normal"
    for limit in widget.limits:
        if widget.value is not None and widget.value >= limit.value:
            style = limit.style

    def draw(width: int, styles: dict[str, Style]) -> list[RichText]:
        colour = styles["0" if style == "normal" else style]
        number = _with_unit(as_shown(widget.value), widget.unit)
        head = RichText(
            SIGNS[style] + rich_text(number).plain, colour + Style(bold=True)
        )
        if widget.label:
            head.append(f"  {rich_text(widget.label).plain}", Style(bold=False))
        room = min(width, 60)
        value = widget.min if widget.value is None else widget.value
        share = (min(max(value, widget.min), widget.max) - widget.min) / (
            widget.max - widget.min
        )
        full = round(share * room)
        if share and not full:
            full = 1
        bar = RichText("█" * full, colour)
        bar.append("░" * (room - full), styles["muted"])
        start, end = as_shown(widget.min), as_shown(widget.max)
        ends = f"{start}{end.rjust(max(room - cell_len(start), len(end) + 1))}"
        lines = [head, bar, RichText(ends, styles["muted"])]
        for limit in widget.limits:
            sign = SIGNS[limit.style] or "● "
            text = f"{sign}≥ {_with_unit(as_shown(limit.value), widget.unit)}"
            name = "0" if limit.style == "normal" else limit.style
            lines.append(RichText(rich_text(text).plain, styles[name]))
        return lines

    return _chart(widget, _Plot(draw), drawing=drawing)


def _heatmap(widget: models.HeatmapChart, drawing: Drawing) -> Widget:
    """The numbers as a table, with a stronger ground the higher they are."""
    known = [value for row in widget.values for value in row if value is not None]
    if not known:
        return _chart(widget, _no_rows(drawing), drawing=drawing)
    low, span = min(known), (max(known) - min(known)) or 1
    shades = {
        # The first column has the names, and the number is to be read on each ground
        (row, column + 1): 0.05 + 0.4 * (value - low) / span
        for row, values in enumerate(widget.values)
        for column, value in enumerate(values)
        if value is not None
    }
    rows = [
        [name, *values] for name, values in zip(widget.rows, widget.values, strict=True)
    ]
    table = models.Table(columns=[widget.unit or "", *widget.columns], rows=rows)
    return _chart(widget, CardTable(table, shades), drawing=drawing)


# What they share


def _legend(
    names: Sequence[str], signs: Sequence[str], width: int, styles: dict[str, Style]
) -> list[RichText]:
    """Write each sign with its name, on as many lines as they need."""
    lines = [RichText()]
    for number, (name, sign) in enumerate(zip(names, signs, strict=True)):
        entry = RichText(f"{sign} ", styles[str(number % _COLORS)])
        entry.append(rich_text(name).plain, styles["muted"])
        entry.truncate(width, overflow="ellipsis")
        if lines[-1].cell_len and lines[-1].cell_len + 2 + entry.cell_len > width:
            lines.append(RichText())
        if lines[-1].cell_len:
            lines[-1].append("  ")
        lines[-1].append_text(entry)
    return lines


def _room(texts: Sequence[str], most: int) -> int:
    """Return the width that texts below each other need, up to a limit."""
    return min(max((cell_len(rich_text(t).plain) for t in texts), default=0), most)


def _fit(text: str, room: int) -> str:
    """Bring a text to a width, with a sign where it was cut."""
    text = " ".join(rich_text(text).plain.split())
    if cell_len(text) > room > 1:
        return set_cell_size(text, room - 1).rstrip() + "…"
    return set_cell_size(text, room)


def _with_unit(number: str, unit: str | None) -> str:
    return f"{number} {unit}" if unit and number != "–" else number


def _with_brackets(text: str, unit: str | None) -> str:
    return f"{text} ({unit})".strip() if unit else text


DRAW: dict[type[Any], Draw] = {
    models.BarChart: _bars,
    models.LineChart: _lines,
    models.PieChart: _pie,
    models.ScatterChart: _points,
    models.RadarChart: _radar,
    models.GaugeChart: _gauge,
    models.HeatmapChart: _heatmap,
}
