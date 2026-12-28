"""Cards and their twelve widgets, which every channel can draw.

A card is a list of widgets. Each widget is a Pydantic model with a description of its fields
and an example. The `widgets` command, the MCP server, the agent skill and the Widgets page of
the docs read them from here.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Annotated, Any, ClassVar, Literal, Self, get_args

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic import (
    Field as PydanticField,
)

Cell = str | int | float | bool | None
"""One value of a table."""

_IMAGE_URL = re.compile(
    r"(https?://|data:image/(png|jpeg|gif|webp);base64,)\S+", re.IGNORECASE
)


class _Model(BaseModel):
    """The settings all card models share: an unknown field is an error, so a typo shows."""

    model_config = ConfigDict(extra="forbid")


class Field(_Model):
    """One label with its value, as a `Fields` widget holds them."""

    label: str = PydanticField(description="Name of the value")
    value: str = PydanticField(description="The value as text")

    @field_validator("value", mode="before")
    @classmethod
    def _value_as_text(cls, value: Any) -> Any:
        """Take a number or a truth value as its text, because a result of a tool holds them."""
        return str(value) if isinstance(value, int | float) else value


class Option(_Model):
    """One choice of a `Select` widget."""

    label: str = PydanticField(description="Text the user sees")
    value: str = PydanticField(description="Value the agent or the handler receives")


class Text(_Model):
    """A line or a paragraph of plain text."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "text",
        "text": "Order 1042 is two days late.",
        "style": "warning",
    }

    type: Literal["text"] = "text"
    text: str = PydanticField(description="The text, shown exactly as written")
    style: Literal["normal", "muted", "success", "warning", "danger"] = PydanticField(
        default="normal", description="Colour of the text by its meaning"
    )


class Markdown(_Model):
    """Text with Markdown formatting, such as lists, links and code."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "markdown",
        "text": "**2 orders** are late:\n\n- 1042\n- 1051",
    }

    type: Literal["markdown"] = "markdown"
    text: str = PydanticField(description="The Markdown source; HTML in it is not run")


class Header(_Model):
    """The title of a card, with an optional line below it."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "header",
        "text": "Late orders",
        "subtitle": "2 of 14 orders",
    }

    type: Literal["header"] = "header"
    text: str = PydanticField(description="The title")
    subtitle: str | None = PydanticField(
        default=None, description="A smaller line below the title"
    )


class Section(_Model):
    """A titled paragraph inside a card."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "section",
        "title": "Bottleneck",
        "text": "Orders wait longest for a packer.",
    }

    type: Literal["section"] = "section"
    title: str = PydanticField(description="Title of the section")
    text: str = PydanticField(
        default="", description="Plain text of the section, below its title"
    )


class Fields(_Model):
    """Labels with their values, such as the details of one order."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "fields",
        "fields": [
            {"label": "Order", "value": "1042"},
            {"label": "Customer", "value": "Ann Lee"},
        ],
    }

    type: Literal["fields"] = "fields"
    fields: list[Field] = PydanticField(description="The labels and values, in order")

    @classmethod
    def from_mapping(
        cls, values: Mapping[str, Any], *, labels: Mapping[str, str] | None = None
    ) -> Self:
        """Build the widget from a dictionary, such as one record of a tool's result.

        Args:
            values: The values by key.
            labels: The keys to show, in order, with the label of each. Without it, every
                key is shown under its own name.

        Returns:
            One field for each key shown. A key that `values` lacks shows an empty value.
        """
        shown = labels or {key: key for key in values}
        return cls(
            fields=[
                Field(label=label, value=_as_text(values.get(key)))
                for key, label in shown.items()
            ]
        )


class Image(_Model):
    """A picture from the web, or one held in the card itself."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "image",
        "url": "https://example.com/orders/1042.png",
        "alt": "Photo of the damaged parcel",
        "caption": "Parcel of order 1042",
    }

    type: Literal["image"] = "image"
    url: str = PydanticField(
        description="Address that starts with https:// or http://, or a data:image/ address "
        "with a PNG, JPEG, GIF or WebP picture in base64"
    )
    alt: str = PydanticField(
        description="What the picture shows, for a channel or a reader that cannot see it"
    )
    caption: str | None = PydanticField(
        default=None, description="A line below the picture"
    )

    @field_validator("url")
    @classmethod
    def _url_is_an_image_address(cls, url: str) -> str:
        """Refuse other kinds of address, because an agent could name a script or a local file."""
        if not _IMAGE_URL.fullmatch(url):
            raise ValueError(
                "expected an address that starts with https://, http:// or "
                "data:image/(png, jpeg, gif or webp);base64,"
            )
        return url


class Divider(_Model):
    """A line between two parts of a card."""

    EXAMPLE: ClassVar[dict[str, Any]] = {"type": "divider"}

    type: Literal["divider"] = "divider"


class Button(_Model):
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


class Select(_Model):
    """A list from which the user picks one option."""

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
    id: str = PydanticField(
        min_length=1, description="Name of the choice, unique in its card"
    )
    label: str = PydanticField(description="Label of the list")
    options: list[Option] = PydanticField(
        min_length=1, description="The options, in order"
    )
    value: str | None = PydanticField(
        default=None, description="Value of the option picked at first"
    )
    multiple: bool = PydanticField(
        default=False,
        description="Whether the user may pick several options, or none. They then stand "
        "below each other as check boxes, and a click carries a list of values",
    )
    values: list[str] = PydanticField(
        default_factory=list,
        description="Values of the options picked at first, with `multiple`",
    )

    @model_validator(mode="after")
    def _values_name_one_option(self) -> Self:
        """Check that a choice names one option, and that the first choice is one of them."""
        values = [option.value for option in self.options]
        if len(set(values)) < len(values):
            twice = next(value for value in values if values.count(value) > 1)
            raise ValueError(f"two options have the value {twice!r}")
        first = [*self.values, *([] if self.value is None else [self.value])]
        for value in first:
            if value not in values:
                raise ValueError(
                    f"value {value!r} is none of the options {', '.join(values)}"
                )
        if self.multiple and self.value is not None:
            raise ValueError("a select with `multiple` takes `values`, not `value`")
        if self.values and not self.multiple:
            raise ValueError("a select takes `values` only with `multiple`")
        return self


class Input(_Model):
    """A box in which the user types text."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "input",
        "id": "note",
        "label": "Note to the customer",
        "placeholder": "Sorry for the delay",
        "multiline": True,
    }

    type: Literal["input"] = "input"
    id: str = PydanticField(
        min_length=1, description="Name of the box, unique in its card"
    )
    label: str = PydanticField(description="Label of the box")
    value: str = PydanticField(default="", description="Text in the box at first")
    placeholder: str = PydanticField(
        default="", description="Grey text shown while the box is empty"
    )
    multiline: bool = PydanticField(
        default=False, description="Whether the box takes several lines"
    )
    kind: Literal["text", "number", "date", "time", "datetime", "password"] = (
        PydanticField(
            default="text",
            description="What the box takes. A browser then shows its own control, such as "
            "a calendar, and the value stays a text, such as 2026-12-29 or 14:30",
        )
    )

    @model_validator(mode="after")
    def _lines_hold_text(self) -> Self:
        """Check that a box with several lines takes plain text."""
        if self.multiline and self.kind != "text":
            raise ValueError(f"a box for a {self.kind} has one line")
        return self


Action = Annotated[Button | Select | Input, PydanticField(discriminator="type")]
"""A widget the user acts on."""


class Actions(_Model):
    """Buttons, lists and boxes side by side.

    A click on a button carries the values of every list and box of the same card.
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

    type: Literal["actions"] = "actions"
    items: list[Action] = PydanticField(
        min_length=1, description="The buttons, selects and inputs, in order"
    )


class Table(_Model):
    """Rows of values under named columns."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "table",
        "columns": ["Order", "Customer", "Days late"],
        "rows": [[1042, "Ann Lee", 2], [1051, "Bo Chen", 1]],
        "caption": "Orders past their date",
    }

    type: Literal["table"] = "table"
    columns: list[str] = PydanticField(
        min_length=1, description="Names of the columns, in order"
    )
    rows: list[list[Cell]] = PydanticField(
        description="The rows, each with one value for each column"
    )
    caption: str | None = PydanticField(
        default=None, description="A line that says what the table holds"
    )
    badges: dict[str, Literal["muted", "success", "warning", "danger"]] = PydanticField(
        default_factory=dict,
        description="Texts of cells to show as a badge, such as a status, each with the "
        "meaning of its colour: muted, success, warning or danger",
    )
    chart: Literal["bar", "line", "pie"] | None = PydanticField(
        default=None,
        description="Kind of chart to draw from the rows: the first column names each "
        "point, and each column of numbers is a series. A pie shows the first of them. A "
        "channel without charts, such as the terminal, shows the rows",
    )

    @model_validator(mode="after")
    def _rows_match_the_columns(self) -> Self:
        """Check the length of each row, so a missing value is not shown under a wrong name."""
        for number, row in enumerate(self.rows):
            if len(row) != len(self.columns):
                raise ValueError(
                    f"row {number} has {len(row)} values for {len(self.columns)} columns"
                )
        return self

    @classmethod
    def from_records(
        cls,
        records: Iterable[Mapping[str, Any]],
        *,
        columns: Mapping[str, str] | None = None,
        caption: str | None = None,
        badges: Mapping[str, Literal["muted", "success", "warning", "danger"]]
        | None = None,
    ) -> Self:
        """Build the table from a list of dictionaries, such as a tool's result.

        Args:
            records: One dictionary for each row.
            columns: The keys to show, in order, with the name of each column. Without it,
                every key of the first record is shown under its own name.
            caption: A line that says what the table holds.
            badges: Texts of cells to show as a badge, each with the meaning of its colour.

        Returns:
            The table. A key that a record lacks gives an empty value, and a value that is
            not text, a number or a truth value is shown as its text.

        Raises:
            ValueError: `columns` is missing and there is no record to read the names from.
        """
        rows = list(records)
        shown = columns or ({key: key for key in rows[0]} if rows else {})
        if not shown:
            raise ValueError(
                "a table from no records needs `columns`, which name its columns"
            )
        return cls(
            columns=list(shown.values()),
            rows=[[_as_cell(row.get(key)) for key in shown] for row in rows],
            caption=caption,
            badges=dict(badges or {}),
        )

    def is_numeric(self, column: int) -> bool:
        """Tell whether a channel aligns a column at the right, so that numbers compare.

        Args:
            column: Position of the column, from 0.

        Returns:
            True when each value of the column is a number or empty, and one is a number.
            The first column names the row, so it is never one of them.
        """
        values = [row[column] for row in self.rows if row[column] is not None]
        return (
            column > 0
            and bool(values)
            and all(
                isinstance(value, int | float) and not isinstance(value, bool)
                for value in values
            )
        )


Widget = Annotated[
    Text
    | Markdown
    | Header
    | Section
    | Fields
    | Image
    | Divider
    | Actions
    | Button
    | Select
    | Input
    | Table,
    PydanticField(discriminator="type"),
]
"""One of the twelve widgets."""

WIDGETS: tuple[type[BaseModel], ...] = get_args(get_args(Widget)[0])
"""The twelve widget classes, in the order of the reference."""


class Card(_Model):
    """A list of widgets that a channel draws as one block.

    Example:
        ```python
        Card(widgets=[Header(text="Late orders"), Table(columns=["Order"], rows=[[1042]])])
        ```
    """

    widgets: list[Widget] = PydanticField(description="The widgets, from top to bottom")

    @model_validator(mode="after")
    def _ids_are_unique(self) -> Self:
        """Check the ids, because a click names its button by id alone."""
        seen: set[str] = set()
        for widget in self.actions():
            if widget.id in seen:
                raise ValueError(f"two widgets have the id {widget.id!r}")
            seen.add(widget.id)
        return self

    def actions(self) -> list[Button | Select | Input]:
        """List every widget the user acts on, wherever it stands in the card.

        Returns:
            The buttons, selects and inputs, from top to bottom.
        """
        found: list[Button | Select | Input] = []
        for widget in self.widgets:
            if isinstance(widget, Actions):
                found.extend(widget.items)
            elif isinstance(widget, Button | Select | Input):
                found.append(widget)
        return found


class CardError(_Model):
    """One mistake in a card."""

    path: str = PydanticField(description="Place in the card, such as widgets.1.rows")
    expected: str = PydanticField(description="What the place takes")
    given: JsonValue = PydanticField(description="What the card holds there")


class CardCheck(_Model):
    """The result of `validate_card`."""

    valid: bool = PydanticField(description="Whether the card has no mistake")
    errors: list[CardError] = PydanticField(
        default_factory=list, description="The mistakes, in the order of the card"
    )


class WidgetField(_Model):
    """One field of a widget, as the reference shows it."""

    name: str = PydanticField(description="Name of the field")
    type: str = PydanticField(description="Type of the value, as Python writes it")
    required: bool = PydanticField(description="Whether the widget needs the field")
    default: JsonValue = PydanticField(
        default=None, description="Value of a field that is left out"
    )
    allowed: list[str] = PydanticField(
        default_factory=list, description="The only values the field takes, if limited"
    )
    description: str = PydanticField(description="What the field is for")


class WidgetInfo(_Model):
    """One widget, as the reference shows it."""

    name: str = PydanticField(description="The widget's `type` in a card")
    class_name: str = PydanticField(description="Name of the Python class")
    description: str = PydanticField(description="What the widget is for")
    fields: list[WidgetField] = PydanticField(description="The fields, without `type`")


class WidgetExample(_Model):
    """A valid example of one widget."""

    name: str = PydanticField(description="The widget's `type` in a card")
    payload: dict[str, JsonValue] = PydanticField(description="The widget as JSON")
    code: str = PydanticField(description="Python code that builds the same widget")


def validate_card(data: Any) -> CardCheck:
    """Check a card, or a single widget, that was written as JSON.

    Args:
        data: The parsed JSON: an object with `widgets`, or one widget with its `type`.

    Returns:
        Whether it is valid, and each mistake with its place, what was expected and what was
        given.
    """
    single = isinstance(data, dict) and "type" in data and "widgets" not in data
    adapter: TypeAdapter[Any] = TypeAdapter(Widget if single else Card)
    try:
        adapter.validate_python(data)
    except ValidationError as error:
        return CardCheck(
            valid=False,
            errors=[
                CardError(
                    path=_error_path(details["loc"]),
                    expected=details["msg"].removeprefix("Value error, "),
                    given=_as_json(details["input"]),
                )
                for details in error.errors(include_url=False)
            ],
        )
    return CardCheck(valid=True)


def list_widgets() -> list[WidgetInfo]:
    """Describe the twelve widgets.

    Returns:
        For each widget its name, what it is for, and its fields with type, default and
        allowed values.
    """
    return [_widget_info(widget) for widget in WIDGETS]


def widget_example(name: str) -> WidgetExample:
    """Show one widget as JSON and as the Python code that builds it.

    Args:
        name: The widget's `type`, such as `table`.

    Returns:
        The example.

    Raises:
        ValueError: No widget has that name.
    """
    classes = {_widget_name(widget): widget for widget in WIDGETS}
    if name not in classes:
        raise ValueError(
            f"no widget is named {name!r}. Use one of {', '.join(classes)}"
        )
    payload: dict[str, Any] = classes[name].EXAMPLE  # type: ignore[attr-defined]
    return WidgetExample(
        name=name,
        payload=payload,
        code=_as_code(classes[name].model_validate(payload)),
    )


def _widget_name(widget: type[BaseModel]) -> str:
    """Return the `type` that names a widget class in a card."""
    return str(widget.model_fields["type"].default)


def _widget_info(widget: type[BaseModel]) -> WidgetInfo:
    """Read one widget class for the reference."""
    fields = []
    for name, field in widget.model_fields.items():
        if name == "type":
            continue
        annotation = field.annotation
        literal = getattr(annotation, "__origin__", None) is Literal
        fields.append(
            WidgetField(
                name=name,
                type="str" if literal else _type_name(annotation),
                required=field.is_required(),
                default=None if field.is_required() else field.default,
                allowed=[str(value) for value in get_args(annotation)]
                if literal
                else [],
                description=field.description or "",
            )
        )
    return WidgetInfo(
        name=_widget_name(widget),
        class_name=widget.__name__,
        description=" ".join((widget.__doc__ or "").split()),
        fields=fields,
    )


def _type_name(annotation: Any) -> str:
    """Write a type as a reader would in code, such as `list[Option]` or `str | None`."""
    if annotation is JsonValue:
        return "any JSON value"
    if isinstance(annotation, type) and not get_args(annotation):
        return annotation.__name__
    origin, args = getattr(annotation, "__origin__", None), get_args(annotation)
    if origin is Literal:
        return "str"
    if origin in (list, dict):
        return f"{origin.__name__}[{', '.join(_type_name(arg) for arg in args)}]"
    if origin is Annotated or hasattr(annotation, "__metadata__"):
        return _type_name(args[0])
    names = ["None" if arg is type(None) else _type_name(arg) for arg in args]
    return " | ".join(names)


def _as_code(value: Any, indent: int = 0) -> str:
    """Write a model as the Python call that builds it, one argument on each line."""
    pad = "    " * (indent + 1)
    end = "    " * indent
    if isinstance(value, BaseModel):
        arguments = [
            f"{name}={_as_code(getattr(value, name), indent + 1)}"
            for name in type(value).model_fields
            if name in value.model_fields_set and name != "type"
        ]
        if not arguments:
            return f"{type(value).__name__}()"
        lines = "".join(f"{pad}{argument},\n" for argument in arguments)
        return f"{type(value).__name__}(\n{lines}{end})"
    if isinstance(value, list) and any(isinstance(item, BaseModel) for item in value):
        lines = "".join(f"{pad}{_as_code(item, indent + 1)},\n" for item in value)
        return f"[\n{lines}{end}]"
    if isinstance(value, str) and "'" not in value and '"' not in value:
        return '"' + repr(value)[1:-1] + '"'
    if isinstance(value, list):
        return "[" + ", ".join(_as_code(item) for item in value) + "]"
    return repr(value)


def _error_path(location: Sequence[int | str]) -> str:
    """Write the place of a mistake without the widget names Pydantic adds to it."""
    parts: list[str] = []
    names = {_widget_name(widget) for widget in WIDGETS}
    for index, part in enumerate(location):
        after_number = index > 0 and isinstance(location[index - 1], int)
        if part in names and (index == 0 or after_number):
            continue
        parts.append(str(part))
    return ".".join(parts) or "(the card)"


def _as_json(value: Any) -> Any:
    """Return a value as JSON holds it, or its text when JSON has no form for it."""
    try:
        return TypeAdapter(JsonValue).validate_python(value)
    except ValidationError:
        return str(value)


def _as_cell(value: Any) -> Cell:
    """Return a value a table can hold."""
    if value is None or isinstance(value, str | int | float | bool):
        return value
    return _as_text(value)


def _as_text(value: Any) -> str:
    """Return the text of a value, empty for None."""
    if value is None:
        return ""
    if isinstance(value, list | tuple) and all(
        isinstance(item, str | int | float) for item in value
    ):
        return ", ".join(str(item) for item in value)
    return str(value)
