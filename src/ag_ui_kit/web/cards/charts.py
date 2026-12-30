"""Draws the charts with ECharts, and their numbers as a table for a screen reader."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from nicegui import ui

from ag_ui_kit import models
from ag_ui_kit.client.labels import fill
from ag_ui_kit.web.cards.base import (
    Draw,
    Drawing,
    as_shown,
    draw_hidden_table,
    draw_title,
)
from ag_ui_kit.web.theme import chart_theme

_SPOKEN = 10
"""A longer row of numbers is too much to listen to."""

_COLORS = {
    "normal": "var(--agk-accent)",
    "muted": "var(--agk-muted)",
    "info": "var(--agk-accent)",
    "success": "var(--agk-success)",
    "warning": "var(--agk-warning-area)",
    "danger": "var(--agk-danger)",
}
"""The colour of each meaning. A chart drawn as SVG follows the variables into dark mode."""

_LONG_NAME = 140
"""How many pixels a name beside a horizontal bar has before it is cut."""


def _draw_bars(widget: models.BarChart, drawing: Drawing) -> None:
    """Draw each series as bars, upwards or to the right."""
    look: dict[str, Any] = {"type": "bar", "barMaxWidth": 40}
    if widget.horizontal:
        look["itemStyle"] = {"borderRadius": [0, 4, 4, 0]}
    if widget.stacked:
        look |= {"stack": "all", "itemStyle": {"borderRadius": 0}}
    _draw_series(widget, drawing, look, horizontal=widget.horizontal)


def _draw_lines(widget: models.LineChart, drawing: Drawing) -> None:
    """Draw each series as a line, which stops at a gap."""
    look: dict[str, Any] = {"type": "line", "connectNulls": False}
    if widget.stacked:
        look["stack"] = "all"
    if widget.area:
        look["areaStyle"] = {"opacity": 0.25}
    _draw_series(widget, drawing, look)


def _draw_series(
    widget: models.SeriesChart,
    drawing: Drawing,
    look: dict[str, Any],
    *,
    horizontal: bool = False,
) -> None:
    """Draw one or more series over the same labels."""
    has_legend = len(widget.series) > 1
    names: dict[str, Any] = {
        "type": "category",
        "data": widget.labels,
        # Two names that would touch leave one out
        "axisLabel": {"hideOverlap": True},
    }
    numbers: dict[str, Any] = {"type": "value"}
    if horizontal:
        # The first label at the top, as in a table
        names["inverse"] = True
        names["axisLabel"] = {"width": _LONG_NAME, "overflow": "truncate"}
        numbers["axisLabel"] = {"hideOverlap": True}
    top = 16 + (24 if has_legend else 0) + (16 if widget.unit else 0)
    options: dict[str, Any] = {
        "tooltip": {"trigger": "axis"},
        "grid": {
            "left": 8,
            "right": 16,
            "top": top,
            "bottom": 8,
            "containLabel": True,
        },
        "xAxis": numbers if horizontal else names,
        "yAxis": names if horizontal else numbers,
        "series": [
            {**look, "name": one.name, "data": one.values} for one in widget.series
        ],
    }
    if widget.unit:
        # Above the axis and to the right, because a long one would be cut at the left
        options["yAxis"] |= {"name": widget.unit, "nameTextStyle": {"align": "left"}}
        if horizontal:
            options["yAxis"]["nameLocation"] = "start"
    if has_legend:
        options["legend"] = {"top": 0, "type": "scroll"}
    height = _row_height(widget) if horizontal else None
    _draw_chart(widget, drawing, options, *_series_table(widget), height=height)


def _row_height(widget: models.SeriesChart) -> int:
    """Return the height of a chart in which each label has a row of its own."""
    return max(240, 72 + 32 * len(widget.labels))


def _draw_pie(widget: models.PieChart, drawing: Drawing) -> None:
    """Draw the parts as a pie or a ring, without those that have no value."""
    unit = _plain(widget.unit)
    options: dict[str, Any] = {
        "tooltip": {
            "trigger": "item",
            "formatter": f"{{b}}: {{c}}{f' {unit}' if unit else ''} ({{d}}%)",
        },
        # Names beside the ring would be cut on a phone
        "legend": {"top": 0, "type": "scroll"},
        "series": [
            {
                "type": "pie",
                "radius": ["45%" if widget.ring else 0, "75%"],
                "center": ["50%", "56%"],
                "label": {"show": False},
                "itemStyle": {"borderColor": "var(--agk-surface)", "borderWidth": 2},
                "data": [
                    {"name": name, "value": value}
                    for name, value in zip(widget.labels, widget.values, strict=True)
                    if value is not None
                ],
            }
        ],
    }
    rows = [list(row) for row in zip(widget.labels, widget.values, strict=True)]
    _draw_chart(widget, drawing, options, ["", widget.unit or ""], rows)


def _draw_points(widget: models.ScatterChart, drawing: Drawing) -> None:
    """Draw each series as points between two axes."""
    has_legend = len(widget.series) > 1
    upwards = _with_unit(widget.y_label or "", widget.unit)
    axis: dict[str, Any] = {"type": "value", "scale": True}
    options: dict[str, Any] = {
        "tooltip": {"trigger": "item"},
        "grid": {
            "left": 8,
            "right": 16,
            "top": 16 + (24 if has_legend else 0) + (16 if upwards else 0),
            "bottom": 32 if widget.x_label else 8,
            "containLabel": True,
        },
        "xAxis": {
            **axis,
            "name": widget.x_label or "",
            "nameLocation": "middle",
            "nameGap": 30,
        },
        "yAxis": {**axis, "name": upwards, "nameTextStyle": {"align": "left"}},
        "series": [
            {
                "type": "scatter",
                "name": one.name,
                "symbolSize": 9,
                "itemStyle": {"opacity": 0.8},
                "data": [[point.x, point.y] for point in one.points],
            }
            for one in widget.series
        ],
    }
    if has_legend:
        options["legend"] = {"top": 0, "type": "scroll"}
    rows = [
        [one.name, point.x, point.y] for one in widget.series for point in one.points
    ]
    head = ["", widget.x_label or "x", upwards or "y"]
    _draw_chart(widget, drawing, options, head, rows)


def _draw_radar(widget: models.RadarChart, drawing: Drawing) -> None:
    """Draw each series as a shape over axes that start in the middle."""
    known = [v for one in widget.series for v in one.values if v is not None]
    end = widget.max if widget.max is not None else max(known, default=1)
    start = min(0, *known) if known else 0
    # An axis that ends where it starts would have no length
    end = end if end > start else start + 1
    has_legend = len(widget.series) > 1
    line = {"lineStyle": {"color": "var(--agk-border)"}}
    options: dict[str, Any] = {
        "tooltip": {"trigger": "item"},
        "radar": {
            "indicator": [
                {"name": name, "min": start, "max": end} for name in widget.labels
            ],
            "center": ["50%", "56%" if has_legend else "52%"],
            "radius": "66%",
            "splitArea": {"show": False},
            "splitLine": line,
            "axisLine": line,
            "axisName": {
                "color": "var(--agk-muted)",
                "width": 96,
                "overflow": "truncate",
            },
        },
        "series": [
            {
                "type": "radar",
                "symbolSize": 5,
                "areaStyle": {"opacity": 0.12},
                "emphasis": {"disabled": True},
                "data": [
                    # A gap is a point that is not there, and not one in the middle
                    {
                        "name": one.name,
                        "value": ["-" if v is None else v for v in one.values],
                    }
                    for one in widget.series
                ],
            }
        ],
    }
    if has_legend:
        options["legend"] = {"top": 0, "type": "scroll"}
    head, rows = _series_table(widget)
    note = _with_unit(f"0 – {as_shown(end)}" if start == 0 else "", widget.unit)
    _draw_chart(widget, drawing, options, head, rows, height=280, note=note)


def _draw_gauge(widget: models.GaugeChart, drawing: Drawing) -> None:
    """Draw a number on an arc, in the colour of the limit that it has passed."""
    style = "normal"
    for limit in widget.limits:
        if widget.value is not None and widget.value >= limit.value:
            style = limit.style
    color = _COLORS[style]
    arc = {"startAngle": 205, "endAngle": -25, "min": widget.min, "max": widget.max}
    shown = "–" if widget.value is None else as_shown(widget.value)
    # A value beyond an end stands at the end, and its number is right
    number = widget.min if widget.value is None else widget.value
    inside = min(max(number, widget.min), widget.max)
    text = {"color": "var(--agk-muted)", "fontSize": 12, "fontFamily": "sans-serif"}
    series: list[dict[str, Any]] = [
        {
            "type": "gauge",
            **arc,
            "center": ["50%", "62%"],
            "radius": "104%",
            "splitNumber": 1,
            "progress": {
                "show": widget.value is not None,
                "width": 16,
                "itemStyle": {"color": color},
            },
            "axisLine": {
                "lineStyle": {"width": 16, "color": [[1, "var(--agk-quiet)"]]}
            },
            "axisTick": {"show": False},
            "splitLine": {"show": False},
            # Further out where the arc of the limits stands around the other
            "axisLabel": {**text, "distance": -46 if widget.limits else -34},
            "pointer": {"show": False},
            "anchor": {"show": False},
            "title": {
                **text,
                "offsetCenter": [0, "28%"],
                "width": 160,
                "overflow": "truncate",
            },
            "detail": {
                "offsetCenter": [0, 0],
                "formatter": _plain(_with_space(shown, widget.unit)),
                "color": "var(--agk-text)",
                "fontFamily": "sans-serif",
                "fontSize": 26,
                "fontWeight": 600,
            },
            "data": [{"value": inside, "name": widget.label or ""}],
        }
    ]
    if widget.limits:
        span = widget.max - widget.min
        ends = [*[limit.value for limit in widget.limits], widget.max]
        styles = ["muted", *[limit.style for limit in widget.limits]]
        series.append(
            {
                "type": "gauge",
                **arc,
                "center": ["50%", "62%"],
                "radius": "112%",
                "splitNumber": 1,
                "axisLine": {
                    "lineStyle": {
                        "width": 4,
                        "color": [
                            [(end - widget.min) / span, _COLORS[name]]
                            for end, name in zip(ends, styles, strict=True)
                        ],
                    }
                },
                "axisTick": {"show": False},
                "splitLine": {"show": False},
                "axisLabel": {"show": False},
                "pointer": {"show": False},
                "detail": {"show": False},
                "data": [],
            }
        )
    rows: list[list[Any]] = [
        [widget.label or widget.title or "", _with_space(shown, widget.unit)]
    ]
    rows += [
        ["≥", _with_space(as_shown(one.value), widget.unit)] for one in widget.limits
    ]
    options = {"tooltip": {"show": False}, "series": series}
    _draw_chart(widget, drawing, options, ["", ""], rows, height=180)


def _draw_heatmap(widget: models.HeatmapChart, drawing: Drawing) -> None:
    """Draw a grid whose cells have more of the colour the higher their number is."""
    known = [value for row in widget.values for value in row if value is not None]
    least, most = min(known, default=0), max(known, default=1)
    axis = {
        "type": "category",
        "axisLine": {"show": False},
        "splitLine": {"show": False},
        "axisLabel": {"width": 96, "overflow": "truncate", "hideOverlap": True},
    }
    unit = _plain(widget.unit)
    options: dict[str, Any] = {
        "tooltip": {"trigger": "item"},
        "grid": {"left": 8, "right": 8, "top": 8, "bottom": 8, "containLabel": True},
        "xAxis": {**axis, "data": widget.columns},
        "yAxis": {**axis, "data": widget.rows, "inverse": True},
        "visualMap": {
            "show": False,
            "min": least,
            "max": most if most > least else least + 1,
            # The number in a cell can be read on each of these
            "inRange": {"opacity": [0.08, 0.5]},
        },
        "series": [
            {
                "type": "heatmap",
                "name": widget.title or "",
                "itemStyle": {
                    "color": "var(--agk-accent)",
                    "borderColor": "var(--agk-surface)",
                    "borderWidth": 2,
                },
                "emphasis": {"disabled": True},
                "label": {
                    "show": True,
                    "color": "var(--agk-text)",
                    "fontFamily": "sans-serif",
                    "opacity": 1,
                },
                "data": [
                    [column, row, value]
                    for row, values in enumerate(widget.values)
                    for column, value in enumerate(values)
                    if value is not None
                ],
            }
        ],
    }
    rows = [
        [name, *values] for name, values in zip(widget.rows, widget.values, strict=True)
    ]
    height = max(160, 48 + 36 * len(widget.rows))
    head = [unit, *widget.columns]
    _draw_chart(
        widget, drawing, options, head, rows, height=height, note=widget.unit or ""
    )


def _draw_chart(
    widget: models.Chart,
    drawing: Drawing,
    options: dict[str, Any],
    head: list[str],
    rows: list[list[Any]],
    *,
    height: int | None = None,
    note: str = "",
) -> None:
    """Draw a chart with its title, its name for a screen reader and its numbers."""
    with ui.column().classes("agk-chart-place"):
        if widget.title:
            draw_title(widget.title)
        if note:
            ui.label(note).classes("agk-small")
        if not rows:
            ui.label(drawing.labels.no_rows).classes("agk-small")
            return
        # As HTML, a name of the agent could change the page
        options["tooltip"] |= {"renderMode": "richText", "confine": True}
        # ECharts would put an English description in place of the name below
        options |= {"aria": {"enabled": False}, "animation": False}
        chart = ui.echart(options, theme=chart_theme(), renderer="svg")
        chart.classes("agk-chart")
        if height is not None:
            chart.style["height"] = f"{height}px"
        chart.props["role"] = "img"
        name = widget.text or _spoken(widget, head, rows, drawing)
        chart.props["aria-label"] = name
        draw_hidden_table(
            widget.title or drawing.labels.chart, head, rows, drawing.labels
        )


def _series_table(widget: models.SeriesChart) -> tuple[list[str], list[list[Any]]]:
    """Return the numbers of a chart with one column for each series."""
    columns = [one.values for one in widget.series]
    rows = [list(row) for row in zip(widget.labels, *columns, strict=True)]
    return ["", *[_with_unit(one.name, widget.unit) for one in widget.series]], rows


def _spoken(
    widget: models.Chart, head: list[str], rows: Sequence[list[Any]], drawing: Drawing
) -> str:
    """Name a chart that has no text by its title and its first numbers."""
    parts = [_with_unit(widget.title or "", widget.unit)]
    if isinstance(widget, models.SeriesChart):
        parts += [
            _row(one.name, widget.labels, one.values) for one in widget.series[:_SPOKEN]
        ]
    elif isinstance(widget, models.PieChart):
        parts.append(_row("", widget.labels, widget.values))
    elif isinstance(widget, models.GaugeChart):
        parts = [widget.title or "", " ".join(str(cell) for cell in rows[0]).strip()]
    elif isinstance(widget, models.HeatmapChart):
        parts += [
            _row(name, widget.columns, values)
            for name, values in zip(widget.rows, widget.values, strict=True)
        ][:_SPOKEN]
    else:
        points = [f"{name}: {x}, {y}" for name, x, y in rows[:_SPOKEN]]
        parts += points
        if len(rows) > _SPOKEN:
            count = str(len(rows) - _SPOKEN)
            parts.append(fill(drawing.labels.more_values, count=count))
    return ". ".join(part for part in parts if part) or drawing.labels.chart


def _row(name: str, labels: Sequence[str], values: Sequence[Any]) -> str:
    """Write the first numbers of a row, each behind its label."""
    points = [
        f"{label} {'–' if value is None else value}"
        for label, value in zip(labels, values, strict=True)
    ]
    more = ", …" if len(points) > _SPOKEN else ""
    start = f"{name}: " if name else ""
    return f"{start}{', '.join(points[:_SPOKEN])}{more}"


def _plain(text: str | None) -> str:
    """Leave out the braces, which ECharts reads as names of its own in a pattern."""
    return "".join(sign for sign in text or "" if sign not in "{}")


def _with_unit(text: str, unit: str | None) -> str:
    """Write a name with the unit of its numbers in brackets."""
    return f"{text} ({unit})".strip() if unit else text


def _with_space(number: str, unit: str | None) -> str:
    """Write a number with its unit."""
    return f"{number} {unit}" if unit else number


DRAW: dict[type[Any], Draw] = {
    models.BarChart: _draw_bars,
    models.LineChart: _draw_lines,
    models.PieChart: _draw_pie,
    models.ScatterChart: _draw_points,
    models.RadarChart: _draw_radar,
    models.GaugeChart: _draw_gauge,
    models.HeatmapChart: _draw_heatmap,
}
