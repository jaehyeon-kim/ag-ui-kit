"""Draws the widgets that show data and the state of work."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from html import escape
from typing import Any

from nicegui import ui

from ag_ui_kit import models
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.web.cards.base import SIGNS, Draw, Drawing, as_shown, draw_sign

_LONG_CELL = 32
"""A longer text in a table wraps, and a shorter one stays on its line."""

# Vue writes a value in double braces as text, so a cell cannot hold HTML
_BADGE_CELL = """
<q-td :props="props">
  <span v-if="props.row['NUMBER-badge']"
    :class="'agk-badge agk-badge-' + props.row['NUMBER-badge']">{{ props.value }}</span>
  <template v-else>{{ props.value }}</template>
</q-td>
"""

# Quasar has no names for its own buttons, and its words are English
_PAGES = """
<div class="agk-pages">
  <span class="agk-small">{{ WORDS }}</span>
  <q-btn flat dense round icon="sym_r_chevron_left" :aria-label="EARLIER" :title="EARLIER"
    class="agk-button agk-icon-button agk-button-quiet"
    :disable="props.isFirstPage" @click="props.prevPage" />
  <q-btn flat dense round icon="sym_r_chevron_right" :aria-label="LATER" :title="LATER"
    class="agk-button agk-icon-button agk-button-quiet"
    :disable="props.isLastPage" @click="props.nextPage" />
</div>
"""

_TREE_ENTRY = """
<span class="agk-tree-name">{{ props.node.label }}</span>
<span v-if="props.node.value !== undefined" class="agk-tree-value">{{ props.node.value }}</span>
"""

_TASK_SIGNS = {
    "waiting": ("sym_r_radio_button_unchecked", "muted"),
    "running": ("sym_r_progress_activity", "info"),
    "done": ("sym_r_check_circle", "success"),
    "failed": ("sym_r_error", "danger"),
    "skipped": ("sym_r_do_not_disturb_on", "muted"),
}

_NODE_SIGNS = {"info": "ⓘ ", "success": "✓ ", "warning": "⚠ ", "danger": "✕ "}
"""Stand before the text of a box, because a colour alone does not reach everybody."""

_TREND_WIDTH, _TREND_HEIGHT = 100, 28
"""The size of the drawing of a trend, which the page stretches to its width."""

_DIAGRAM_CONFIG = {
    "startOnLoad": False,
    # No link, no script and no HTML in a text
    "securityLevel": "strict",
    "theme": "base",
    "fontFamily": "inherit",
    "flowchart": {"useMaxWidth": True},
}


def _draw_table(widget: models.Table, drawing: Drawing) -> None:
    """Draw rows under their columns, which the user can sort."""
    columns = [
        {
            "name": str(n),
            "label": name,
            "field": str(n),
            "align": "right" if widget.is_numeric(n) else "left",
            "classes": _cell_class(widget, n),
            "sortable": True,
            ":format": f"(value, row) => row['{n}-text'] ?? value",
        }
        for n, name in enumerate(widget.columns)
    ]
    rows: list[dict[str, Any]] = [
        {"key": number, **{str(n): value for n, value in enumerate(row)}}
        for number, row in enumerate(widget.rows)
    ]
    with_badge = set()
    for row in rows:
        for n in range(len(columns)):
            value = row[str(n)]
            if isinstance(value, int | float):
                # A browser writes 59.0 as 59, and loses digits of a very long number
                row[f"{n}-text"] = str(value)
                if not -(2**63) <= value < 2**63:
                    # It gets no whole number of more than 64 bits
                    row[str(n)] = float(value) if abs(value) < 1e300 else str(value)
            style = widget.badges.get(str(value))
            if style is not None:
                row[f"{n}-badge"] = style
                with_badge.add(n)
    if widget.caption:
        ui.label(widget.caption).classes("agk-small")
    size = widget.page_size
    table = ui.table(columns=columns, rows=rows, row_key="key", pagination=size)
    table.classes("agk-table").props("flat dense")
    table.props["no-data-label"] = drawing.labels.no_rows
    for n in with_badge:
        table.add_slot(f"body-cell-{n}", _BADGE_CELL.replace("NUMBER", str(n)))
    if size is not None:
        table.classes("agk-table-pages")
        table.props["rows-per-page-options"] = [size]
        table.add_slot("pagination", _pages(drawing.labels, len(rows)))


def _pages(labels: Labels, count: int) -> str:
    """Write the buttons below a table, with the texts of the interface."""

    def text(value: str) -> str:
        # As JSON for Vue, inside an attribute or a pair of braces of its template
        code = json.dumps(value).replace("{", "\\u007b").replace("}", "\\u007d")
        return escape(code)

    page, size = "props.pagination.page", "props.pagination.rowsPerPage"
    words = text(labels.rows_shown)
    for name, value in (
        ("{first}", f"{count} ? ({page} - 1) * {size} + 1 : 0"),
        ("{last}", f"Math.min({page} * {size}, {count})"),
        ("{count}", str(count)),
    ):
        words += f".replace({text(name)}, {value})"
    return (
        _PAGES.replace("WORDS", words)
        .replace("EARLIER", text(labels.earlier_rows))
        .replace("LATER", text(labels.later_rows))
    )


def _cell_class(widget: models.Table, column: int) -> str:
    """Return the class of a column's cells, by what the column holds."""
    if widget.is_numeric(column):
        return "agk-cell-number"
    longest = max((len(str(row[column])) for row in widget.rows), default=0)
    return "agk-cell-long" if longest > _LONG_CELL else ""


def _draw_metrics(widget: models.Metrics, drawing: Drawing) -> None:
    """Draw each figure large, with its change and its trend below."""
    with ui.element("ul").classes("agk-metrics"):
        for item in widget.items:
            with ui.element("li").classes("agk-metric"):
                _draw_metric(item, drawing.labels)


def _draw_metric(item: models.Metric, labels: Labels) -> None:
    """Draw one figure."""
    ui.label(item.label).classes("agk-small")
    with ui.row().classes("agk-metric-line"):
        value = "–" if item.value is None else as_shown(item.value)
        ui.label(value).classes("agk-metric-value")
        if item.unit:
            ui.label(item.unit).classes("agk-small")
    look = {None: "muted", True: "success", False: "danger"}[item.is_good]
    if item.change is not None:
        way = item.way
        with ui.row().classes(f"agk-metric-change agk-text-{look}"):
            if way is not None:
                sign = ui.icon(f"sym_r_arrow_{way}ward").classes("agk-metric-sign")
                sign.props["role"] = "img"
                sign.props["aria-label"] = labels.rise if way == "up" else labels.fall
            ui.label(as_shown(item.change).lstrip("+-−"))
    if any(value is not None for value in item.trend):
        _draw_trend(item, look, labels)


def _draw_trend(item: models.Metric, look: str, labels: Labels) -> None:
    """Draw earlier numbers as a small line, which stops at a gap."""
    numbers = ", ".join("–" if v is None else as_shown(v) for v in item.trend)
    with ui.element("svg").classes(f"agk-trend agk-text-{look}") as svg:
        svg.props["viewBox"] = f"0 0 {_TREND_WIDTH} {_TREND_HEIGHT}"
        svg.props["preserveAspectRatio"] = "none"
        svg.props["role"] = "img"
        svg.props["aria-label"] = fill(labels.trend, values=numbers)
        for points in _lines_of(item.trend):
            line = ui.element("polyline")
            line.props["points"] = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)


def _lines_of(values: Sequence[float | None]) -> Iterator[list[tuple[float, float]]]:
    """Place numbers in the drawing of a trend, one line between two gaps."""
    known = [value for value in values if value is not None]
    least, span = min(known), (max(known) - min(known)) or 1
    step = _TREND_WIDTH / max(1, len(values) - 1)
    line: list[tuple[float, float]] = []
    for number, value in enumerate([*values, None]):
        if value is not None:
            height = (value - least) / span * (_TREND_HEIGHT - 4)
            line.append((number * step, _TREND_HEIGHT - 2 - height))
        elif line:
            # A single point would draw nothing
            yield line if len(line) > 1 else [line[0], (line[0][0] + 1, line[0][1])]
            line = []


def _draw_progress(widget: models.Progress, drawing: Drawing) -> None:
    """Draw a bar below its label."""
    share = min(widget.value / widget.max, 1)
    text = f"{round(share * 100)} %" if widget.text is None else widget.text
    with ui.column().classes("agk-progress"):
        with ui.row().classes("agk-progress-line"):
            draw_sign(widget.style)
            ui.label(widget.label).classes("agk-progress-name")
            if text:
                ui.label(text).classes("agk-small")
        bar = ui.linear_progress(share, show_value=False, color=None)
        bar.classes(f"agk-bar agk-bar-{widget.style}").props("rounded")
        bar.props["aria-label"] = widget.label
        if text:
            bar.props["aria-valuetext"] = text


def _draw_tasks(widget: models.Tasks, drawing: Drawing) -> None:
    """Draw the steps below each other, each with the sign of its status."""
    labels = drawing.labels
    done = sum(item.status == "done" for item in widget.items)
    with ui.column().classes("agk-tasks"):
        count = str(len(widget.items))
        words = fill(labels.tasks_done, done=str(done), count=count)
        ui.label(words).classes("agk-small")
        with ui.list().classes("agk-task-list").props("role=list"):
            for item in widget.items:
                icon, style = _TASK_SIGNS[item.status]
                look = f"agk-task agk-task-{item.status}"
                with ui.element("div").classes(look).props("role=listitem"):
                    sign = ui.icon(icon).classes(f"agk-sign agk-text-{style}")
                    sign.props["role"] = "img"
                    name = getattr(labels, f"task_{item.status}")
                    sign.props["aria-label"] = sign.props["title"] = name
                    with ui.column().classes("agk-task-words"):
                        ui.label(item.title).classes("agk-task-title")
                        if item.text:
                            ui.label(item.text).classes("agk-text agk-small")


def _draw_timeline(widget: models.Timeline, drawing: Drawing) -> None:
    """Draw the events beside a line, with the first one at the top."""
    with ui.timeline(side="right").classes("agk-timeline"):
        for event in widget.events:
            entry = ui.timeline_entry(icon=SIGNS.get(event.style))
            entry.classes(f"agk-event agk-event-{event.style}")
            # A title of the entry would be a heading, out of the order of the page
            with entry:
                if event.time:
                    ui.label(event.time).classes("agk-event-time")
                ui.label(event.title).classes("agk-event-title")
                if event.text:
                    ui.label(event.text).classes("agk-text")


def _draw_tree(widget: models.Tree, drawing: Drawing) -> None:
    """Draw entries that open to those below them."""
    is_open: list[str] = []

    def entry(node: models.TreeNode, place: str) -> dict[str, Any]:
        if node.open and node.nodes:
            is_open.append(place)
        found: dict[str, Any] = {"id": place, "label": node.label}
        if node.value is not None:
            found["value"] = as_shown(node.value)
        # Two entries may have the same label, so the place is the key
        found["children"] = [
            entry(inner, f"{place}.{n}") for n, inner in enumerate(node.nodes)
        ]
        return found

    nodes = [entry(node, str(n)) for n, node in enumerate(widget.nodes)]
    tree = ui.tree(nodes, on_expand=lambda _: None).classes("agk-tree")
    tree.props("icon=sym_r_chevron_right no-transition")
    tree.props["expanded"] = is_open
    tree.add_slot("default-header", _TREE_ENTRY)


def _draw_diagram(widget: models.Diagram, drawing: Drawing) -> None:
    """Draw boxes and arrows with Mermaid, from a source that holds no text as it came."""
    place = ui.element("div").classes("agk-diagram")
    place.props["role"] = "img"
    words = "; ".join(widget.lines())
    place.props["aria-label"] = f"{drawing.labels.diagram}: {words}"
    with place:
        ui.mermaid(_diagram_source(widget), config=_DIAGRAM_CONFIG)


def _diagram_source(widget: models.Diagram) -> str:
    """Write a diagram for Mermaid."""
    names = {node.id: f"n{number}" for number, node in enumerate(widget.nodes)}
    lines = [f"flowchart {'LR' if widget.direction == 'right' else 'TB'}"]
    for node in widget.nodes:
        label = _escaped(_NODE_SIGNS.get(node.style, "") + (node.label or node.id))
        lines.append(f'{names[node.id]}["{label}"]:::agk-node-{node.style}')
    for edge in widget.edges:
        label = f'|"{_escaped(edge.label)}"|' if edge.label else ""
        lines.append(f"{names[edge.source]} -->{label} {names[edge.target]}")
    return "\n".join(lines)


def _escaped(text: str) -> str:
    """Write a text so that Mermaid reads no sign of it as its own.

    Each sign that is no letter, digit or space becomes its number, as Mermaid's docs show it
    for special characters. An empty text would be an error.
    """
    words = " ".join(text.split())
    return (
        "".join(
            sign if sign.isalnum() or sign == " " else f"#{ord(sign)};"
            for sign in words
            if sign.isprintable()
        )
        or " "
    )


DRAW: dict[type[Any], Draw] = {
    models.Table: _draw_table,
    models.Metrics: _draw_metrics,
    models.Progress: _draw_progress,
    models.Tasks: _draw_tasks,
    models.Timeline: _draw_timeline,
    models.Tree: _draw_tree,
    models.Diagram: _draw_diagram,
}
