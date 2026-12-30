"""The card, the widgets it takes, and the one function that walks through it."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated, Any, ClassVar, Self, get_args

from pydantic import (
    ConfigDict,
    Discriminator,
    SerializeAsAny,
    Tag,
    ValidationError,
    ValidatorFunctionWrapHandler,
    WrapValidator,
    field_validator,
    model_validator,
)
from pydantic import Field as PydanticField
from pydantic_core import InitErrorDetails, PydanticCustomError

from ag_ui_kit.models import charts, data, forms, layout, media, text
from ag_ui_kit.models.base import Group, Model
from ag_ui_kit.models.forms import Box, Button

MOST_LEVELS = 3
"""A card, a container in it, and a container inside that one."""

Widget = Annotated[
    text.Text
    | text.Markdown
    | text.Header
    | text.Section
    | text.Fields
    | text.Alert
    | text.Badges
    | text.Code
    | charts.BarChart
    | charts.LineChart
    | charts.PieChart
    | charts.ScatterChart
    | charts.RadarChart
    | charts.GaugeChart
    | charts.HeatmapChart
    | data.Table
    | data.Metrics
    | data.Progress
    | data.Tasks
    | data.Timeline
    | data.Tree
    | data.Diagram
    | layout.Divider
    | layout.Columns
    | layout.Carousel
    | layout.Tabs
    | layout.Collapsible
    | forms.Actions
    | forms.Button
    | forms.Select
    | forms.Input
    | forms.NumberInput
    | forms.DateInput
    | forms.TimeInput
    | forms.PasswordInput
    | forms.TagsInput
    | forms.Checkbox
    | forms.Slider
    | forms.Rating
    | media.Image
    | media.Gallery
    | media.Video
    | media.Audio
    | media.Links
    | media.Map,
    PydanticField(discriminator="type"),
]
"""One of the widgets of ag-ui-kit."""

WIDGETS: tuple[type[Model], ...] = get_args(get_args(Widget)[0])
"""The widget classes, in the order of the reference: text, charts, data, layout, forms and
media."""

_NAMES = {str(widget.model_fields["type"].default): widget for widget in WIDGETS}

_CUSTOM: dict[str, type[CustomWidget]] = {}
"""The widgets of the application, by type. A class enters it when Python reads it."""


class CustomWidget(Model):
    """The base of a custom widget, which a card checks, holds and sends as any other.

    Its type holds a point, so that it is never the name of a later widget of ag-ui-kit.
    Register a function that draws it with `ComponentRegistry.widget` for each channel. A
    channel without one shows its `text`.

    Example:
        ```python
        class SeatMap(CustomWidget):
            type: Literal["shop.seat_map"] = "shop.seat_map"
            rows: list[str]

        Card(widgets=[SeatMap(rows=["A", "B"], text="Rows A and B are free")])
        ```
    """

    type: str
    text: str = PydanticField(
        default="",
        description="What the widget shows, for a channel that has no function to draw it",
    )

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        """Let cards find the class by its type.

        Args:
            kwargs: The settings of the class.

        Raises:
            TypeError: The type has no point.
        """
        super().__pydantic_init_subclass__(**kwargs)
        name = cls.model_fields["type"].default
        if not isinstance(name, str):
            # A base of the application for several widgets
            return
        if "." not in name:
            raise TypeError(
                f"the type of {cls.__name__} is {name!r}. Put the name of the application "
                f"before it, such as shop.{name}"
            )
        _CUSTOM[name] = cls


class UnknownWidget(Model):
    """A widget that this version or this application does not know, of which it shows the text."""

    # A saved card keeps the fields for a version that knows them
    model_config = ConfigDict(extra="allow")

    type: str = PydanticField(description="The type that is not known")
    text: str = PydanticField(default="", description="What a channel shows")

    @field_validator("text", mode="before")
    @classmethod
    def _text_is_a_text(cls, value: Any) -> str:
        """Leave out what is no text, because an unknown widget never fails its card."""
        return value if isinstance(value, str) else ""


def _kind(value: Any) -> str:
    """Tell which model reads a widget. The brackets keep the name out of an error's place."""
    if isinstance(value, CustomWidget):
        return "(custom)"
    if isinstance(value, UnknownWidget):
        return "(unknown)"
    name = value.get("type") if isinstance(value, Mapping) else None
    if isinstance(name, str) and name not in _NAMES:
        return "(custom)" if name in _CUSTOM else "(unknown)"
    return "(known)"


def _read_custom(value: Any, handler: ValidatorFunctionWrapHandler) -> CustomWidget:
    """Read a widget of the application with its own class."""
    if isinstance(value, CustomWidget):
        return value
    return _CUSTOM[value["type"]].model_validate(value)


CardWidget = Annotated[
    Annotated[Widget, Tag("(known)")]
    | Annotated[
        SerializeAsAny[CustomWidget], WrapValidator(_read_custom), Tag("(custom)")
    ]
    | Annotated[UnknownWidget, Tag("(unknown)")],
    Discriminator(_kind),
]
"""What a card takes: a widget of ag-ui-kit or of the application, or one that is not known."""


@dataclass(frozen=True)
class WidgetPlace:
    """One widget of a card, and where it stands."""

    path: tuple[str | int, ...]
    """The names and numbers that lead to it, such as `("widgets", 1, "tabs", 0)`."""
    widget: Any
    level: int
    """1 for a widget of the card itself, and one more in each container."""


def walk(
    widgets: Sequence[Any], path: tuple[str | int, ...] = ("widgets",), level: int = 1
) -> Iterator[WidgetPlace]:
    """Go through widgets and everything inside them, from top to bottom.

    Args:
        widgets: The widgets, such as those of a card.
        path: The place of the list.
        level: The level of the list.

    Yields:
        WidgetPlace: Each widget with its place. A container comes before what it holds.
    """
    for number, widget in enumerate(widgets):
        here = (*path, number)
        yield WidgetPlace(here, widget, level)
        if isinstance(widget, Group):
            inner = level + 1 if widget.is_level else level
            for place, group in widget.groups():
                yield from walk(group, (*here, *place), inner)


class Card(Model):
    """A list of widgets that a channel draws as one block.

    Example:
        ```python
        Card(widgets=[Header(text="Late orders"), Table(columns=["Order"], rows=[[1042]])])
        ```
    """

    levels: ClassVar[int] = MOST_LEVELS
    """How deep widgets stand inside each other: the card, a container, and one inside it."""

    widgets: list[CardWidget] = PydanticField(
        description="The widgets, from top to bottom"
    )

    @model_validator(mode="after")
    def _widgets_fit_together(self) -> Self:
        """Check the levels, and the ids, because a click names its button by id alone."""
        seen: set[str] = set()
        for place in walk(self.widgets):
            widget = place.widget
            if (
                isinstance(widget, Group)
                and widget.is_level
                and place.level >= MOST_LEVELS
            ):
                raise _error_at(
                    place,
                    f"a card has at most {MOST_LEVELS} levels, and a container here would "
                    "be the next one",
                )
            if isinstance(widget, Button | Box):
                if widget.id in seen:
                    raise _error_at(place, f"two widgets have the id {widget.id!r}")
                seen.add(widget.id)
        return self

    def actions(self) -> list[Button | Box]:
        """List every widget the user acts on, wherever it stands in the card.

        Returns:
            The buttons, lists and boxes, from top to bottom.
        """
        return [
            place.widget
            for place in walk(self.widgets)
            if isinstance(place.widget, Button | Box)
        ]


def _error_at(place: WidgetPlace, reason: str) -> ValidationError:
    """Return the error for a widget, with its place in the card."""
    return ValidationError.from_exception_data(
        "Card",
        [
            InitErrorDetails(
                # The reason holds text of the card, which must not be read as a template
                type=PydanticCustomError("card", "{reason}", {"reason": reason}),
                loc=place.path,
                input=place.widget.type,
            )
        ],
    )


# The containers name the type of their widgets before this module can define it
for _container in (
    layout.Columns,
    layout.Carousel,
    layout.Tab,
    layout.Tabs,
    layout.Collapsible,
    Card,
):
    _container.model_rebuild(force=True, _types_namespace={"CardWidget": CardWidget})
