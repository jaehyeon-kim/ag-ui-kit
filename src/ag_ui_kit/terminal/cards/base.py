"""What the drawing functions share: the card that is drawn, and a box with its label."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from pydantic import JsonValue
from textual import on
from textual.containers import HorizontalGroup, VerticalGroup
from textual.geometry import Offset, Size
from textual.layout import ArrangeResult, Layout, WidgetPlacement
from textual.layouts.horizontal import HorizontalLayout
from textual.message import Message
from textual.widget import Widget
from textual.widgets import (
    Button,
    Checkbox,
    Collapsible,
    Input,
    Label,
    Select,
    Static,
    Switch,
    TabbedContent,
    TabPane,
    TextArea,
)

from ag_ui_kit import models
from ag_ui_kit.client.kept import Kept, Path
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.client.media import Media
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.terminal.text import content

_log = logging.getLogger("ag_ui_kit.terminal")

Draw = Callable[[Any, "Drawing"], Widget]
"""Returns the Textual widget for one kind of widget."""

SIGNS = {
    "normal": "",
    "muted": "",
    "info": "ⓘ ",
    "success": "✓ ",
    "warning": "⚠ ",
    "danger": "✕ ",
}
"""The sign of each meaning, because a colour alone does not reach everybody."""


@dataclass
class Drawing:
    """One card while it is drawn."""

    table: Mapping[type[Any], Draw]
    """The drawing function of each widget."""
    has_button: bool = False
    """Whether a button sends the answers. Without one, a choice is sent at once."""
    labels: Labels = field(default_factory=Labels)
    components: ComponentRegistry = field(default_factory=ComponentRegistry)
    media: Media = field(default_factory=Media)
    before: Kept = field(default_factory=Kept)
    """What the user did in the last drawing of the same card."""
    path: Path = ()
    """The place of the widget that is drawn now."""

    def draw(self, widgets: Sequence[Any], path: Path = ("widgets",)) -> list[Widget]:
        """
        Draw widgets one after the other.

        Args:
            widgets (Sequence[Any]): The widgets.
            path (Path): The place of the list in the card.

        Returns:
            list[Widget]: One Textual widget for each.
        """
        drawn = []
        for number, widget in enumerate(widgets):
            self.path = (*path, number)
            drawn.append(self.table.get(type(widget), _draw_other)(widget, self))
        return drawn


def _draw_other(widget: Any, drawing: Drawing) -> Widget:
    """Draw a widget of the application with its function, or show the text of any other."""
    function = drawing.components.find("widget", widget.type)
    if function is not None:
        try:
            own = function(widget)
            if not isinstance(own, Widget):
                kind = type(own).__name__
                raise TypeError(f"it returned {kind} and not a Textual widget")
        except Exception:  # noqa: BLE001 - code of the application
            _log.exception("the function for the widget %r failed", widget.type)
        else:
            return own
    if widget.text:
        return Static(content(widget.text))
    text = fill(drawing.labels.not_shown, type=widget.type)
    return muted(text)


def title(text: str) -> Static:
    """
    Draw the title of a part of the card.

    Args:
        text (str): The title.

    Returns:
        Static: The line.
    """
    return Static(content(text), classes="card-section")


def muted(text: str) -> Static:
    """
    Draw a less important text.

    Args:
        text (str): The text.

    Returns:
        Static: The text in the quiet colour of the theme.
    """
    return Static(content(text), classes="card-text -muted")


def as_shown(number: Any) -> str:
    """
    Write a number for the eye, without the digits that a computer adds.

    Args:
        number (Any): The number, or None for a gap.

    Returns:
        str: The text, such as 0.3 for 0.30000000000000004.
    """
    if number is None:
        return "–"
    return f"{number:.12g}" if isinstance(number, float) else str(number)


class CardControl(VerticalGroup):
    """A list or a box of a card with its label, which knows its answer."""

    class Given(Message):
        """The user made a choice in a card that has no button."""

        def __init__(self, control: CardControl) -> None:
            """
            Hold the box.

            Args:
                control (CardControl): The box, with what the user gave.
            """
            super().__init__()
            self.box = control

    def __init__(
        self,
        box: models.Box,
        drawing: Drawing,
        *controls: Widget,
        read: Callable[[], Any],
        put: Callable[[Any], None] | None = None,
        label: str | None = None,
        below: str | None = None,
    ) -> None:
        """
        Put the label above the control, and the help below it.

        Args:
            box (models.Box): The widget of the card.
            drawing (Drawing): The card.
            *controls (Widget): What the user picks or types in.
            read (Callable[[], Any]): Returns what the control holds.
            put (Callable[[Any], None] | None): Puts such a value into the control. Only a
                box that is sent without a button has it.
            label (str | None): The line above, in place of the label. Empty for none.
            below (str | None): A line between the control and the help.
        """
        name = box.label if label is None else label
        if name.strip() and box.required:
            name = f"{name} ({drawing.labels.required})"
        lines: list[Widget] = [Label(content(name))] if name.strip() else []
        lines += controls
        if below:
            lines.append(muted(below))
        if box.help:
            lines.append(muted(box.help).add_class("card-help"))
        self._line = Static(classes="card-problem")
        self._line.display = False
        super().__init__(*lines, self._line, classes="card-control")
        self.box = box
        self._labels = drawing.labels
        self._read = read
        self._put = put
        self._sends = put is not None and not drawing.has_button
        self.sent = read()
        """What the agent or the card knows."""

    def given(self) -> Any:
        """
        Read what the control holds.

        Returns:
            Any: The value, before `answer` gives it its type.
        """
        return self._read()

    def answer(self) -> JsonValue:
        """
        Read what the user gave.

        Returns:
            JsonValue: The answer, as a button sends it.
        """
        return self.box.answer(self.given())

    def check(self) -> bool:
        """
        Say below the box why it cannot be sent, if there is a reason.

        Returns:
            bool: Whether it can be sent.
        """
        problem = self.box.problem(self.given())
        self._say(self._labels.problem(self.box.label, problem) if problem else "")
        return problem is None

    def _say(self, text: str) -> None:
        self._line.update(content(text))
        self._line.display = bool(text)

    def settle(self, *, is_taken: bool) -> None:
        """
        End a choice that was sent at once.

        Args:
            is_taken (bool): Whether the chat takes it. If not, the box shows again what
                the agent knows.
        """
        if is_taken:
            self.sent = self.given()
        elif self._put is not None:
            self._put(self.sent)

    def show_and_focus(self) -> None:
        """Open the tabs and the parts around the box, and go to it."""
        for around in self.ancestors:
            if isinstance(around, Collapsible):
                around.collapsed = False
            elif isinstance(around, TabPane) and around.id:
                around.query_ancestor(TabbedContent).active = around.id
        field = self.query(".card-field").first()
        # A box in a tab that just opened takes the focus once it is on the screen
        self.call_after_refresh(field.focus)

    @on(Input.Changed)
    @on(TextArea.Changed)
    def _type(self) -> None:
        self._say("")

    @on(Select.Changed)
    @on(Checkbox.Changed)
    @on(Switch.Changed)
    def _choose(self) -> None:
        self.changed()

    def changed(self) -> None:
        """Take a choice of the user, which is the whole answer in a card without a button."""
        self._say("")
        given = self.given()
        # Nothing picked in a menu is no answer. A box that takes another value by itself,
        # such as after a refused choice, holds what is sent already.
        if self._sends and given is not None and given != self.sent:
            self.post_message(self.Given(self))


class LinesLayout(HorizontalLayout):
    """From left to right, and on a next line what has no room."""

    gap = 1
    """The empty lines between two lines."""

    def arrange(
        self, parent: Widget, children: list[Widget], size: Size, greedy: bool = True
    ) -> ArrangeResult:
        """Fill one line after the other, with an empty line between them.

        Args:
            parent: The box with the parts.
            children: The parts, in order.
            size: The room for them.
            greedy: Whether a part may take the rest of a line, which Textual says.

        Returns:
            The place of each part.
        """
        lines: list[list[Widget]] = [[]]
        left = size.width
        for child in children:
            needed = self._needed(parent, child, size)
            if needed > left and lines[-1]:
                lines.append([])
                left = size.width
            lines[-1].append(child)
            left -= needed + child.styles.margin.right
        placed: ArrangeResult = []
        top = 0
        for line in lines:
            row = super().arrange(parent, line, size, greedy)
            if any(isinstance(next(iter(w.children), None), Label) for w in line):
                # A button stands beside the boxes, and not beside their labels
                row = [
                    place._replace(region=place.region.translate((0, 1)))
                    if isinstance(place.widget, Button)
                    else place
                    for place in row
                ]
            placed += WidgetPlacement.translate(row, Offset(0, top))
            top += max((p.region.bottom for p in row), default=0) + self.gap
        return placed

    def _needed(self, parent: Widget, child: Widget, size: Size) -> int:
        """Return the least width that a button or a field takes."""
        width, least = child.styles.width, child.styles.min_width
        if width is not None and width.is_fraction:
            return int(least.value) if least is not None else 1
        (alone,) = super().arrange(parent, [child], size)
        return alone.region.width


class Lines(HorizontalGroup):
    """The buttons and fields of a row."""

    _in_lines = LinesLayout()

    @property
    def layout(self) -> Layout:
        """Take a next line where one is too short. CSS knows only the layouts of Textual."""
        return self._in_lines
