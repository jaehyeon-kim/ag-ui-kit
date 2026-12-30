"""The settings that the user chooses for an agent, such as the model, in a card of boxes.

The values go to the agent with each run, in `forwarded_props`. They come from a page or from
a file, so each one is checked against its box before an agent gets it.
"""

from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from pydantic import JsonValue

from ag_ui_kit.client.kept import Kept
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.models import (
    Actions,
    Box,
    Button,
    Card,
    Checkbox,
    Input,
    PasswordInput,
    Problem,
    Rating,
    Select,
)
from ag_ui_kit.models.base import as_text

SAVE = "ag_ui_kit.save"
"""The id of the button that a channel puts below the boxes."""


class Settings:
    """The boxes of the settings, and what they hold in the open conversation."""

    def __init__(
        self, card: Card | None, fixed: Mapping[str, Any] | None = None
    ) -> None:
        """Take the card of the application.

        Args:
            card: The card, whose boxes hold the first values.
            fixed: Values that the user neither sees nor changes.

        Raises:
            ValueError: The card has no box, or one that it cannot have.
        """
        self.card = card
        self._fixed = dict(fixed or {})
        self._boxes: dict[str, Box] = {}
        for widget in card.actions() if card is not None else ():
            if isinstance(widget, Button):
                raise ValueError(  # noqa: TRY004 - the card has the right type
                    f"`settings` has the button {widget.id!r}. The chat adds a button that "
                    "saves the settings, so leave this one out"
                )
            if isinstance(widget, PasswordInput):
                raise ValueError(  # noqa: TRY004 - the same
                    f"`settings` has the password {widget.id!r}, which would be saved with "
                    "the conversation. Send a secret with `headers`"
                )
            if widget.id in self._fixed:
                raise ValueError(
                    f"{widget.id!r} is in `settings` and in `forwarded_props`"
                )
            if (problem := _problem(widget, _first(widget))) is not None:
                raise ValueError(
                    f"the box {widget.id!r} of `settings` needs a `value` that it takes: "
                    f"{Labels().problem(widget.label, problem)}"
                )
            self._boxes[widget.id] = widget
        if card is not None and not self._boxes:
            raise ValueError("`settings` is a card without a box, such as a Select")
        self.values: dict[str, JsonValue] = {
            key: box.answer(_first(box)) for key, box in self._boxes.items()
        }
        """The answer of each box, by its id."""

    def take(self, values: Mapping[str, Any], labels: Labels) -> None:
        """Set some of the boxes, or none of them when a value is wrong.

        Args:
            values: The values by the id of the box.
            labels: The texts of the interface.

        Raises:
            ValueError: No box has the id, or the box does not take the value.
        """
        new = dict(self.values)
        for key, value in values.items():
            box = self._boxes.get(key)
            if box is None:
                raise ValueError(f"no box of the settings has the id {key!r}")
            if (problem := _problem(box, value)) is not None:
                raise ValueError(labels.problem(box.label, problem))
            new[key] = box.answer(value)
        self.values = new

    def restore(self, saved: Mapping[str, Any]) -> None:
        """Take the values of an earlier conversation.

        Args:
            saved: The values. One that the box does not take any more, such as a model that
                is gone, is left out, and the box has its first value.
        """
        self.values = {
            key: box.answer(
                saved[key]
                if key in saved and _problem(box, saved[key]) is None
                else _first(box)
            )
            for key, box in self._boxes.items()
        }

    def forwarded(self) -> dict[str, Any]:
        """Return what the agent gets with a run.

        Returns:
            The fixed values and those of the user, by name.
        """
        return deepcopy({**self._fixed, **self.values})

    def drawn(self, labels: Labels) -> tuple[Card, Kept]:
        """Return what a channel draws.

        Args:
            labels: The texts of the interface.

        Returns:
            The card with a button that saves it, and the present values for its boxes.
        """
        assert self.card is not None, "there are no settings"
        save = Button(id=SAVE, label=labels.save, style="primary")
        kept = Kept()
        for key, box in self._boxes.items():
            kept.keep(box, self.values[key])
        return Card(widgets=[*self.card.widgets, Actions(items=[save])]), kept

    def summary(self) -> str:
        """Say in a few words what is chosen, for the line beside the message box.

        Returns:
            The labels of the options and of the ticked boxes, and other answers behind the
            label of their box.
        """
        parts = []
        for key, box in self._boxes.items():
            value = self.values[key]
            if isinstance(box, Select):
                chosen = value if isinstance(value, list) else [value]
                parts += [one.label for one in box.options if one.value in chosen]
            elif isinstance(box, Checkbox):
                parts += [box.label] if value else []
            elif value not in (None, "", []):
                unit = getattr(box, "unit", None)
                parts.append(
                    f"{box.label}: {as_text(value)}{f' {unit}' if unit else ''}"
                )
        return " · ".join(" ".join(part.split()) for part in parts)


def _first(box: Box) -> Any:
    """Return the value that the application gave a box."""
    return getattr(box, "value", None)


def _problem(box: Box, value: Any) -> Problem | None:
    """Tell why a box does not take a value, which can be anything that a file holds."""
    invalid = Problem("invalid")
    if isinstance(box, Select):
        chosen = value if box.multiple else [value]
        known = [option.value for option in box.options]
        if not isinstance(chosen, list) or not all(
            one in known or (one is None and not box.multiple) for one in chosen
        ):
            return invalid
    if isinstance(box, Input) and not isinstance(value, str):
        return invalid
    if isinstance(box, Checkbox) and not isinstance(value, bool):
        return invalid
    if isinstance(box, Rating) and not (
        value is None or (type(value) is int and 0 <= value <= box.max)
    ):
        return invalid
    try:
        return box.problem(value)
    except (TypeError, ValueError, AttributeError):
        return invalid
