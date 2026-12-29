"""The check of a card that was written as JSON, and the reference of the widgets."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Annotated, Any, Literal, get_args

from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError
from pydantic import Field as PydanticField

from ag_ui_kit.models.base import Model
from ag_ui_kit.models.card import WIDGETS, Card, CardWidget, UnknownWidget, walk


class CardError(Model):
    """One mistake in a card."""

    path: str = PydanticField(description="Place in the card, such as widgets.1.rows")
    expected: str = PydanticField(description="What the place takes")
    given: JsonValue = PydanticField(description="What the card holds there")


class CardCheck(Model):
    """The result of `validate_card`."""

    valid: bool = PydanticField(description="Whether the card has no mistake")
    errors: list[CardError] = PydanticField(
        default_factory=list, description="The mistakes, in the order of the card"
    )


class WidgetField(Model):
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


class WidgetPart(Model):
    """What a field of a widget holds, such as an `Option`, as the reference shows it."""

    class_name: str = PydanticField(description="Name of the Python class")
    description: str = PydanticField(description="What the part is")
    fields: list[WidgetField] = PydanticField(description="The fields of the part")


class WidgetInfo(Model):
    """One widget, as the reference shows it."""

    name: str = PydanticField(description="The widget's `type` in a card")
    class_name: str = PydanticField(description="Name of the Python class")
    description: str = PydanticField(description="What the widget is for")
    fields: list[WidgetField] = PydanticField(description="The fields, without `type`")
    parts: list[WidgetPart] = PydanticField(
        default_factory=list,
        description="The parts that its fields hold, such as an `Option`",
    )


class WidgetExample(Model):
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
    if isinstance(data, dict) and data.get("type") == "collapsible":
        # It has a list of widgets, as a card does
        single = True
    adapter: TypeAdapter[Any] = TypeAdapter(CardWidget if single else Card)
    try:
        read = adapter.validate_python(data)
        if single:
            Card(widgets=[read])
    except ValidationError as error:
        return CardCheck(
            valid=False,
            errors=[
                CardError(
                    path=_error_path(details["loc"], data, single=single),
                    expected=details["msg"].removeprefix("Value error, "),
                    given=_as_json(details["input"]),
                )
                for details in error.errors(include_url=False)
            ],
        )
    unknown = [
        place
        for place in walk([read] if single else read.widgets)
        # A name with a point belongs to an application, which this check does not know
        if isinstance(place.widget, UnknownWidget) and "." not in place.widget.type
    ]
    errors = [
        CardError(
            path=_error_path((*place.path, "type"), data, single=single),
            expected=f"one of the widgets {', '.join(_names())}",
            given=place.widget.type,
        )
        for place in unknown
    ]
    return CardCheck(valid=not errors, errors=errors)


def list_widgets() -> list[WidgetInfo]:
    """Describe the widgets.

    Returns:
        For each widget its name, what it is for, and its fields with type, default and
        allowed values. The fields of what a field holds, such as an option, follow.
    """
    return [widget_info(widget) for widget in WIDGETS]


def widget_example(name: str) -> WidgetExample:
    """Show one widget as JSON and as the Python code that builds it.

    Args:
        name: The widget's `type`, such as `table`.

    Returns:
        The example.

    Raises:
        ValueError: No widget has that name.
    """
    classes = _names()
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


def _names() -> dict[str, type[BaseModel]]:
    """Return each widget class under the `type` that names it in a card."""
    return {str(widget.model_fields["type"].default): widget for widget in WIDGETS}


def widget_info(widget: type[BaseModel]) -> WidgetInfo:
    """Describe one widget class, also one of the application.

    Args:
        widget: The class.

    Returns:
        Its name, what it is for, its fields and the parts that they hold.
    """
    return WidgetInfo(
        name=str(widget.model_fields["type"].default),
        class_name=widget.__name__,
        description=_words(widget),
        fields=_fields(widget),
        parts=[
            WidgetPart(
                class_name=part.__name__, description=_words(part), fields=_fields(part)
            )
            for part in _parts(widget, [])
        ],
    )


def _words(model: type[BaseModel]) -> str:
    """Return the description of a class on one line."""
    return " ".join((model.__doc__ or "").split())


def _fields(model: type[BaseModel]) -> list[WidgetField]:
    """Describe the fields of a class."""
    found = []
    for name, field in model.model_fields.items():
        if name == "type":
            continue
        required = field.is_required()
        found.append(
            WidgetField(
                name=name,
                type=_type_name(field.annotation),
                required=required,
                default=None
                if required
                else field.get_default(call_default_factory=True),
                allowed=_allowed(field.annotation),
                description=field.description or "",
            )
        )
    return found


def _allowed(annotation: Any) -> list[str]:
    """List the only values that a field takes, also when it may be left empty."""
    origin, args = getattr(annotation, "__origin__", None), get_args(annotation)
    if origin is Literal:
        return [str(value) for value in args]
    if origin in (list, dict):
        return []
    return [value for arg in args if arg is not type(None) for value in _allowed(arg)]


def _parts(
    model: type[BaseModel], seen: list[type[BaseModel]]
) -> list[type[BaseModel]]:
    """Find the classes that the fields of a widget hold, which are no widgets."""
    for field in model.model_fields.values():
        for held in _models_in(field.annotation):
            if held not in WIDGETS and held not in seen:
                seen.append(held)
                _parts(held, seen)
    return seen


def _models_in(annotation: Any) -> list[type[BaseModel]]:
    """Find the classes that a type names. A list of any widgets has none of its own."""
    if isinstance(annotation, type) and not get_args(annotation):
        return [annotation] if issubclass(annotation, BaseModel) else []
    if _is_any_widget(annotation):
        return []
    return [held for arg in get_args(annotation) for held in _models_in(arg)]


def _is_any_widget(annotation: Any) -> bool:
    """Tell whether a type stands for every widget, which the reference does not repeat."""
    return any(
        arg is UnknownWidget or UnknownWidget in get_args(arg)
        for arg in get_args(annotation)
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
    if _is_any_widget(annotation):
        return "Widget"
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
    if isinstance(value, list) and _holds_a_model(value):
        lines = "".join(f"{pad}{_as_code(item, indent + 1)},\n" for item in value)
        return f"[\n{lines}{end}]"
    if isinstance(value, str) and "'" not in value and '"' not in value:
        return '"' + repr(value)[1:-1] + '"'
    if isinstance(value, list):
        return "[" + ", ".join(_as_code(item) for item in value) + "]"
    return repr(value)


def _holds_a_model(value: Any) -> bool:
    """Tell whether a list, or a list inside it, holds a model."""
    if isinstance(value, list):
        return any(_holds_a_model(item) for item in value)
    return isinstance(value, BaseModel)


def _error_path(
    location: Sequence[int | str], data: Any = None, *, single: bool = False
) -> str:
    """Write the place of a mistake without the names that Pydantic adds to it.

    Pydantic puts the type of a widget into the place. A field can have the same name, such
    as `text`, so the card itself tells which of the two a name is.
    """
    parts: list[str] = []
    places = list(location)
    if single and places[:2] == ["widgets", 0]:
        places = places[2:]
    here, is_typed = data, False
    for part in places:
        if isinstance(part, str) and part.startswith("("):
            continue
        name = here.get("type") if isinstance(here, Mapping) else None
        if part == name and not is_typed:
            is_typed = True
            continue
        parts.append(str(part))
        here, is_typed = _inside(here, part), False
    return ".".join(parts) or "(the card)"


def _inside(value: Any, part: int | str) -> Any:
    """Return what a card holds at a name or a number, or None."""
    try:
        return value[part]
    except (LookupError, TypeError):
        return None


def _as_json(value: Any) -> Any:
    """Return a value as JSON holds it, or its text when JSON has no form for it."""
    try:
        return TypeAdapter(JsonValue).validate_python(value)
    except ValidationError:
        return str(value)
