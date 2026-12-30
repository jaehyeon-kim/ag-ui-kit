"""The widgets that divide a card, four of which hold other widgets."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, ClassVar, Literal, Self

from pydantic import Field as PydanticField
from pydantic import model_validator

from ag_ui_kit.models.base import Group, Model, Number

if TYPE_CHECKING:
    from ag_ui_kit.models.card import CardWidget


class Divider(Model):
    """A line between two parts of a card."""

    EXAMPLE: ClassVar[dict[str, Any]] = {"type": "divider"}

    type: Literal["divider"] = "divider"


class Columns(Group):
    """Widgets side by side, which stand below each other where there is no room."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "columns",
        "columns": [
            [{"type": "section", "title": "From", "text": "Warehouse North"}],
            [{"type": "section", "title": "To", "text": "Ann Lee, Bremen"}],
        ],
        "widths": [1, 2],
    }

    type: Literal["columns"] = "columns"
    columns: list[list[CardWidget]] = PydanticField(
        min_length=1, description="The widgets of each column, from left to right"
    )
    widths: list[Number] | None = PydanticField(
        default=None,
        description="Share of the width for each column, such as 1 and 2. Without it, all "
        "are equal",
    )

    @model_validator(mode="after")
    def _widths_match_the_columns(self) -> Self:
        """Check the widths, so that each column has one."""
        if self.widths is not None:
            if len(self.widths) != len(self.columns):
                raise ValueError(
                    f"widths has {len(self.widths)} numbers for {len(self.columns)} "
                    "columns"
                )
            if min(self.widths) <= 0:
                raise ValueError("a width has to be above zero")
        return self

    def groups(self) -> list[tuple[tuple[str | int, ...], Sequence[Any]]]:
        """List the widgets of each column.

        Returns:
            One place with its widgets for each column.
        """
        return [
            (("columns", number), widgets)
            for number, widgets in enumerate(self.columns)
        ]


class Carousel(Group):
    """Small cards in a row that moves sideways, such as products to choose from."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "carousel",
        "slides": [
            [
                {"type": "section", "title": "Linen shirt", "text": "$52.00"},
                {"type": "button", "id": "shirt", "label": "Choose the shirt"},
            ],
            [
                {"type": "section", "title": "Wool scarf", "text": "$48.00"},
                {"type": "button", "id": "scarf", "label": "Choose the scarf"},
            ],
        ],
    }

    type: Literal["carousel"] = "carousel"
    slides: list[list[CardWidget]] = PydanticField(
        min_length=1, description="The widgets of each small card, from left to right"
    )

    def groups(self) -> list[tuple[tuple[str | int, ...], Sequence[Any]]]:
        """List the widgets of each small card.

        Returns:
            One place with its widgets for each small card.
        """
        return [
            (("slides", number), widgets) for number, widgets in enumerate(self.slides)
        ]


class Tab(Model):
    """One tab of a `Tabs` widget."""

    label: str = PydanticField(description="Text of the tab")
    widgets: list[CardWidget] = PydanticField(
        description="The widgets that the tab shows, from top to bottom"
    )


class Tabs(Group):
    """Parts of a card of which the user sees one at a time."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "tabs",
        "tabs": [
            {
                "label": "Order",
                "widgets": [
                    {"type": "fields", "fields": [{"label": "Order", "value": "1042"}]}
                ],
            },
            {
                "label": "Customer",
                "widgets": [{"type": "text", "text": "Ann Lee, Bremen"}],
            },
        ],
    }

    type: Literal["tabs"] = "tabs"
    tabs: list[Tab] = PydanticField(
        min_length=1, description="The tabs, of which the first is open at first"
    )

    def groups(self) -> list[tuple[tuple[str | int, ...], Sequence[Any]]]:
        """List the widgets of each tab.

        Returns:
            One place with its widgets for each tab.
        """
        return [
            (("tabs", number, "widgets"), tab.widgets)
            for number, tab in enumerate(self.tabs)
        ]


class Collapsible(Group):
    """A part of a card that the user opens and closes."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "collapsible",
        "title": "How this was worked out",
        "widgets": [
            {"type": "text", "text": "The wait is the mean of the last 200 orders."}
        ],
    }

    type: Literal["collapsible"] = "collapsible"
    title: str = PydanticField(description="The line that opens and closes the part")
    widgets: list[CardWidget] = PydanticField(
        description="The widgets of the part, from top to bottom"
    )
    open: bool = PydanticField(
        default=False, description="Whether the part is open at first"
    )

    def groups(self) -> list[tuple[tuple[str | int, ...], Sequence[Any]]]:
        """List the widgets of the part.

        Returns:
            One place with its widgets.
        """
        return [(("widgets",), self.widgets)]
