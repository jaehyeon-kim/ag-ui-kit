"""What a user did in a card, for the next drawing of the same card.

A card that follows the shared state is drawn again with each change. What the user typed
and opened would be gone, so a channel reads it from the old drawing and gives it to the new
one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ag_ui_kit.models import (
    Box,
    Collapsible,
    PasswordInput,
    Rating,
    Select,
    Slider,
    Tabs,
)

Path = tuple[str | int, ...]
"""The place of a widget in its card, as `walk` gives it."""


@dataclass
class Kept:
    """What the user typed and opened in one drawing of a card."""

    given: dict[str, tuple[Box, Any]] = field(default_factory=dict)
    """The widget of each box and what its control held, by id."""
    parts: dict[Path, tuple[Collapsible, bool]] = field(default_factory=dict)
    """Whether each part that opens was open, by place."""
    tabs: dict[Path, tuple[Tabs, int]] = field(default_factory=dict)
    """The number of each open tab, by place."""

    def keep(self, box: Box, given: Any) -> None:
        """Note what the control of a box holds.

        Args:
            box: The widget.
            given: What the user gave. A password is not kept.
        """
        if not isinstance(box, PasswordInput):
            self.given[box.id] = (box, given)

    def value_of(self, box: Box) -> Any:
        """Tell what the control of a box holds at first.

        Args:
            box: The widget of the new card.

        Returns:
            What the user gave in the last drawing, unless the agent has changed the value
            since, or the box no longer takes it. Then the value of the widget.
        """
        first = getattr(box, "value", None)
        old, given = self.given.get(box.id, (None, None))
        if old is None or type(old) is not type(box):
            return first
        if getattr(old, "value", None) != first or not _has_a_place(old, box, given):
            return first
        return given

    def is_open(self, path: Path, part: Collapsible) -> bool:
        """Tell whether a part is open at first.

        Args:
            path: The place of the part.
            part: The widget of the new card.

        Returns:
            What the user chose for the part with this title at this place, unless the agent
            has changed `open` since.
        """
        old, is_open = self.parts.get(path, (None, False))
        same = old is not None and (old.title, old.open) == (part.title, part.open)
        return is_open if same else part.open

    def tab(self, path: Path, tabs: Tabs) -> int:
        """Tell which tab is open at first.

        Args:
            path: The place of the tabs.
            tabs: The widget of the new card.

        Returns:
            The number of the tab that has the place and the label of the one that was open,
            or else the first one.
        """
        old, number = self.tabs.get(path, (None, 0))
        if old is None or number >= len(tabs.tabs):
            return 0
        return number if old.tabs[number].label == tabs.tabs[number].label else 0


def _has_a_place(old: Box, new: Box, given: Any) -> bool:
    """Tell whether the control of a new box can show what the old one held."""
    if isinstance(new, Select) and isinstance(old, Select):
        chosen = given if isinstance(given, list) else [given]
        known = {option.value for option in new.options} | {None}
        return old.multiple == new.multiple and set(chosen) <= known
    if getattr(old, "range", None) != getattr(new, "range", None):
        return False
    if isinstance(new, Slider):
        ends = given if isinstance(given, list | tuple) else [given]
        numbers = [end for end in ends if isinstance(end, int | float)]
        return all(new.min <= number <= new.max for number in numbers)
    if isinstance(new, Rating):
        return not given or given <= new.max
    # A date and a date with its time are written differently
    return getattr(old, "time", None) == getattr(new, "time", None)
