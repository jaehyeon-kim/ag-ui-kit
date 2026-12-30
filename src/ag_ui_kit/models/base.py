"""What the card models share: their settings, their types and the reading of values."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from datetime import time
from decimal import Decimal
from numbers import Integral, Real
from typing import Annotated, Any, ClassVar, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict

Cell = str | int | float | bool | None
"""One value of a table."""

Style = Literal["normal", "muted", "info", "success", "warning", "danger"]
"""The meaning of a colour. Every widget takes its styles from this list."""

BadgeStyle = Literal["muted", "info", "success", "warning", "danger"]
"""The meaning of the colour of a badge, which always has one."""

MOST_NUMBER = 1e300
"""Beyond it, the sums and the axes of a chart would have no number."""

_WEB_ADDRESS = re.compile(r"https?://\S+", re.IGNORECASE)


def _checked_number(value: Any) -> Any:
    """Refuse what is not a number, because a chart or a box has no place for it."""
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    if not is_number or not -MOST_NUMBER < value < MOST_NUMBER:
        raise ValueError("expected a number such as 3 or 2.5")
    # A browser gets no whole number of more than 64 bits
    return value if -(2**63) <= value < 2**63 else float(value)


def number_as_text(value: Any) -> Any:
    """Take a number as its text, because a result of a tool holds them.

    Args:
        value: The value of a field that takes a text.

    Returns:
        The text of a number or a truth value, and any other value as it is.
    """
    return str(value) if isinstance(value, int | float) else value


def _web_address(url: str) -> str:
    """Refuse other kinds of address, because an agent could name a script or a local file."""
    if not _WEB_ADDRESS.fullmatch(url):
        raise ValueError("expected an address that starts with https:// or http://")
    return url


Number = Annotated[int | float, BeforeValidator(_checked_number)]
"""A finite number, and neither a text nor a truth value."""

Label = Annotated[str, BeforeValidator(number_as_text)]
"""A name in a chart. A number, such as a year, becomes its text."""

WebAddress = Annotated[str, AfterValidator(_web_address)]
"""An address on the web, and neither a script nor a file."""


class Model(BaseModel):
    """The settings all card models share: an unknown field is an error, so a typo shows."""

    model_config = ConfigDict(extra="forbid")


class Group(Model):
    """A widget that holds other widgets."""

    is_level: ClassVar[bool] = True
    """Whether what it holds is one level deeper in the card."""

    def groups(self) -> list[tuple[tuple[str | int, ...], Sequence[Any]]]:
        """List the widgets it holds, with their place inside it.

        Returns:
            For each list of widgets, the names and numbers that lead to it, and the list.
        """
        raise NotImplementedError


def as_number(value: Any) -> Any:
    """Return a number of a record as a chart holds it.

    Args:
        value: The value of the record.

    Returns:
        The number, None for a gap. What is not a number stays as it is, and the chart
        refuses it.
    """
    if isinstance(value, Integral) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, Real | Decimal) and not isinstance(value, bool):
        number = float(value)
        return None if math.isnan(number) else number
    return value


def as_time(text: str) -> str:
    """Return a time of the day as hours and minutes.

    Args:
        text: The time as ISO 8601 writes it.

    Returns:
        The time, such as 14:30.

    Raises:
        ValueError: The text is no time, or it has a time zone.
    """
    read = time.fromisoformat(text)
    if text.strip().lstrip("Tt").startswith("24"):
        # Python 3.14 and later read it as the start of the day
        raise ValueError("a day ends at 23:59")
    if read.tzinfo is not None:
        raise ValueError("a box shows no time zone")
    return read.isoformat("minutes")


def as_cell(value: Any) -> Cell:
    """Return a value that a table can hold.

    Args:
        value: Any value.

    Returns:
        The value itself, or its text.
    """
    if value is None or isinstance(value, str | int | float | bool):
        return value
    return as_text(value)


def as_text(value: Any) -> str:
    """Return the text of a value.

    Args:
        value: Any value.

    Returns:
        The text, empty for None. The parts of a list have a comma between them.
    """
    if value is None:
        return ""
    if isinstance(value, list | tuple) and all(
        isinstance(item, str | int | float) for item in value
    ):
        return ", ".join(str(item) for item in value)
    return str(value)
