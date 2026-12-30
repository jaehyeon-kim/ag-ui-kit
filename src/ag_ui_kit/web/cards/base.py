"""What the drawing functions share: the card that is drawn, its boxes and its texts."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from html import escape
from typing import Any

from nicegui import ui

from ag_ui_kit import models
from ag_ui_kit.client.kept import Kept, Path
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.client.media import Media
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.web.elements import focus, style_charts

_log = logging.getLogger("ag_ui_kit.web")

OnAction = Callable[[models.Button | models.Box, Any, dict[str, Any]], Any]
"""Runs on a click or a choice, with the widget, its value and the answers of the card. When
it returns False, the choice was refused."""

Draw = Callable[[Any, "Drawing"], None]
"""Draws one kind of widget at the current place of the page."""

_MOST_ROWS = 100
"""A longer table of numbers is too much to listen to, and slows the page."""

SIGNS = {
    "info": "sym_r_info",
    "success": "sym_r_check_circle",
    "warning": "sym_r_warning",
    "danger": "sym_r_error",
}
"""The sign of each meaning, because a colour alone does not reach everybody."""


@dataclass
class Control:
    """A box of the card as it is drawn."""

    widget: models.Box
    read: Callable[[], Any]
    """Returns what the user gave, before `answer` gives it its type."""
    element: ui.element
    """What takes the focus."""
    line: ui.label
    """Says below the box why a button did not send it."""
    openers: list[Callable[[], Any]]
    """Open the tabs and the parts around the box."""

    def show(self, text: str) -> None:
        """Say why the box is not sent, or take the text away.

        Args:
            text: The reason, empty for none.
        """
        self.line.set_text(text)
        self.line.set_visibility(bool(text))
        if text:
            self.element.props["aria-invalid"] = "true"
        else:
            self.element.props.pop("aria-invalid", None)


@dataclass
class Drawing:
    """One card while it is drawn and used."""

    table: Mapping[type[Any], Draw]
    """The drawing function of each widget."""
    on_action: OnAction | None = None
    has_button: bool = False
    """Whether a button sends the answers. Without one, a choice is sent at once."""
    labels: Labels = field(default_factory=Labels)
    components: ComponentRegistry = field(default_factory=ComponentRegistry)
    media: Media = field(default_factory=Media)
    before: Kept = field(default_factory=Kept)
    """What the user did in the last drawing of the same card."""
    path: Path = ()
    """The place of the widget that is drawn now."""
    controls: dict[str, Control] = field(default_factory=dict)
    openers: list[Callable[[], Any]] = field(default_factory=list)
    """Open the containers around the widget that is drawn now."""
    parts: dict[Path, tuple[models.Collapsible, Callable[[], bool]]] = field(
        default_factory=dict
    )
    tabs: dict[Path, tuple[models.Tabs, Callable[[], int]]] = field(
        default_factory=dict
    )

    def draw(self, widgets: Sequence[Any], path: Path = ("widgets",)) -> None:
        """Draw widgets one after the other.

        Args:
            widgets: The widgets.
            path: The place of the list in the card.
        """
        for number, widget in enumerate(widgets):
            self.path = (*path, number)
            self.table.get(type(widget), _draw_other)(widget, self)

    def act(self, widget: models.Button | models.Box, value: Any) -> Any:
        """Tell the application of a click or a choice.

        Args:
            widget: What the user used.
            value: What it stands for.

        Returns:
            What the application returns, which is False when it refuses.
        """
        if self.on_action is None:
            return None
        answers = {
            name: control.widget.answer(control.read())
            for name, control in self.controls.items()
        }
        return self.on_action(widget, value, answers)

    def press(self, button: models.Button) -> Any:
        """Send the answers of the card, unless a box has none or a wrong one.

        Args:
            button: The button.

        Returns:
            What the application returns.
        """
        if button.checks and not self._is_complete():
            return None
        result = self.act(button, button.value)
        # After a refused click, the user presses again and needs the passwords
        if result is not False:
            for control in self.controls.values():
                if isinstance(control.widget, models.PasswordInput):
                    control.element.value = ""  # type: ignore[attr-defined]
        return result

    def _is_complete(self) -> bool:
        """Check each box, and go to the first one that cannot be sent."""
        wrong = []
        for control in self.controls.values():
            problem = control.widget.problem(control.read())
            name = control.widget.label
            control.show(self.labels.problem(name, problem) if problem else "")
            if problem:
                wrong.append(control)
        if wrong:
            for open_part in wrong[0].openers:
                open_part()
            focus(wrong[0].element)
        return not wrong

    def add(
        self,
        widget: models.Box,
        element: ui.element,
        read: Callable[[], Any],
        line: ui.label,
    ) -> Control:
        """Note a box, so that a button finds its answer.

        Args:
            widget: The widget.
            element: What takes the focus.
            read: Returns what the user gave.
            line: Where a problem is shown.

        Returns:
            The box.
        """
        control = Control(widget, read, element, line, list(self.openers))
        self.controls[widget.id] = control
        return control

    def sender(
        self, widget: models.Box, first: Any, show: Callable[[Any], Any]
    ) -> Callable[[Any], Any]:
        """Return the function that takes each change of a box.

        Args:
            widget: The widget.
            first: What the box holds at first, which the agent knows.
            show: Puts a value into the box, after a refused change.

        Returns:
            A function of the new value. In a card without a button it sends the value, and
            else it does nothing.
        """
        sent = first

        def change(given: Any) -> Any:
            nonlocal sent
            if control := self.controls.get(widget.id):
                control.show("")
            if self.has_button or given == sent:
                return None
            result = self.act(widget, widget.answer(given))
            if result is False:
                # What is shown is the same as `sent` again, so nothing goes out
                show(sent)
                return None
            sent = given
            return result

        return change

    def kept(self) -> Kept:
        """Read what the user typed and opened, for the next drawing of the card.

        Returns:
            The values of the boxes without passwords, and the open parts.
        """
        kept = Kept()
        for control in self.controls.values():
            kept.keep(control.widget, control.read())
        kept.parts = {path: (part, read()) for path, (part, read) in self.parts.items()}
        kept.tabs = {path: (tabs, read()) for path, (tabs, read) in self.tabs.items()}
        return kept


@contextmanager
def opened(drawing: Drawing, opener: Callable[[], Any]) -> Iterator[None]:
    """Draw what stands in a container that opens.

    Args:
        drawing: The card.
        opener: Opens the container.

    Yields:
        None: While the content is drawn.
    """
    drawing.openers.append(opener)
    try:
        yield
    finally:
        drawing.openers.pop()


def _draw_other(widget: Any, drawing: Drawing) -> None:
    """Draw a widget of the application with its function, or show the text of any other."""
    function = drawing.components.find("widget", widget.type)
    if function is not None:
        with ui.column().classes("agk-own") as place:
            try:
                function(widget)
                style_charts(place)
                return
            except Exception:  # noqa: BLE001 - code of the application
                _log.exception("the function for the widget %r failed", widget.type)
        place.delete()
    text = widget.text or fill(drawing.labels.not_shown, type=widget.type)
    ui.label(text).classes("agk-text" if widget.text else "agk-text agk-text-muted")


def draw_title(text: str) -> None:
    """Draw the title of a part of the card.

    Args:
        text: The title.
    """
    ui.label(text).classes("agk-section-title").props("role=heading aria-level=3")


def draw_sign(style: str, name: str = "") -> None:
    """Draw the sign of a meaning, if it has one.

    Args:
        style: The style of a widget.
        name: What a screen reader says for the sign. Without it, the sign is hidden from
            it.
    """
    if style not in SIGNS:
        return
    sign = ui.icon(SIGNS[style]).classes(f"agk-sign agk-text-{style}")
    if name:
        sign.props["role"] = "img"
        sign.props["aria-label"] = name
    else:
        sign.props["aria-hidden"] = "true"


def draw_hidden_table(
    title: str, head: Sequence[Any], rows: Sequence[Sequence[Any]], labels: Labels
) -> None:
    """Draw numbers as a table that only a screen reader finds.

    Args:
        title: The name of the table.
        head: The names of the columns.
        rows: The rows, each with its name first.
        labels: The texts of the interface.
    """

    def cell(tag: str, value: Any, scope: str = "") -> str:
        text = "" if value is None else str(value)
        return f"<{tag}{scope}>{escape(text)}</{tag}>"

    # The corner above the names of the rows is empty, and an empty heading says nothing
    lines = [
        "".join(
            cell("th", name, " scope=col") if name else "<td></td>" for name in head
        )
    ]
    for name, *values in rows[:_MOST_ROWS]:
        first = cell("th", name, " scope=row")
        lines.append(first + "".join(cell("td", value) for value in values))
    if len(rows) > _MOST_ROWS:
        more = fill(labels.more_values, count=str(len(rows) - _MOST_ROWS))
        lines.append(cell("td", more))
    content = "".join(f"<tr>{line}</tr>" for line in lines)
    # One element and not one for each cell, of which a chart can have thousands. Every
    # text in it is escaped above.
    table = ui.element("table").classes("agk-hidden")
    table.props["innerHTML"] = f"<caption>{escape(title)}</caption>{content}"


def as_shown(number: Any) -> str:
    """Write a number for the eye, without the digits that a computer adds.

    Args:
        number: The number.

    Returns:
        The text, such as 0.3 for 0.30000000000000004.
    """
    return f"{number:.12g}" if isinstance(number, float) else str(number)
