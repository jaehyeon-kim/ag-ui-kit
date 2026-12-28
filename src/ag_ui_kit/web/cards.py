"""Draws a card as NiceGUI elements, one function for each of the twelve widgets.

The text of a card can come from an agent. It is set as text, which the browser never reads
as HTML, and Markdown keeps only the HTML that Markdown itself makes.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui
from nicegui.events import ValueChangeEventArguments

from ag_ui_kit import models
from ag_ui_kit.client.interrupts import in_order
from ag_ui_kit.web.elements import style_menu
from ag_ui_kit.web.markdown import draw_markdown
from ag_ui_kit.web.theme import chart_theme, load_styles

OnAction = Callable[[models.Button | models.Select, Any, dict[str, Any]], Any]
"""Runs on a click or a choice, with the widget, its value and the values of the card. When
it returns False, the choice was refused."""

_LONG_CELL = 32
"""A longer text in a table wraps, and a shorter one stays on its line."""

_BOX_TYPES = {"datetime": "datetime-local"}
"""The names that HTML has for a kind of box, where they differ."""

# Vue writes a value in double braces as text, so a cell cannot hold HTML
_BADGE_CELL = """
<q-td :props="props">
  <span v-if="props.row['NUMBER-badge']"
    :class="'agk-badge agk-badge-' + props.row['NUMBER-badge']">{{ props.value }}</span>
  <template v-else>{{ props.value }}</template>
</q-td>
"""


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
        no_rows: What an empty table says.

    Returns:
        The NiceGUI element that holds the card.
    """
    inputs: dict[str, Callable[[], Any]] = {}
    has_button = any(isinstance(widget, models.Button) for widget in card.actions())

    def act(widget: models.Button | models.Select, value: Any) -> Any:
        if on_action is None:
            return None
        return on_action(widget, value, {name: read() for name, read in inputs.items()})

    def draw_action(widget: models.Button | models.Select | models.Input) -> None:
        if isinstance(widget, models.Button):
            _draw_button(widget, act)
        elif isinstance(widget, models.Select):
            send = None if has_button else act
            draw = _draw_boxes if widget.multiple else _draw_select
            inputs[widget.id] = draw(widget, send)
        else:
            inputs[widget.id] = _draw_input(widget)

    load_styles()
    with ui.card().classes("agk agk-card").props("flat") as element:
        for widget in card.widgets:
            if isinstance(widget, models.Actions):
                with ui.row().classes("agk-actions"):
                    for item in widget.items:
                        draw_action(item)
            elif isinstance(widget, models.Button | models.Select | models.Input):
                draw_action(widget)
            else:
                _DRAW[type(widget)](widget)
    for child in element:
        if isinstance(child, ui.table):
            child.props["no-data-label"] = no_rows
    return element


def _draw_text(widget: models.Text) -> None:
    """Draw plain text, with its line ends."""
    ui.label(widget.text).classes(f"agk-text agk-text-{widget.style}")


def _draw_markdown(widget: models.Markdown) -> None:
    """Draw formatted text."""
    draw_markdown(widget.text)


def _draw_header(widget: models.Header) -> None:
    """Draw the title of a card."""
    with ui.column().classes("agk-heading"):
        ui.label(widget.text).classes("agk-heading-text").props(
            "role=heading aria-level=2"
        )
        if widget.subtitle:
            ui.label(widget.subtitle).classes("agk-small")


def _draw_section(widget: models.Section) -> None:
    """Draw a titled paragraph."""
    with ui.column().classes("agk-section"):
        ui.label(widget.title).classes("agk-section-title").props(
            "role=heading aria-level=3"
        )
        if widget.text:
            ui.label(widget.text).classes("agk-text")


def _draw_fields(widget: models.Fields) -> None:
    """Draw labels beside their values."""
    with ui.grid().classes("agk-fields"):
        for field in widget.fields:
            ui.label(field.label).classes("agk-field-name")
            ui.label(in_order(field.value)).classes("agk-text")


def _draw_image(widget: models.Image) -> None:
    """Draw a picture with the text that replaces it for a reader who cannot see it."""
    with ui.column().classes("agk-figure"):
        picture = ui.element("img").classes("agk-picture")
        # Set as values, because a text for `props` would be read as several properties
        picture.props["src"] = widget.url
        picture.props["alt"] = widget.alt
        picture.props["referrerpolicy"] = "no-referrer"
        if widget.caption:
            ui.label(widget.caption).classes("agk-small")


def _draw_divider(widget: models.Divider) -> None:
    """Draw a line."""
    ui.separator().classes("agk-line")


def _draw_table(widget: models.Table) -> None:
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
            style = widget.badges.get(str(value))
            if style is not None:
                row[f"{n}-badge"] = style
                with_badge.add(n)
    if widget.caption:
        ui.label(widget.caption).classes("agk-small")
    if widget.chart is not None and _draw_chart(widget):
        return
    table = ui.table(columns=columns, rows=rows, row_key="key")
    table.classes("agk-table").props("flat dense")
    for n in with_badge:
        table.add_slot(f"body-cell-{n}", _BADGE_CELL.replace("NUMBER", str(n)))


def _draw_chart(widget: models.Table) -> bool:
    """Draw the rows as a chart, and return False when no column after the first holds numbers."""
    names = ["" if row[0] is None else str(row[0]) for row in widget.rows]
    # The first column holds the names, which can be numbers too, such as years
    series = [n for n in range(1, len(widget.columns)) if widget.is_numeric(n)]
    if not series:
        return False
    # As HTML, a name of the agent could change the page
    options: dict[str, Any] = {
        "tooltip": {"trigger": "axis", "renderMode": "richText", "confine": True},
        "aria": {"enabled": True},
        "animation": False,
    }
    if widget.chart == "pie":
        first = series[0]
        options["tooltip"]["trigger"] = "item"
        # Names beside the ring would be cut on a phone
        options["legend"] = {"top": 0, "type": "scroll"}
        options["series"] = [
            {
                "type": "pie",
                "radius": ["45%", "75%"],
                "center": ["50%", "56%"],
                "label": {"show": False},
                "data": [
                    {"name": name, "value": row[first]}
                    for name, row in zip(names, widget.rows, strict=True)
                ],
            }
        ]
    else:
        options["grid"] = {
            "left": 8,
            "right": 16,
            "top": 40 if len(series) > 1 else 16,
            "bottom": 8,
            "containLabel": True,
        }
        options["xAxis"] = {"type": "category", "data": names}
        options["yAxis"] = {"type": "value"}
        if len(series) > 1:
            options["legend"] = {"top": 0}
        options["series"] = [
            {
                "type": widget.chart,
                "name": widget.columns[n],
                "data": [row[n] for row in widget.rows],
                "barMaxWidth": 40,
            }
            for n in series
        ]
    chart = ui.echart(options, theme=chart_theme(), renderer="svg")
    chart.classes("agk-chart")
    chart.props["role"] = "img"
    chart.props["aria-label"] = widget.caption or widget.columns[series[0]]
    return True


def _cell_class(widget: models.Table, column: int) -> str:
    """Return the class of a column's cells, by what the column holds."""
    if widget.is_numeric(column):
        return "agk-cell-number"
    longest = max((len(str(row[column])) for row in widget.rows), default=0)
    return "agk-cell-long" if longest > _LONG_CELL else ""


def _draw_button(widget: models.Button, act: Callable[..., Any]) -> None:
    """Draw a button."""
    button = ui.button(
        widget.label,
        color=None,
        on_click=lambda: act(widget, widget.value),
    )
    button.classes(f"agk-button agk-button-{widget.style}").props("no-caps unelevated")


def _draw_boxes(
    widget: models.Select, act: Callable[..., Any] | None
) -> Callable[[], Any]:
    """Draw a check box for each option. With `act`, each change is sent at once."""

    def read() -> list[str]:
        return [value for value, box in boxes.items() if box.value]

    sent = list(widget.values)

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
                option.label, value=option.value in widget.values, on_change=choose
            )
            .classes("agk-check")
            .props("dense")
            for option in widget.options
        }
    return read


def _draw_select(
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


def _draw_input(widget: models.Input) -> Callable[[], Any]:
    """Draw a box for text."""
    kind = ui.textarea if widget.multiline else ui.input
    with _labelled(widget.label, wide=widget.multiline) as place:
        box = kind(value=widget.value, placeholder=widget.placeholder)
    _connect(place, box)
    if widget.multiline:
        box.props("autogrow rows=2")
    elif widget.kind != "text":
        box.props["type"] = _BOX_TYPES.get(widget.kind, widget.kind)
    return lambda: "" if box.value is None else str(box.value)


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


_DRAW: dict[type[Any], Callable[[Any], None]] = {
    models.Text: _draw_text,
    models.Markdown: _draw_markdown,
    models.Header: _draw_header,
    models.Section: _draw_section,
    models.Fields: _draw_fields,
    models.Image: _draw_image,
    models.Divider: _draw_divider,
    models.Table: _draw_table,
}
