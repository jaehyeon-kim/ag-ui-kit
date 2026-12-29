"""The widgets the user acts on: buttons, lists and boxes."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any, ClassVar, Literal, Self

from pydantic import Field as PydanticField
from pydantic import JsonValue, field_validator, model_validator

from ag_ui_kit.models.base import MOST_NUMBER, Group, Model, Number, as_time


class Option(Model):
    """One choice of a `Select` widget."""

    label: str = PydanticField(description="Text the user sees")
    value: str = PydanticField(description="Value the agent or the handler receives")
    text: str | None = PydanticField(
        default=None, description="A smaller line that explains the option"
    )


class Button(Model):
    """A button that starts an action."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "button",
        "id": "refund",
        "label": "Refund the order",
        "style": "primary",
        "value": "Refund order 1042",
    }

    type: Literal["button"] = "button"
    id: str = PydanticField(
        min_length=1, description="Name of the button, unique in its card"
    )
    label: str = PydanticField(description="Text on the button")
    style: Literal["default", "primary", "danger"] = PydanticField(
        default="default", description="Weight of the button"
    )
    value: JsonValue = PydanticField(
        default=None,
        description="What a click carries. Without a handler for the button, it is sent as "
        "the user's message, or the label when there is no value",
    )
    checks: bool = PydanticField(
        default=True,
        description="Whether a click sends nothing while a box of the card lacks its "
        "answer or has a wrong one. Turn it off for a button such as Cancel",
    )


@dataclass(frozen=True)
class Problem:
    """Why the answer of a box cannot be sent."""

    kind: Literal["missing", "invalid", "low", "high", "early", "late", "step", "order"]
    """What is wrong. `low` and `high` are of a number, `early` and `late` of a date or a
    time, and `order` of a range that ends before it starts."""
    limit: str = ""
    """The limit or the step that the answer breaks."""


class Box(Model):
    """What every widget shares that the user fills in: its name and its label.

    Each kind says what type its answer has, so a channel reads all of them alike.
    """

    id: str = PydanticField(
        min_length=1, description="Name of the box, unique in its card"
    )
    label: str = PydanticField(description="Label of the box")
    help: str | None = PydanticField(
        default=None, description="A smaller line below the box that explains it"
    )
    required: bool = PydanticField(
        default=False,
        description="Whether a button sends nothing while the box has no answer",
    )

    def answer(self, given: Any) -> JsonValue:
        """Return what the user gave in the type that a button sends.

        Args:
            given: What the control of a channel holds: a text, a number, a truth value, the
                value of the option that was picked, or a list of such values.

        Returns:
            The answer.
        """
        raise NotImplementedError

    def problem(self, given: Any) -> Problem | None:
        """Tell why a button cannot send what the user gave.

        Args:
            given: What the control of a channel holds, as `answer` takes it.

        Returns:
            The first thing that is wrong, or None.
        """
        answer = self.answer(given)
        if answer is None and _is_written(given):
            return Problem("invalid")
        if answer in (None, "", [], False) and not _is_number(answer):
            return Problem("missing") if self.required else None
        if isinstance(answer, str) and not answer.strip():
            return Problem("missing") if self.required else None
        return self._limit_broken(answer)

    def _limit_broken(self, answer: Any) -> Problem | None:
        """Compare an answer with the limits of the box, which most kinds do not have."""
        return None


class Select(Box):
    """A list from which the user picks one option, or several."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "select",
        "id": "reason",
        "label": "Reason",
        "options": [
            {"label": "Damaged", "value": "damaged"},
            {"label": "Too late", "value": "late"},
        ],
        "value": "damaged",
    }

    type: Literal["select"] = "select"
    options: list[Option] = PydanticField(
        min_length=1, description="The options, in order"
    )
    value: str | list[str] | None = PydanticField(
        default=None,
        description="Value of the option picked at first, or a list of values with "
        "`multiple`",
    )
    multiple: bool = PydanticField(
        default=False,
        description="Whether the user may pick several options, or none. The answer is "
        "then a list of values",
    )
    look: Literal["menu", "list"] | None = PydanticField(
        default=None,
        description="Whether the options stand in a menu that opens, or in a list below "
        "each other. Without it, a menu for one option and a list for several",
    )
    search: bool = PydanticField(
        default=False,
        description="Whether the user can type to find an option, for a long list",
    )

    @property
    def is_menu(self) -> bool:
        """Whether the options stand in a menu, by `look` or by what fits `multiple`."""
        return not self.multiple if self.look is None else self.look == "menu"

    @model_validator(mode="after")
    def _value_names_the_options(self) -> Self:
        """Check that a choice names one option, and that the first choice is one of them."""
        values = [option.value for option in self.options]
        if len(set(values)) < len(values):
            twice = next(value for value in values if values.count(value) > 1)
            raise ValueError(f"two options have the value {twice!r}")
        if self.multiple:
            if isinstance(self.value, str):
                raise ValueError(
                    "a select with `multiple` takes a list of values, such as "
                    f"[{self.value!r}]"
                )
            first = self.value or []
        elif isinstance(self.value, list):
            raise ValueError("a select takes a list of values only with `multiple`")
        else:
            first = [] if self.value is None else [self.value]
        for value in first:
            if value not in values:
                raise ValueError(
                    f"value {value!r} is none of the options {', '.join(values)}"
                )
        if self.multiple:
            # In the order of the options, as the channels read the check boxes
            self.value = [value for value in values if value in first]
        return self

    def answer(self, given: Any) -> JsonValue:
        """Return the value of the option, or a list of values with `multiple`.

        Args:
            given: The value or the values that the user picked.

        Returns:
            The answer, None when nothing is picked from a list for one option.
        """
        return list(given or []) if self.multiple else given


class Checkbox(Box):
    """One box to tick, such as a consent, or a switch."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "checkbox",
        "id": "notify",
        "label": "Tell the customer",
        "text": "Ann Lee gets a mail with the new day of the delivery.",
        "value": True,
    }

    type: Literal["checkbox"] = "checkbox"
    text: str | None = PydanticField(
        default=None, description="What the user agrees to, below the label"
    )
    value: bool = PydanticField(
        default=False, description="Whether the box is ticked at first"
    )
    look: Literal["box", "switch"] = PydanticField(
        default="box", description="Whether it is drawn as a box or as a switch"
    )

    def answer(self, given: Any) -> JsonValue:
        """Return whether the box is ticked.

        Args:
            given: The state of the box.

        Returns:
            True or False. With `required`, only True can be sent.
        """
        return bool(given)


class Input(Box):
    """A box in which the user types text."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "input",
        "id": "note",
        "label": "Note to the customer",
        "placeholder": "Sorry for the delay",
        "multiline": True,
    }

    type: Literal["input"] = "input"
    value: str = PydanticField(default="", description="Text in the box at first")
    placeholder: str = PydanticField(
        default="", description="Grey text shown while the box is empty"
    )
    multiline: bool = PydanticField(
        default=False, description="Whether the box takes several lines"
    )

    def answer(self, given: Any) -> JsonValue:
        """Return the text.

        Args:
            given: The text in the box.

        Returns:
            The text, empty for an empty box.
        """
        return given or ""


class NumberInput(Box):
    """A box that takes a number."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "number_input",
        "id": "parcels",
        "label": "Number of parcels",
        "value": 2,
    }

    type: Literal["number_input"] = "number_input"
    value: Number | None = PydanticField(
        default=None, description="Number in the box at first"
    )
    min: Number | None = PydanticField(
        default=None, description="The lowest number the box takes"
    )
    max: Number | None = PydanticField(
        default=None, description="The highest number the box takes"
    )
    step: Number | None = PydanticField(
        default=None,
        gt=0,
        description="Distance between two numbers that the box takes, such as 0.5, "
        "counted from `min` or 0. Without it, any number",
    )
    unit: str | None = PydanticField(
        default=None, description="Unit of the number, such as kg"
    )

    @model_validator(mode="after")
    def _limits_are_in_order(self) -> Self:
        """Check the limits, because no number could be given between them."""
        _check_order(self.min, self.max)
        return self

    def answer(self, given: Any) -> JsonValue:
        """Return the number that the text writes.

        Args:
            given: The text in the box, or a number.

        Returns:
            The number, None for an empty box and for a text that is no number.
        """
        return _read_number(given)

    def _limit_broken(self, answer: Any) -> Problem | None:
        """Compare the number with the limits and the step."""
        return _number_problem(answer, self.min, self.max, self.step)


class DateInput(Box):
    """A box that takes a date, or a date with its time."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "date_input",
        "id": "delivery",
        "label": "Day of the delivery",
        "value": "2026-12-30",
    }

    type: Literal["date_input"] = "date_input"
    value: str | list[str] | None = PydanticField(
        default=None,
        description="Date in the box at first, such as 2026-12-30, or 2026-12-30T14:30 "
        "with `time`. With `range`, a list of the first and the last one",
    )
    time: bool = PydanticField(
        default=False, description="Whether the box takes the time of the day too"
    )
    min: str | None = PydanticField(
        default=None, description="The earliest date, in the form of `value`"
    )
    max: str | None = PydanticField(
        default=None, description="The latest date, in the form of `value`"
    )
    range: bool = PydanticField(
        default=False,
        description="Whether the user gives a first and a last date. The answer is then "
        "a list of both",
    )

    @model_validator(mode="after")
    def _value_is_a_date(self) -> Self:
        """Check the first date, because a channel would show an empty box for another text."""
        self.min, self.max = self._checked(self.min), self._checked(self.max)
        _check_order(self.min, self.max)
        if self.value is None:
            return self
        if not self.range:
            if isinstance(self.value, list):
                raise ValueError("a date takes a list only with `range`")
            self.value = self._checked(self.value)
        elif isinstance(self.value, str) or len(self.value) != 2:
            raise ValueError("a date with `range` takes a list of two dates")
        else:
            # Neither is None, so neither becomes None
            self.value = [self._checked(one) or "" for one in self.value]
            if self.value[0] > self.value[1]:
                raise ValueError("the range ends before it starts")
        return self

    def _checked(self, text: str | None) -> str | None:
        """Return a date of the card in the form of an answer."""
        read = None if text is None else self._read(text)
        if text is not None and read is None:
            example = "2026-12-30T14:30" if self.time else "2026-12-30"
            raise ValueError(f"expected a date such as {example}")
        return read

    def _read(self, given: Any) -> str | None:
        """Return one date as ISO 8601 writes it, or None."""
        text = str(given or "").strip()
        try:
            if not self.time:
                return date.fromisoformat(text).isoformat()
            day, _, clock = text.replace(" ", "T", 1).partition("T")
            return f"{date.fromisoformat(day).isoformat()}T{as_time(clock)}"
        except ValueError:
            return None

    def answer(self, given: Any) -> JsonValue:
        """Return the date as ISO 8601 writes it.

        Args:
            given: The text in the box. With `range`, a list of both texts.

        Returns:
            The date, such as 2026-12-30, or 2026-12-30T14:30 with `time`. With `range`, a
            list of two dates. None for an empty box and for a text that is no date.
        """
        if not self.range:
            return self._read(given)
        read = [self._read(one) for one in _both(given)]
        return None if None in read else list[JsonValue](read)

    def problem(self, given: Any) -> Problem | None:
        """Tell why a button cannot send what the user gave.

        Args:
            given: What the control of a channel holds, as `answer` takes it.

        Returns:
            The first thing that is wrong, or None. Half of a range is missing its other
            half.
        """
        if self.range:
            written = [_is_written(one) for one in _both(given)]
            wrong = [
                has_text and self._read(one) is None
                for has_text, one in zip(written, _both(given), strict=True)
            ]
            if any(written) and not all(written) and not any(wrong):
                return Problem("missing")
        return super().problem(given)

    def _limit_broken(self, answer: Any) -> Problem | None:
        """Compare the date, or both ends of a range, with the limits."""
        dates = answer if isinstance(answer, list) else [answer]
        if dates[0] > dates[-1]:
            return Problem("order")
        for one in dates:
            if problem := _time_problem(one, self.min, self.max):
                return problem
        return None


class TimeInput(Box):
    """A box that takes a time of the day."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "time_input",
        "id": "pickup",
        "label": "Time of the pickup",
        "value": "14:30",
    }

    type: Literal["time_input"] = "time_input"
    value: str | None = PydanticField(
        default=None, description="Time in the box at first, such as 14:30"
    )
    min: str | None = PydanticField(
        default=None, description="The earliest time, such as 08:00"
    )
    max: str | None = PydanticField(
        default=None, description="The latest time, such as 18:00"
    )

    @field_validator("value", "min", "max")
    @classmethod
    def _value_is_a_time(cls, value: str | None) -> str | None:
        """Check a time, because a channel would show an empty box for another text."""
        try:
            return None if value is None else as_time(value)
        except ValueError:
            raise ValueError("expected a time such as 14:30") from None

    @model_validator(mode="after")
    def _limits_are_in_order(self) -> Self:
        """Check the limits, because no time could be given between them."""
        _check_order(self.min, self.max)
        return self

    def answer(self, given: Any) -> JsonValue:
        """Return the time with its hours and minutes.

        Args:
            given: The text in the box.

        Returns:
            The time, such as 14:30. None for an empty box and for a text that is no time.
        """
        try:
            return as_time(str(given or "").strip())
        except ValueError:
            return None

    def _limit_broken(self, answer: Any) -> Problem | None:
        """Compare the time with the limits."""
        return _time_problem(answer, self.min, self.max)


class PasswordInput(Box):
    """A box whose text is hidden. The chat neither keeps the text nor shows it again.

    It has no `value`, because a password never stands in a card.
    """

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "password_input",
        "id": "code",
        "label": "Code of the voucher",
        "placeholder": "8 letters",
    }

    type: Literal["password_input"] = "password_input"
    placeholder: str = PydanticField(
        default="", description="Grey text shown while the box is empty"
    )

    def answer(self, given: Any) -> JsonValue:
        """Return the text.

        Args:
            given: The text in the box.

        Returns:
            The text, empty for an empty box.
        """
        return given or ""


class TagsInput(Box):
    """A box that takes several words, such as the tags of an order."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "tags_input",
        "id": "tags",
        "label": "Tags of the order",
        "value": ["fragile", "gift"],
        "placeholder": "Add a tag",
    }

    type: Literal["tags_input"] = "tags_input"
    value: list[str] = PydanticField(
        default_factory=list, description="The words in the box at first"
    )
    placeholder: str = PydanticField(
        default="", description="Grey text shown while the box is empty"
    )

    def answer(self, given: Any) -> JsonValue:
        """Return the words.

        Args:
            given: The words as a list, or as a text with a comma between two of them.

        Returns:
            Each word once, in order.
        """
        words = given.split(",") if isinstance(given, str) else given or []
        # A dictionary keeps the order, which a set does not
        return list(dict.fromkeys(word.strip() for word in words if word.strip()))


class Slider(Box):
    """A number, or a range of numbers, that the user sets by moving a handle."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "slider",
        "id": "packers",
        "label": "Packers at work",
        "min": 1,
        "max": 12,
        "value": 3,
    }

    type: Literal["slider"] = "slider"
    min: Number = PydanticField(default=0, description="Number at the start")
    max: Number = PydanticField(default=100, description="Number at the end")
    step: Number = PydanticField(
        default=1, gt=0, description="Distance between two numbers, such as 0.5"
    )
    value: Number | list[Number] | None = PydanticField(
        default=None,
        description="Number at first, or a list of the first and the last one with "
        "`range`. Without it, there is no answer until the user moves the handle",
    )
    unit: str | None = PydanticField(
        default=None, description="Unit of the number, such as kg"
    )
    range: bool = PydanticField(
        default=False,
        description="Whether the user sets a start and an end. The answer is then a list "
        "of both",
    )

    @model_validator(mode="after")
    def _value_has_a_place(self) -> Self:
        """Check the first number, because the handle cannot stand outside."""
        if self.min >= self.max:
            raise ValueError(f"min is {self.min}, and max has to be above it")
        if self.value is None:
            return self
        numbers = self.value if isinstance(self.value, list) else [self.value]
        if self.range and (not isinstance(self.value, list) or len(numbers) != 2):
            raise ValueError("a slider with `range` takes a list of two numbers")
        if not self.range and isinstance(self.value, list):
            raise ValueError("a slider takes a list only with `range`")
        if numbers[0] > numbers[-1]:
            raise ValueError("the range ends before it starts")
        for number in numbers:
            if not self.min <= number <= self.max:
                raise ValueError(
                    f"value {number} is not between {self.min} and {self.max}"
                )
        return self

    def answer(self, given: Any) -> JsonValue:
        """Return the number, or both ends with `range`.

        Args:
            given: A number or its text. With `range`, a list of two of them.

        Returns:
            The answer, None before the user has set one.
        """
        if not self.range:
            return _read_number(given)
        read = [_read_number(one) for one in _both(given)]
        return None if None in read else list[JsonValue](read)

    def problem(self, given: Any) -> Problem | None:
        """Tell why a button cannot send what the user gave.

        Args:
            given: What the control of a channel holds, as `answer` takes it.

        Returns:
            The first thing that is wrong, or None. Half of a range is missing its other
            half.
        """
        if self.range:
            ends = _both(given)
            written = [_is_written(one) for one in ends]
            wrong = [
                has_text and _read_number(one) is None
                for has_text, one in zip(written, ends, strict=True)
            ]
            if any(written) and not all(written) and not any(wrong):
                return Problem("missing")
        return super().problem(given)

    def _limit_broken(self, answer: Any) -> Problem | None:
        """Compare the number, or both ends of a range, with the limits and the step."""
        numbers = answer if isinstance(answer, list) else [answer]
        if numbers[0] > numbers[-1]:
            return Problem("order")
        for number in numbers:
            # The end can be reached even where no step leads to it
            step = None if number == self.max else self.step
            if problem := _number_problem(number, self.min, self.max, step):
                return problem
        return None


class Rating(Box):
    """A row of stars that the user gives."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "rating",
        "id": "stars",
        "label": "How was the delivery?",
    }

    type: Literal["rating"] = "rating"
    max: int = PydanticField(default=5, ge=1, le=10, description="The number of stars")
    value: int | None = PydanticField(
        default=None, ge=1, description="Stars given at first"
    )

    @model_validator(mode="after")
    def _value_has_a_star(self) -> Self:
        """Check the first answer, because there is no star for a higher one."""
        if self.value is not None and self.value > self.max:
            raise ValueError(f"value {self.value} is above max, which is {self.max}")
        return self

    def answer(self, given: Any) -> JsonValue:
        """Return the number of stars.

        Args:
            given: The number.

        Returns:
            The number, None without a star.
        """
        return int(given) if given else None


Action = Annotated[
    Button
    | Select
    | Input
    | NumberInput
    | DateInput
    | TimeInput
    | PasswordInput
    | TagsInput
    | Checkbox
    | Slider
    | Rating,
    PydanticField(discriminator="type"),
]
"""A widget the user acts on."""


class Actions(Group):
    """Buttons, lists and boxes side by side.

    A click on a button carries the answers of every list and box of the same card.
    """

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "actions",
        "items": [
            {
                "type": "button",
                "id": "refund",
                "label": "Refund",
                "style": "primary",
            },
            {"type": "button", "id": "keep", "label": "Keep the order"},
        ],
    }

    # What it holds can hold nothing itself
    is_level: ClassVar[bool] = False

    type: Literal["actions"] = "actions"
    items: list[Action] = PydanticField(
        min_length=1, description="The buttons, lists and boxes, in order"
    )

    def groups(self) -> list[tuple[tuple[str | int, ...], Sequence[Any]]]:
        """List the buttons, lists and boxes.

        Returns:
            One place with its widgets.
        """
        return [(("items",), self.items)]


def _is_written(given: Any) -> bool:
    """Tell whether a control holds anything that the user gave."""
    if isinstance(given, list | tuple):
        return any(_is_written(one) for one in given)
    return given is not None and bool(str(given).strip())


def _is_number(value: Any) -> bool:
    """Tell a zero from an answer that is missing."""
    return isinstance(value, int | float) and not isinstance(value, bool)


def _both(given: Any) -> tuple[Any, Any]:
    """Return the start and the end that a control holds."""
    ends = list(given) if isinstance(given, list | tuple) else []
    start, end = (*ends, None, None)[:2]
    return start, end


def _read_number(given: Any) -> int | float | None:
    """Return the number that a text writes, or None."""
    text = "" if given is None else str(given).strip()
    number: int | float
    try:
        number = int(text)
    except ValueError:
        try:
            number = float(text)
        except ValueError:
            return None
    # JSON has no form for an endless number, and a card takes none above the limit
    return number if -MOST_NUMBER < number < MOST_NUMBER else None


def _check_order(least: Any, most: Any) -> None:
    """Refuse limits between which nothing lies."""
    if least is not None and most is not None and least > most:
        raise ValueError(f"min is {least}, which is above max, {most}")


def _number_problem(
    number: float,
    least: float | None,
    most: float | None,
    step: float | None,
) -> Problem | None:
    """Compare a number with its limits and its step."""
    if least is not None and number < least:
        return Problem("low", str(least))
    if most is not None and number > most:
        return Problem("high", str(most))
    if step is not None:
        steps = (number - (least or 0)) / step
        # 0.3 is not three times 0.1 for a computer, and every number fits a step near zero
        if math.isfinite(steps) and abs(steps - round(steps)) > 1e-6:
            return Problem("step", str(step))
    return None


def _time_problem(text: str, first: str | None, last: str | None) -> Problem | None:
    """Compare a date or a time with its limits. ISO 8601 sorts as time goes."""
    if first is not None and text < first:
        return Problem("early", first)
    if last is not None and text > last:
        return Problem("late", last)
    return None
