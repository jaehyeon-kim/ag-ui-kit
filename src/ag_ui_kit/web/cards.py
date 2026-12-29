"""Draws a card as NiceGUI elements, one function for each widget.

The text of a card can come from an agent. It is set as text, which the browser never reads
as HTML, and Markdown keeps only the HTML that Markdown itself makes.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from nicegui import ui
from nicegui.events import ValueChangeEventArguments

from ag_ui_kit import models
from ag_ui_kit.client.interrupts import in_order
from ag_ui_kit.web.elements import style_menu
from ag_ui_kit.web.markdown import draw_markdown
from ag_ui_kit.web.theme import chart_theme, load_styles

OnAction = Callable[[models.Button | models.Box, Any, dict[str, Any]], Any]
"""Runs on a click or a choice, with the widget, its value and the answers of the card. When
it returns False, the choice was refused."""

_LONG_CELL = 32
"""A longer text in a table wraps, and a shorter one stays on its line."""

_SPOKEN = 10
"""A longer row of numbers is too much to listen to."""

# Vue writes a value in double braces as text, so a cell cannot hold HTML
_BADGE_CELL = """
<q-td :props="props">
  <span v-if="props.row['NUMBER-badge']"
    :class="'agk-badge agk-badge-' + props.row['NUMBER-badge']">{{ props.value }}</span>
  <template v-else>{{ props.value }}</template>
</q-td>
"""


@dataclass
class _Drawing:
    """What the widgets of one card share while they are drawn and used."""

    on_action: OnAction | None
    has_button: bool
    """Whether a button sends the answers. Without one, a choice in a list is sent at once."""
    no_rows: str
    answers: dict[str, Callable[[], Any]] = field(default_factory=dict)
    """Reads the answer of each list and box, by id."""
    passwords: list[ui.input] = field(default_factory=list)

    def act(self, widget: models.Button | models.Box, value: Any) -> Any:
        """Tell the application of a click or a choice."""
        if self.on_action is None:
            return None
        answers = {name: read() for name, read in self.answers.items()}
        return self.on_action(widget, value, answers)


def draw_card(
    card: models.Card,
    on_action: OnAction | None = None,
    *,
    no_rows: str = "No rows",
) -> ui.card:
    """Draw a card at the current place of the page.

    Args:
        card: The card.
        on_action: Called when the user clicks a button, or picks an option in a card
            without a button.
        no_rows: What an empty table or chart says.

    Returns:
        The NiceGUI element that holds the card.
    """
    has_button = any(isinstance(widget, models.Button) for widget in card.actions())
    drawing = _Drawing(on_action, has_button, no_rows)
    load_styles()
    with ui.card().classes("agk agk-card").props("flat") as element:
        _draw_widgets(card.widgets, drawing)
    return element


def _draw_widgets(widgets: Sequence[Any], drawing: _Drawing) -> None:
    """Draw widgets one after the other."""
    for widget in widgets:
        _DRAW[type(widget)](widget, drawing)


def _draw_text(widget: models.Text, drawing: _Drawing) -> None:
    """Draw plain text, with its line ends."""
    ui.label(widget.text).classes(f"agk-text agk-text-{widget.style}")


def _draw_markdown(widget: models.Markdown, drawing: _Drawing) -> None:
    """Draw formatted text."""
    draw_markdown(widget.text)


def _draw_header(widget: models.Header, drawing: _Drawing) -> None:
    """Draw the title of a card."""
    with ui.column().classes("agk-heading"):
        ui.label(widget.text).classes("agk-heading-text").props(
            "role=heading aria-level=2"
        )
        if widget.subtitle:
            ui.label(widget.subtitle).classes("agk-small")


def _draw_section(widget: models.Section, drawing: _Drawing) -> None:
    """Draw a titled paragraph."""
    with ui.column().classes("agk-section"):
        _draw_title(widget.title)
        if widget.text:
            ui.label(widget.text).classes("agk-text")


def _draw_title(text: str) -> None:
    """Draw the title of a part of the card."""
    ui.label(text).classes("agk-section-title").props("role=heading aria-level=3")


def _draw_fields(widget: models.Fields, drawing: _Drawing) -> None:
    """Draw labels beside their values."""
    with ui.grid().classes("agk-fields"):
        for entry in widget.fields:
            ui.label(entry.label).classes("agk-field-name")
            ui.label(in_order(entry.value)).classes("agk-text")


def _draw_image(widget: models.Image, drawing: _Drawing) -> None:
    """Draw a picture with the text that replaces it for a reader who cannot see it."""
    with ui.column().classes("agk-figure"):
        picture = ui.element("img").classes("agk-picture")
        # Set as values, because a text for `props` would be read as several properties
        picture.props["src"] = widget.url
        picture.props["alt"] = widget.alt
        picture.props["referrerpolicy"] = "no-referrer"
        if widget.caption:
            ui.label(widget.caption).classes("agk-small")


def _draw_divider(widget: models.Divider, drawing: _Drawing) -> None:
    """Draw a line."""
    ui.separator().classes("agk-line")


def _draw_actions(widget: models.Actions, drawing: _Drawing) -> None:
    """Draw buttons, lists and boxes side by side."""
    with ui.row().classes("agk-actions"):
        _draw_widgets(widget.items, drawing)


def _draw_table(widget: models.Table, drawing: _Drawing) -> None:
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
    table = ui.table(columns=columns, rows=rows, row_key="key")
    table.classes("agk-table").props("flat dense")
    table.props["no-data-label"] = drawing.no_rows
    for n in with_badge:
        table.add_slot(f"body-cell-{n}", _BADGE_CELL.replace("NUMBER", str(n)))


def _draw_bars(widget: models.BarChart, drawing: _Drawing) -> None:
    """Draw each series as bars."""
    _draw_series(widget, drawing, {"type": "bar", "barMaxWidth": 40})


def _draw_lines(widget: models.LineChart, drawing: _Drawing) -> None:
    """Draw each series as a line, which stops at a gap."""
    _draw_series(widget, drawing, {"type": "line", "connectNulls": False})


def _draw_series(
    widget: models.SeriesChart, drawing: _Drawing, look: dict[str, Any]
) -> None:
    """Draw one or more series over the same labels."""
    has_legend = len(widget.series) > 1
    options: dict[str, Any] = {
        "tooltip": {"trigger": "axis"},
        "grid": {
            "left": 8,
            "right": 16,
            "top": 16 + (24 if has_legend else 0) + (16 if widget.unit else 0),
            "bottom": 8,
            "containLabel": True,
        },
        "xAxis": {"type": "category", "data": widget.labels},
        "yAxis": {"type": "value"},
        "series": [
            {**look, "name": one.name, "data": one.values} for one in widget.series
        ],
    }
    if widget.unit:
        # Above the axis and to the right, because a long one would be cut at the left
        options["yAxis"] |= {"name": widget.unit, "nameTextStyle": {"align": "left"}}
    if has_legend:
        options["legend"] = {"top": 0, "type": "scroll"}
    _draw_chart(
        widget, drawing, options, [(one.name, one.values) for one in widget.series]
    )


def _draw_pie(widget: models.PieChart, drawing: _Drawing) -> None:
    """Draw the parts as a ring, without those that have no value."""
    # ECharts reads braces in this text as names of its own
    unit = "".join(sign for sign in widget.unit or "" if sign not in "{}")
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
                "radius": ["45%", "75%"],
                "center": ["50%", "56%"],
                "label": {"show": False},
                "data": [
                    {"name": name, "value": value}
                    for name, value in zip(widget.labels, widget.values, strict=True)
                    if value is not None
                ],
            }
        ],
    }
    _draw_chart(widget, drawing, options, [("", widget.values)])


def _draw_chart(
    widget: models.SeriesChart | models.PieChart,
    drawing: _Drawing,
    options: dict[str, Any],
    series: list[tuple[str, list[int | float | None]]],
) -> None:
    """Draw a chart with its title, and name it for a screen reader."""
    if widget.title:
        _draw_title(widget.title)
    if not widget.labels:
        ui.label(drawing.no_rows).classes("agk-small")
        return
    # As HTML, a name of the agent could change the page
    options["tooltip"] |= {"renderMode": "richText", "confine": True}
    # ECharts would put an English description in place of the name below
    options |= {"aria": {"enabled": False}, "animation": False}
    chart = ui.echart(options, theme=chart_theme(), renderer="svg")
    chart.classes("agk-chart")
    chart.props["role"] = "img"
    chart.props["aria-label"] = widget.text or _spoken(widget, series)


def _spoken(
    widget: models.SeriesChart | models.PieChart,
    series: list[tuple[str, list[int | float | None]]],
) -> str:
    """Name a chart that has no text by its title and its first numbers."""
    unit = f" ({widget.unit})" if widget.unit else ""
    parts = [f"{widget.title or ''}{unit}".strip()]
    for name, values in series[:_SPOKEN]:
        points = [
            f"{label} {'–' if value is None else value}"
            for label, value in zip(widget.labels, values, strict=True)
        ]
        more = ", …" if len(points) > _SPOKEN else ""
        start = f"{name}: " if name else ""
        parts.append(f"{start}{', '.join(points[:_SPOKEN])}{more}")
    return ". ".join(part for part in parts if part)


def _cell_class(widget: models.Table, column: int) -> str:
    """Return the class of a column's cells, by what the column holds."""
    if widget.is_numeric(column):
        return "agk-cell-number"
    longest = max((len(str(row[column])) for row in widget.rows), default=0)
    return "agk-cell-long" if longest > _LONG_CELL else ""


def _draw_button(widget: models.Button, drawing: _Drawing) -> None:
    """Draw a button. A click takes the passwords, which then leave their boxes."""

    def press() -> Any:
        result = drawing.act(widget, widget.value)
        # After a refused click, the user presses again and needs them
        if result is not False:
            for box in drawing.passwords:
                box.value = ""
        return result

    button = ui.button(widget.label, color=None, on_click=press)
    button.classes(f"agk-button agk-button-{widget.style}").props("no-caps unelevated")


def _draw_select(widget: models.Select, drawing: _Drawing) -> None:
    """Draw a list for one option, or check boxes for several."""
    draw = _draw_boxes if widget.multiple else _draw_list
    read = draw(widget, None if drawing.has_button else drawing.act)
    drawing.answers[widget.id] = lambda: widget.answer(read())


def _draw_boxes(
    widget: models.Select, act: Callable[..., Any] | None
) -> Callable[[], Any]:
    """Draw a check box for each option. With `act`, each change is sent at once."""

    def read() -> list[str]:
        return [value for value, box in boxes.items() if box.value]

    sent = list(widget.value or [])

    def choose() -> Any:
        nonlocal sent
        values = read()
        if act is None or values == sent:
            return None
        result = act(widget, values)
        if result is False:
            # The choice that the agent knows. It is the same as `sent`, so nothing goes out
            for value, box in boxes.items():
                box.value = value in sent
            return None
        sent = values
        return result

    with ui.column().classes("agk-control agk-boxes") as place:
        place.props["role"] = "group"
        if widget.label:
            place.props["aria-label"] = widget.label
            ui.label(widget.label).classes("agk-label")
        boxes = {
            option.value: ui.checkbox(
                option.label, value=option.value in sent, on_change=choose
            )
            .classes("agk-check")
            .props("dense")
            for option in widget.options
        }
    return read


def _draw_list(
    widget: models.Select, act: Callable[..., Any] | None
) -> Callable[[], Any]:
    """Draw a list. With `act`, a choice is sent at once."""
    sent = widget.value

    def choose(event: ValueChangeEventArguments[Any]) -> Any:
        nonlocal sent
        if act is None or event.value == sent:
            return None
        result = act(widget, event.value)
        if result is False:
            # Without this, choosing the same option again would change and send nothing
            select.value = sent
            return None
        sent = event.value
        return result

    with _labelled(widget.label) as place:
        select = ui.select(
            {option.value: option.label for option in widget.options},
            value=widget.value,
            on_change=choose,
        )
    _connect(place, select)
    style_menu(select)
    return lambda: select.value


def _draw_input(widget: models.Input, drawing: _Drawing) -> None:
    """Draw a box for text."""
    if not widget.multiline:
        _draw_line(widget, drawing, widget.value, placeholder=widget.placeholder)
        return
    with _labelled(widget.label, wide=True) as place:
        box = ui.textarea(value=widget.value, placeholder=widget.placeholder)
    _connect(place, box)
    box.props("autogrow rows=2")
    drawing.answers[widget.id] = lambda: widget.answer(box.value)


def _draw_number(widget: models.NumberInput, drawing: _Drawing) -> None:
    """Draw a box for a number."""
    text = "" if widget.value is None else str(widget.value)
    # Without `step`, a browser marks a number with a fraction as a wrong one
    _draw_line(widget, drawing, text, type="number").props("step=any")


def _draw_date(widget: models.DateInput, drawing: _Drawing) -> None:
    """Draw a box for which the browser shows its own calendar."""
    look = "datetime-local" if widget.time else "date"
    _draw_line(widget, drawing, widget.value or "", type=look)


def _draw_time(widget: models.TimeInput, drawing: _Drawing) -> None:
    """Draw a box for a time of the day."""
    _draw_line(widget, drawing, widget.value or "", type="time")


def _draw_password(widget: models.PasswordInput, drawing: _Drawing) -> None:
    """Draw a box whose text the browser hides."""
    box = _draw_line(
        widget, drawing, "", placeholder=widget.placeholder, type="password"
    )
    drawing.passwords.append(box)


def _draw_line(
    widget: models.Box,
    drawing: _Drawing,
    value: str,
    *,
    placeholder: str = "",
    type: str = "text",
) -> ui.input:
    """Draw a box with one line, and return it."""
    with _labelled(widget.label) as place:
        box = ui.input(value=value, placeholder=placeholder)
    _connect(place, box)
    box.props["type"] = type
    drawing.answers[widget.id] = lambda: widget.answer(box.value)
    return box


def _labelled(label: str, *, wide: bool = False) -> ui.column:
    """Return a place for a field, with its label above."""
    place = ui.column().classes("agk-control" + (" agk-control-wide" if wide else ""))
    with place, ui.element("label").classes("agk-label"):
        ui.label(label)
    return place


def _connect(place: ui.column, field: ui.select | ui.input | ui.textarea) -> None:
    """Style a field and tie its label to it, for a screen reader and for a click."""
    field.classes("agk-input").props("outlined dense")
    name = f"agk-field-{field.id}"
    field.props["for"] = name
    place.default_slot.children[0].props["for"] = name


_DRAW: dict[type[Any], Callable[[Any, _Drawing], None]] = {
    models.Text: _draw_text,
    models.Markdown: _draw_markdown,
    models.Header: _draw_header,
    models.Section: _draw_section,
    models.Fields: _draw_fields,
    models.Image: _draw_image,
    models.Divider: _draw_divider,
    models.Actions: _draw_actions,
    models.Button: _draw_button,
    models.Select: _draw_select,
    models.Input: _draw_input,
    models.NumberInput: _draw_number,
    models.DateInput: _draw_date,
    models.TimeInput: _draw_time,
    models.PasswordInput: _draw_password,
    models.Table: _draw_table,
    models.BarChart: _draw_bars,
    models.LineChart: _draw_lines,
    models.PieChart: _draw_pie,
}
