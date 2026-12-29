"""Draws buttons, lists and boxes."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, ClassVar

from pydantic import JsonValue
from textual import events, on
from textual.binding import Binding, BindingType
from textual.containers import HorizontalGroup
from textual.content import Content
from textual.message import Message
from textual.validation import Function
from textual.widget import Widget
from textual.widgets import (
    Button,
    Checkbox,
    Collapsible,
    Input,
    OptionList,
    Select,
    Static,
    Switch,
    TextArea,
)
from textual.widgets.button import ButtonVariant
from textual.widgets.option_list import Option

from ag_ui_kit import models
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.terminal.cards.base import (
    CardControl,
    Draw,
    Drawing,
    Lines,
    as_shown,
    muted,
)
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
        self.checks = button.checks


class CardSelect(Select[str]):
    """A list of a card that opens."""

    def __init__(
        self, select: models.Select, labels: Labels, chosen: str | None
    ) -> None:
        """
        Draw a list.

        Args:
            select (models.Select): The select of the card.
            labels (Labels): The texts of the interface.
            chosen (str | None): The value of the option that is picked at first.
        """
        self._first = chosen
        super().__init__(
            [(_option_text(option), option.value) for option in select.options],
            prompt=plain(labels.choose),
            value=Select.NULL if chosen is None else chosen,
            name=select.id,
            classes="card-field",
            compact=True,
        )

    @property
    def chosen(self) -> str | None:
        """The value of the option, None without a choice."""
        if not self.is_mounted:
            # Textual gives the list its first value once it is on the screen
            return self._first
        return None if self.is_blank() else str(self.value)

    def choose(self, value: str | None) -> None:
        """
        Pick an option.

        Args:
            value (str | None): Its value, None for no choice.
        """
        self.value = Select.NULL if value is None else value


def _option_text(option: models.Option) -> Content:
    """The label of an option on one line, with the text that explains it."""
    label = content(" ".join(option.label.split()))
    if option.text:
        label += content(f"  {' '.join(option.text.split())}").stylize("dim")
    return label


class CardBoxes(OptionList):
    """The options of a card in sight, of which the user ticks one or several."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("space", "select", show=False)]

    class Changed(Message):
        """The user ticked an option, or took the tick away."""

        def __init__(self, boxes: CardBoxes) -> None:
            """
            Hold the options.

            Args:
                boxes (CardBoxes): The options.
            """
            super().__init__()
            self.boxes = boxes

    def __init__(self, select: models.Select, chosen: str | list[str] | None) -> None:
        """
        Draw a line for each option.

        Args:
            select (models.Select): The select of the card.
            chosen (str | list[str] | None): The value or the values picked at first.
        """
        self._select = select
        self._chosen: set[str] = set()
        self._tick(chosen)
        # The options that the user has not filtered out
        self._shown = list(select.options)
        super().__init__(
            *(Option(self._line(option)) for option in self._shown),
            name=select.id,
            classes="card-field",
            markup=False,
            compact=True,
        )

    @property
    def chosen(self) -> Any:
        """The value of the ticked option, or a list in their order with `multiple`."""
        values = [option.value for option in self._select.options]
        found = [value for value in values if value in self._chosen]
        if self._select.multiple:
            return found
        return found[0] if found else None

    def _tick(self, values: str | list[str] | None) -> None:
        if values is None:
            values = []
        self._chosen = set(values if isinstance(values, list) else [values])

    def choose(self, values: str | list[str] | None) -> None:
        """
        Tick these options and no others, without a message.

        Args:
            values (str | list[str] | None): The value or the values.
        """
        self._tick(values)
        for number, option in enumerate(self._shown):
            self.replace_option_prompt_at_index(number, self._line(option))

    def find(self, text: str) -> int:
        """
        Show only the options that hold every word.

        Args:
            text (str): The words.

        Returns:
            int: How many options are left.
        """
        words = text.casefold().split()
        self._shown = [
            option
            for option in self._select.options
            if all(
                word in f"{option.label} {option.text or ''}".casefold()
                for word in words
            )
        ]
        self.clear_options()
        self.add_options([Option(self._line(option)) for option in self._shown])
        return len(self._shown)

    def _line(self, option: models.Option) -> Content:
        # A letter and not only a colour, which some terminals and users do not have
        sign = "x" if option.value in self._chosen else " "
        box = f"[{sign}] " if self._select.multiple else f"({sign}) "
        return Content(box) + _option_text(option)

    def on_focus(self) -> None:
        """Start at the first option."""
        if self.highlighted is None and self._shown:
            self.highlighted = 0

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        """
        Turn the option that the user pressed.

        Args:
            event (OptionList.OptionSelected): The key or the click.
        """
        event.stop()
        value = self._shown[event.option_index].value
        if self._select.multiple:
            self.choose(list(self._chosen ^ {value}))
        else:
            self.choose(value)
        self.post_message(self.Changed(self))


class _Options(CardControl):
    """The options of a list in sight, with a box that searches them, or in a part."""

    def __init__(self, select: models.Select, drawing: Drawing) -> None:
        """
        Draw the options.

        Args:
            select (models.Select): The widget of the card.
            drawing (Drawing): The card.
        """
        self._select = select
        self._boxes = CardBoxes(select, drawing.before.value_of(select))
        self._none = muted(drawing.labels.no_match)
        self._none.display = False
        self._prompt = drawing.labels.choose
        controls: list[Widget] = [self._boxes]
        self._search: Input | None = None
        if select.search:
            self._search = Input(
                placeholder=plain(drawing.labels.search),
                compact=True,
                classes="card-search",
            )
            controls = [self._search, self._boxes, self._none]
        self._menu: Collapsible | None = None
        if select.is_menu:
            self._menu = Collapsible(*controls, classes="card-menu", title="")
            controls = [self._menu]
        super().__init__(
            select,
            drawing,
            *controls,
            read=lambda: self._boxes.chosen,
            put=self._choose_again,
        )
        self._name_choice()

    def _choose_again(self, value: Any) -> None:
        self._boxes.choose(value)
        self._name_choice()

    def _name_choice(self) -> None:
        """Write what is picked on the line of the menu."""
        if self._menu is None:
            return
        chosen = self._boxes.chosen
        values = chosen if isinstance(chosen, list) else [chosen]
        names = [o.label for o in self._select.options if o.value in values]
        title: Any = content(" ".join(", ".join(names).split()) or self._prompt)
        self._menu.title = title

    def on_mount(self) -> None:
        """Write the line again, once its parts are there."""
        self._name_choice()

    @on(CardBoxes.Changed)
    def _pick(self, event: CardBoxes.Changed) -> None:
        event.stop()
        self._name_choice()
        if self._menu is not None and not self._select.multiple:
            self._menu.collapsed = True
        self.changed()

    @on(Input.Changed, ".card-search")
    def _find(self, event: Input.Changed) -> None:
        event.stop()
        self._none.display = not self._boxes.find(event.value)


def _select(widget: models.Select, drawing: Drawing) -> Widget:
    if widget.multiple or widget.search or not widget.is_menu:
        return _Options(widget, drawing)
    menu = CardSelect(widget, drawing.labels, drawing.before.value_of(widget))
    return CardControl(widget, drawing, menu, read=lambda: menu.chosen, put=menu.choose)


class CardCheckbox(Checkbox):
    """A box with its label beside it, whose sign is there only while it is ticked."""

    BUTTON_LEFT = ""
    BUTTON_RIGHT = ""

    @property
    def BUTTON_INNER(self) -> str:  # type: ignore[override]
        """The box and its sign, of which Textual changes only the colour."""
        return "[x]" if self.value else "[ ]"


def _checkbox(widget: models.Checkbox, drawing: Drawing) -> Widget:
    first = bool(drawing.before.value_of(widget))
    if widget.look == "switch":
        switch = Switch(first, animate=False, name=widget.id, classes="card-field")
        return CardControl(
            widget,
            drawing,
            switch,
            read=lambda: switch.value,
            put=lambda value: setattr(switch, "value", value),
            below=widget.text,
        )
    name = " ".join(widget.label.split())
    if widget.required:
        name = f"{name} ({drawing.labels.required})"
    box = CardCheckbox(
        content(name), first, name=widget.id, classes="card-field", compact=True
    )
    return CardControl(
        widget,
        drawing,
        box,
        read=lambda: box.value,
        put=lambda value: setattr(box, "value", value),
        label="",
        below=widget.text,
    )


def _input(widget: models.Input, drawing: Drawing) -> Widget:
    if not widget.multiline:
        return _line(widget, drawing, widget.placeholder)
    box = TextArea(
        plain(drawing.before.value_of(widget)),
        placeholder=content(widget.placeholder),
        name=widget.id,
        classes="card-field",
    )
    return CardControl(widget, drawing, box, read=lambda: box.text)


def _number(widget: models.NumberInput, drawing: Drawing) -> Widget:
    label = f"{widget.label} ({widget.unit})" if widget.unit else None
    return _line(widget, drawing, is_number=True, label=label)


def _date(widget: models.DateInput, drawing: Drawing) -> Widget:
    form = "YYYY-MM-DDTHH:MM" if widget.time else "YYYY-MM-DD"
    if not widget.range:
        return _line(widget, drawing, form)
    return _range(widget, drawing, form)


def _time(widget: models.TimeInput, drawing: Drawing) -> Widget:
    return _line(widget, drawing, "HH:MM")


def _password(widget: models.PasswordInput, drawing: Drawing) -> Widget:
    return _line(widget, drawing, widget.placeholder, is_hidden=True)


def _tags(widget: models.TagsInput, drawing: Drawing) -> Widget:
    """One line with a comma between two words."""
    first = drawing.before.value_of(widget)
    text = first if isinstance(first, str) else ", ".join(first)
    return _line(widget, drawing, widget.placeholder, value=text)


def _line(
    widget: models.Box,
    drawing: Drawing,
    placeholder: str = "",
    *,
    value: str | None = None,
    is_number: bool = False,
    is_hidden: bool = False,
    label: str | None = None,
) -> Widget:
    """A box with one line, which is red while it holds no answer of the right type."""
    first = drawing.before.value_of(widget) if value is None else value
    box = _field(widget, first, placeholder, is_number=is_number, is_hidden=is_hidden)
    return CardControl(widget, drawing, box, read=lambda: box.value, label=label)


def _field(
    widget: models.Box,
    value: Any,
    placeholder: str = "",
    *,
    is_number: bool = False,
    is_hidden: bool = False,
    is_end: bool = False,
) -> Input:
    """The box itself. The second one of a range has a name of its own."""

    def is_readable(text: str) -> bool:
        given = [text, text] if getattr(widget, "range", False) else text
        return not text.strip() or widget.answer(given) is not None

    return Input(
        "" if value is None else plain(str(value)),
        placeholder=plain(placeholder),
        type="number" if is_number else "text",
        password=is_hidden,
        validators=[Function(is_readable)],
        valid_empty=True,
        name=f"{widget.id} end" if is_end else widget.id,
        classes="card-field",
        compact=True,
    )


def _range(widget: models.Box, drawing: Drawing, placeholder: str) -> Widget:
    """Two boxes with their names before them."""
    first, last = drawing.before.value_of(widget) or ("", "")
    start = _field(widget, first, placeholder)
    end = _field(widget, last, placeholder, is_end=True)
    labels = drawing.labels
    return CardControl(
        widget,
        drawing,
        *_ends(labels, start, end),
        read=lambda: [start.value, end.value],
    )


def _ends(labels: Labels, start: Input, end: Input) -> Sequence[Widget]:
    """The two lines of a range."""
    return [
        HorizontalGroup(muted(name).add_class("card-end"), box)
        for name, box in ((labels.range_start, start), (labels.range_end, end))
    ]


class _Slider(CardControl):
    """A number box in place of the handle. The arrow keys change it by a step."""

    def __init__(self, slider: models.Slider, drawing: Drawing) -> None:
        """
        Draw one box, or two for a range.

        Args:
            slider (models.Slider): The widget of the card.
            drawing (Drawing): The card.
        """
        self._slider = slider
        low, high = as_shown(slider.min), as_shown(slider.max)
        limits = fill(drawing.labels.limits, min=low, max=high)
        if slider.unit:
            limits = f"{limits} {slider.unit}"
        first = drawing.before.value_of(slider)
        ends = (first or ("", "")) if slider.range else (first,)
        self._fields = [
            _field(slider, value, is_number=True, is_end=bool(number))
            for number, value in enumerate(ends)
        ]
        controls: Sequence[Widget] = self._fields
        if slider.range:
            controls = _ends(drawing.labels, *self._fields)
        super().__init__(
            slider,
            drawing,
            *controls,
            read=self._read_fields,
            put=self._write_fields,
            below=limits,
        )

    def _read_fields(self) -> Any:
        texts = [field.value for field in self._fields]
        return texts if self._slider.range else texts[0]

    def _write_fields(self, value: Any) -> None:
        values = value if isinstance(value, list) else [value]
        for field, text in zip(self._fields, values, strict=True):
            field.value = text

    def on_key(self, event: events.Key) -> None:
        """
        Go up or down by a step.

        Args:
            event (events.Key): The key.
        """
        field = self.screen.focused
        if event.key not in ("up", "down") or field not in self._fields:
            return
        event.stop()
        event.prevent_default()
        assert isinstance(field, Input)
        slider = self._slider
        try:
            number = float(field.value)
        except ValueError:
            # The first key goes to the start, as the handle of the browser stands there
            field.value = as_shown(slider.min)
            return
        number += slider.step if event.key == "up" else -slider.step
        number = min(max(number, slider.min), slider.max)
        field.value = as_shown(int(number) if float(number).is_integer() else number)

    @on(Input.Submitted)
    def _finish(self, event: Input.Submitted) -> None:
        event.stop()
        self._send()

    def on_descendant_blur(self) -> None:
        """Take the number when the user leaves the box, as when the handle is let go."""
        if self.is_attached:
            self._send()

    def _send(self) -> None:
        # Half of a range or a number outside the limits is no answer to send at once
        if self._sends and self.answer() is not None and self.check():
            self.changed()


class Stars(Static, can_focus=True):
    """A row of stars, of which the user gives some with the arrow keys or a number."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("left,down", "move(-1)", show=False),
        Binding("right,up", "move(1)", show=False),
        Binding("enter,space", "finish", show=False),
    ]

    class Changed(Message):
        """The user gave another number of stars."""

    def __init__(self, rating: models.Rating, value: int | None) -> None:
        """
        Draw the stars.

        Args:
            rating (models.Rating): The widget of the card.
            value (int | None): How many are given at first.
        """
        super().__init__(name=rating.id, classes="card-field card-stars")
        self._most = rating.max
        self.value = value
        self.show(value)

    def show(self, value: int | None) -> None:
        """
        Show a number of stars.

        Args:
            value (int | None): The number, None for no answer.
        """
        self.value = value or None
        given = value or 0
        number = f"  {given}/{self._most}" if given else ""
        self.update(Content("★" * given + "☆" * (self._most - given) + number))

    def action_move(self, way: int) -> None:
        """
        Give one star more or less. Enter then sends it.

        Args:
            way (int): 1 or -1.
        """
        self.show(min(max((self.value or 0) + way, 0), self._most))

    def action_finish(self) -> None:
        """Take the stars as they are."""
        self.post_message(self.Changed())

    def on_key(self, event: events.Key) -> None:
        """
        Take the number that the user pressed.

        Args:
            event (events.Key): The key.
        """
        if event.character is None or not event.character.isdecimal():
            return
        # Ten stars have no key of their own, so 0 stands for them
        number = int(event.character) or 10
        if number <= self._most:
            event.stop()
            self.show(number)
            self.post_message(self.Changed())

    def on_click(self, event: events.Click) -> None:
        """
        Give the stars up to the one that was clicked.

        Args:
            event (events.Click): The click.
        """
        offset = event.get_content_offset(self)
        if offset is not None and offset.x < self._most:
            self.show(offset.x + 1)
            self.post_message(self.Changed())

    def on_blur(self) -> None:
        """Take the stars when the user goes on, as a box does."""
        if self.is_attached:
            self.post_message(self.Changed())


class _Rating(CardControl):
    """The stars with their label."""

    @on(Stars.Changed)
    def _rate(self, event: Stars.Changed) -> None:
        event.stop()
        self.changed()


def _rating(widget: models.Rating, drawing: Drawing) -> Widget:
    stars = Stars(widget, drawing.before.value_of(widget))
    return _Rating(widget, drawing, stars, read=lambda: stars.value, put=stars.show)


def _button(widget: models.Button, drawing: Drawing) -> Widget:
    return CardButton(widget)


def _actions(widget: models.Actions, drawing: Drawing) -> Widget:
    path = drawing.path
    ((place, widgets),) = widget.groups()
    drawn = drawing.draw(widgets, (*path, *place))
    return Lines(*drawn, classes="card-actions")


DRAW: dict[type[Any], Draw] = {
    models.Actions: _actions,
    models.Button: _button,
    models.Select: _select,
    models.Checkbox: _checkbox,
    models.Input: _input,
    models.NumberInput: _number,
    models.DateInput: _date,
    models.TimeInput: _time,
    models.PasswordInput: _password,
    models.TagsInput: _tags,
    models.Slider: _Slider,
    models.Rating: _rating,
}

__all__ = ["DRAW", "CardBoxes", "CardButton", "CardCheckbox", "CardSelect", "Stars"]
