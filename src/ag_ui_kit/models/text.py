"""The widgets that show text."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar, Literal, Self

from pydantic import Field as PydanticField
from pydantic import field_validator

from ag_ui_kit.models.base import BadgeStyle, Model, Style, as_text, number_as_text


class Text(Model):
    """A line or a paragraph of plain text."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "text",
        "text": "Order 1042 is two days late.",
        "style": "warning",
    }

    type: Literal["text"] = "text"
    text: str = PydanticField(description="The text, shown exactly as written")
    style: Style = PydanticField(
        default="normal", description="Colour of the text by its meaning"
    )


class Markdown(Model):
    """Text with Markdown formatting, such as lists, links, code and formulas."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "markdown",
        "text": "**2 orders** are late:\n\n- 1042\n- 1051",
    }

    type: Literal["markdown"] = "markdown"
    text: str = PydanticField(
        description="The Markdown source; HTML in it is not run. A formula in LaTeX stands "
        "between dollar signs, such as $\\frac{a}{b}$"
    )


class Header(Model):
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


class Section(Model):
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


class Field(Model):
    """One label with its value, as a `Fields` widget holds them."""

    label: str = PydanticField(description="Name of the value")
    value: str = PydanticField(description="The value as text")

    @field_validator("value", mode="before")
    @classmethod
    def _value_as_text(cls, value: Any) -> Any:
        """Take a number or a truth value as its text, because a result of a tool holds them."""
        return number_as_text(value)


class Fields(Model):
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
                Field(label=label, value=as_text(values.get(key)))
                for key, label in shown.items()
            ]
        )


class Alert(Model):
    """A message that stands out, such as a warning before a step that cannot be undone."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "alert",
        "title": "Two orders are late",
        "text": "Order 1042 has waited since Monday.",
        "style": "warning",
    }

    type: Literal["alert"] = "alert"
    title: str = PydanticField(description="The message in a few words")
    text: str = PydanticField(default="", description="Plain text below the title")
    style: Literal["info", "success", "warning", "danger"] = PydanticField(
        default="info", description="Colour and sign of the message by its meaning"
    )


class Badge(Model):
    """One short word of a `Badges` widget."""

    text: str = PydanticField(description="The word or words")
    style: BadgeStyle = PydanticField(
        default="muted", description="Colour of the badge by its meaning"
    )


class Badges(Model):
    """Short words side by side, such as the states or the tags of an order."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "badges",
        "items": [
            {"text": "Late", "style": "danger"},
            {"text": "Paid", "style": "success"},
            {"text": "Gift"},
        ],
    }

    type: Literal["badges"] = "badges"
    items: list[Badge] = PydanticField(min_length=1, description="The badges, in order")


class Code(Model):
    """Code, a file or the changes of one, with the colours of its language."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "code",
        "title": "model.yaml",
        "language": "diff",
        "text": " packers:\n-  count: 2\n+  count: 3",
    }

    type: Literal["code"] = "code"
    text: str = PydanticField(description="The code, shown exactly as written")
    language: str = PydanticField(
        default="",
        description="Language of the code, such as python, or diff for lines that start "
        "with + and -",
    )
    title: str | None = PydanticField(
        default=None, description="A line above the code, such as the name of the file"
    )
