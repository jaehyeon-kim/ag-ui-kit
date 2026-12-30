"""Draws buttons, lists and boxes.

Each box has its label above, its help below, and a line for the reason why a button did not
send it. In a card without a button, a choice is sent at once.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from nicegui import ui
from nicegui.elements.mixins.value_element import ValueElement
from nicegui.events import GenericEventArguments

from ag_ui_kit import models
from ag_ui_kit.client.labels import fill
from ag_ui_kit.web.cards.base import Control, Draw, Drawing, as_shown
from ag_ui_kit.web.elements import style_menu

# Vue writes a value in double braces as text
_OPTION = """
<q-item v-bind="props.itemProps">
  <q-item-section>
    <q-item-label>{{ props.opt.label }}</q-item-label>
    <q-item-label v-if="props.opt.text" caption class="agk-small">{{ props.opt.text }}</q-item-label>
  </q-item-section>
</q-item>
"""

# A comma ends a word as Enter does. Quasar knows only Enter.
_ON_COMMA = """(event) => {
    const box = event.target;
    if (event.key !== "," || event.isComposing || !box.value?.trim()) return;
    event.preventDefault();
    emit(box.value.trim());
}"""

# Quasar throws away the word that nobody ended when the user leaves the box
_ON_LEAVE = """(event) => {
    const text = event.target.value?.trim();
    if (text) emit(text);
}"""


class _Menu(ui.select):
    """A list whose options can have a line that explains them."""

    def __init__(self, options: list[models.Option], **settings: Any) -> None:
        """Draw the list."""
        self._texts = [option.text for option in options]
        names = {option.value: option.label for option in options}
        super().__init__(names, **settings)
        if any(self._texts):
            self.add_slot("option", _OPTION)

    def _update_options(self) -> None:
        super()._update_options()
        for entry, text in zip(self._props["options"], self._texts, strict=True):
            if text:
                entry["text"] = text


def _draw_actions(widget: models.Actions, drawing: Drawing) -> None:
    """Draw buttons, lists and boxes side by side."""
    path = drawing.path
    with ui.row().classes("agk-actions"):
        for place, widgets in widget.groups():
            drawing.draw(widgets, (*path, *place))


def _draw_button(widget: models.Button, drawing: Drawing) -> None:
    """Draw a button. A click takes the passwords, which then leave their boxes."""
    button = ui.button(widget.label, color=None, on_click=lambda: drawing.press(widget))
    button.classes(f"agk-button agk-button-{widget.style}").props("no-caps unelevated")


def _draw_select(widget: models.Select, drawing: Drawing) -> None:
    """Draw the options as a menu, or as a list of circles or boxes."""
    if widget.is_menu:
        _draw_menu(widget, drawing)
    else:
        _draw_options(widget, drawing)


def _draw_menu(widget: models.Select, drawing: Drawing) -> None:
    """Draw a list that opens."""
    first = drawing.before.value_of(widget)
    with _box(widget, drawing) as finish:
        menu = _Menu(
            widget.options,
            value=first,
            multiple=widget.multiple,
            with_input=widget.search,
            on_change=lambda event: change(event.value),
        )
        if widget.multiple:
            menu.props("use-chips")
        # Quasar says this in English
        menu.add_slot(
            "no-option",
            '<q-item><q-item-section class="agk-small">{{ props.none }}'
            "</q-item-section></q-item>".replace("props.none", "$attrs['data-none']"),
        )
        menu.props["data-none"] = drawing.labels.no_match
        _frame(menu)
        finish(menu, lambda: menu.value)
    style_menu(menu)
    change: Callable[[Any], Any] = drawing.sender(widget, first, menu.set_value)


def _draw_options(widget: models.Select, drawing: Drawing) -> None:  # noqa: C901
    """Draw every option in sight, with a box above that searches them."""
    first = drawing.before.value_of(widget)
    chosen = set(first if isinstance(first, list) else [first]) - {None}
    rows: list[tuple[models.Option, ui.element, ui.element]] = []

    def read() -> Any:
        picked = [option.value for option in widget.options if option.value in chosen]
        if widget.multiple:
            return picked
        return picked[0] if picked else None

    def show(value: Any) -> None:
        chosen.clear()
        chosen.update(value if isinstance(value, list) else [value])
        for option, sign, _ in rows:
            is_on = option.value in chosen
            if isinstance(sign, ui.checkbox):
                sign.set_value(is_on)
            else:
                sign.props["model-value"] = option.value if is_on else None

    def tick(value: str, *, is_on: bool) -> Any:
        if (value in chosen) == is_on:
            return None
        chosen.symmetric_difference_update({value})
        return change(read())

    def pick(value: str) -> Any:
        show(value)
        return change(value)

    def find(text: str) -> None:
        words = text.casefold().split()
        found = 0
        for option, _, row in rows:
            shown = f"{option.label} {option.text or ''}".casefold()
            is_match = all(word in shown for word in words)
            row.set_visibility(is_match)
            found += is_match
        none.set_visibility(not found)

    with _box(widget, drawing, group=True) as finish:
        if widget.search:
            search = ui.input(
                placeholder=drawing.labels.search,
                on_change=lambda event: find(event.value or ""),
            )
            _frame(search).props("clearable clear-icon=sym_r_close")
            search.props["aria-label"] = drawing.labels.search
        with ui.column().classes("agk-boxes") as place:
            place.props["role"] = "group" if widget.multiple else "radiogroup"
            place.props["aria-label"] = widget.label
            for option in widget.options:
                is_on = option.value in chosen
                with ui.column().classes("agk-option") as row:
                    sign: ui.element
                    if widget.multiple:
                        sign = ui.checkbox(
                            option.label,
                            value=is_on,
                            on_change=lambda event, value=option.value: tick(
                                value, is_on=event.value
                            ),
                        )
                    else:
                        sign = ui.element("q-radio")
                        sign.props["label"] = option.label
                        sign.props["val"] = option.value
                        sign.props["model-value"] = option.value if is_on else None
                        sign.on(
                            "update:model-value",
                            lambda _, value=option.value: pick(value),
                        )
                    sign.classes("agk-check").props("dense")
                    if option.text:
                        ui.label(option.text).classes("agk-small agk-option-text")
                rows.append((option, sign, row))
            none = ui.label(drawing.labels.no_match).classes("agk-small")
            none.set_visibility(False)
        finish(rows[0][1], read, inside=place)
    change: Callable[[Any], Any] = drawing.sender(widget, read(), show)


def _draw_checkbox(widget: models.Checkbox, drawing: Drawing) -> None:
    """Draw a box or a switch with its label beside it and its text below."""
    first = bool(drawing.before.value_of(widget))
    kind = ui.switch if widget.look == "switch" else ui.checkbox
    with _box(widget, drawing, is_beside=True) as finish:
        name = widget.label
        if widget.required:
            name = f"{name} ({drawing.labels.required})"
        box = kind(name, value=first, on_change=lambda event: change(event.value))
        box.classes("agk-check").props("dense")
        if widget.text:
            ui.label(widget.text).classes("agk-text agk-option-text")
        finish(box, lambda: box.value)
    change: Callable[[Any], Any] = drawing.sender(widget, first, box.set_value)


def _draw_input(widget: models.Input, drawing: Drawing) -> None:
    """Draw a box for text."""
    if not widget.multiline:
        _draw_line(widget, drawing, placeholder=widget.placeholder)
        return
    with _box(widget, drawing, wide=True) as finish:
        box = ui.textarea(
            value=drawing.before.value_of(widget), placeholder=widget.placeholder
        )
        _frame(box).props("autogrow rows=2")
        finish(box, lambda: box.value)


def _draw_number(widget: models.NumberInput, drawing: Drawing) -> None:
    """Draw a box for a number."""
    box = _draw_line(widget, drawing, type="number")
    # Without `step`, a browser marks a number with a fraction as a wrong one
    box.props["step"] = "any" if widget.step is None else widget.step
    if widget.unit:
        with box.add_slot("append"):
            ui.label(widget.unit).classes("agk-unit")


def _draw_date(widget: models.DateInput, drawing: Drawing) -> None:
    """Draw a box for which the browser shows its own calendar, or two for a range."""
    look = "datetime-local" if widget.time else "date"
    if not widget.range:
        _draw_line(widget, drawing, type=look)
        return
    first, last = drawing.before.value_of(widget) or (None, None)
    labels = drawing.labels
    with _box(widget, drawing, wide=True, group=True) as finish:
        with ui.row().classes("agk-range") as place:
            place.props["role"] = "group"
            place.props["aria-label"] = widget.label
            ends = []
            for name, value in (
                (labels.range_start, first),
                (labels.range_end, last),
            ):
                with ui.column().classes("agk-range-end"):
                    ui.label(name).classes("agk-small").props("aria-hidden=true")
                    box = _frame(ui.input(value=value or ""))
                    box.props["type"] = look
                    box.props["aria-label"] = f"{widget.label}, {name}"
                    _limit(box, widget)
                    ends.append(box)
        control = finish(ends[0], lambda: [box.value for box in ends], inside=place)
        for box in ends:
            box.on_value_change(lambda: control.show(""))


def _draw_time(widget: models.TimeInput, drawing: Drawing) -> None:
    """Draw a box for a time of the day."""
    _draw_line(widget, drawing, type="time")


def _draw_password(widget: models.PasswordInput, drawing: Drawing) -> None:
    """Draw a box whose text the browser hides."""
    _draw_line(widget, drawing, placeholder=widget.placeholder, type="password")


def _draw_tags(widget: models.TagsInput, drawing: Drawing) -> None:
    """Draw a box that turns each word into a tag, at Enter, a comma or when it is left."""

    def add(text: str) -> None:
        # `answer` divides the words and leaves out what is there already
        box.value = widget.answer([*(box.value or []), *text.split(",")])
        box.run_method("updateInputValue", "")

    with _box(widget, drawing, wide=True) as finish:
        box = ui.input_chips(
            value=list(drawing.before.value_of(widget) or []),
            new_value_mode="add-unique",
        )
        _frame(box)
        box.props["placeholder"] = widget.placeholder
        box.on("keydown", lambda event: add(event.args), js_handler=_ON_COMMA)
        box.on("focusout", lambda event: add(event.args), js_handler=_ON_LEAVE)
        finish(box, lambda: box.value)


def _draw_slider(widget: models.Slider, drawing: Drawing) -> None:
    """Draw a handle on a line, or two for a range, with the number beside the label."""
    first = drawing.before.value_of(widget)
    # The handle stands at the start until the user has moved it, and that is no answer
    now: Any = first

    def words() -> str:
        if now is None:
            return "–"
        numbers = now if isinstance(now, list) else [now]
        text = " – ".join(as_shown(number) for number in numbers)
        return f"{text} {widget.unit}" if widget.unit else text

    def move(value: Any) -> None:
        nonlocal now
        now = [value["min"], value["max"]] if widget.range else value
        shown.set_text(words())
        slider.props["aria-valuetext"] = words()

    def show(value: Any) -> None:
        nonlocal now
        slider.value = place(value)
        now = value
        shown.set_text(words())

    def place(value: Any) -> Any:
        if not widget.range:
            return widget.min if value is None else value
        start, end = value or (widget.min, widget.max)
        return {"min": start, "max": end}

    with _box(widget, drawing, wide=True, group=True) as finish:
        shown = ui.label(words()).classes("agk-slider-value").props("aria-hidden=true")
        kind = ui.range if widget.range else ui.slider
        slider: ValueElement[Any] = kind(
            min=widget.min,
            max=widget.max,
            step=widget.step,
            value=place(first),
            on_change=lambda event: move(event.value),
        )
        slider.classes("agk-slider")
        slider.props["aria-label"] = widget.label
        slider.props["aria-valuetext"] = words()
        with ui.row().classes("agk-slider-ends agk-small").props("aria-hidden=true"):
            ui.label(as_shown(widget.min))
            ui.label(as_shown(widget.max))
        finish(slider, lambda: now)
    change: Callable[[Any], Any] = drawing.sender(widget, first, show)

    def let_go(event: GenericEventArguments) -> Any:
        # A press on the place where the handle stands is an answer too. The page holds the
        # last update back for a moment, so `slider.value` can be behind
        move(event.args)
        return change(now)

    # `change` comes when the user lets go, and an update with each step
    slider.on("change", let_go)


def _draw_rating(widget: models.Rating, drawing: Drawing) -> None:
    """Draw a row of stars. A second press on the last star takes them back."""
    first = drawing.before.value_of(widget)
    with _box(widget, drawing, group=True) as finish:
        stars = ui.rating(
            value=first or 0,
            max=widget.max,
            icon="sym_r_star",
            color=None,
            on_change=lambda event: change(event.value or None),
        )
        stars.classes("agk-rating").props("icon-selected=star")
        stars.props["aria-label"] = widget.label
        stars.props["icon-aria-label"] = [
            fill(drawing.labels.stars, count=str(number), max=str(widget.max))
            for number in range(1, widget.max + 1)
        ]
        finish(stars, lambda: stars.value or None)
    change: Callable[[Any], Any] = drawing.sender(
        widget, first, lambda value: stars.set_value(value or 0)
    )


def _draw_line(
    widget: models.Box,
    drawing: Drawing,
    *,
    placeholder: str = "",
    type: str = "text",
) -> ui.input:
    """Draw a box with one line, and return it."""
    value = drawing.before.value_of(widget)
    with _box(widget, drawing) as finish:
        box = ui.input(value="" if value is None else str(value))
        _frame(box)
        box.props["placeholder"] = placeholder
        box.props["type"] = type
        _limit(box, widget)
        finish(box, lambda: box.value)
    return box


def _limit(box: ui.element, widget: models.Box) -> None:
    """Tell the browser the limits, so that its arrows and its calendar keep to them."""
    for name in ("min", "max"):
        limit = getattr(widget, name, None)
        if limit is not None:
            box.props[name] = limit


Finish = Callable[..., Control]
"""Notes a control with the function that reads it, once it is drawn."""


@contextmanager
def _box(
    widget: models.Box,
    drawing: Drawing,
    *,
    wide: bool = False,
    group: bool = False,
    is_beside: bool = False,
) -> Iterator[Finish]:
    """Draw what every box has: the label, the help, and the line for a problem.

    Args:
        widget: The widget.
        drawing: The card.
        wide: Whether the box takes the width of the card.
        group: Whether the label names several controls, so that it belongs to none.
        is_beside: Whether the control draws the label itself.

    Yields:
        Finish: A function that notes the control inside.
    """
    looks = "agk-control" + (" agk-control-wide" if wide else "")
    label: ui.element | None = None
    noted: list[Control] = []
    line = ui.label().classes("agk-problem").props("role=alert")
    words = ui.label(widget.help).classes("agk-small agk-help") if widget.help else None

    def finish(
        element: ui.element,
        read: Callable[[], Any],
        *,
        inside: ui.element | None = None,
    ) -> Control:
        control = drawing.add(widget, element, read, line)
        if isinstance(element, ValueElement):
            element.on_value_change(lambda: control.show(""))
        named = inside or element
        # Chat pages use the id to give the cursor back after a card is drawn again
        element.props["data-agk-box"] = widget.id
        names = [line.html_id]
        if words is not None:
            names.insert(0, words.html_id)
        named.props["aria-describedby"] = " ".join(names)
        if widget.required and not is_beside:
            named.props["aria-required"] = "true"
        if label is not None and not group:
            label.props["for"] = element.html_id
        noted.append(control)
        return control

    with ui.column().classes(looks) as place:
        if not is_beside and (widget.label.strip() or widget.required):
            label = ui.element("div" if group else "label").classes("agk-label")
            with label:
                ui.label(widget.label)
                if widget.required:
                    ui.label(f"({drawing.labels.required})").classes("agk-required")
            if group:
                label.props["aria-hidden"] = "true"
        yield finish
    # Both are made before the control, which names them for a screen reader
    if words is not None:
        words.move(place)
    line.move(place)
    line.set_visibility(False)


def _frame(field: Any) -> Any:
    """Give a field the look of the chat."""
    return field.classes("agk-input").props("outlined dense")


DRAW: dict[type[Any], Draw] = {
    models.Actions: _draw_actions,
    models.Button: _draw_button,
    models.Select: _draw_select,
    models.Checkbox: _draw_checkbox,
    models.Input: _draw_input,
    models.NumberInput: _draw_number,
    models.DateInput: _draw_date,
    models.TimeInput: _draw_time,
    models.PasswordInput: _draw_password,
    models.TagsInput: _draw_tags,
    models.Slider: _draw_slider,
    models.Rating: _draw_rating,
}
