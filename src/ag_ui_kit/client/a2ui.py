"""Interfaces that an agent describes with A2UI, drawn as cards of the kit's own widgets.

An agent sends a list of components and the data behind them, and never code. The versions 0.9
and 1.0 of A2UI are read. What the agent sends is not trusted: its size, its depth and the work
of one drawing have limits, and an address has to be one of the web.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, urlsplit

from pydantic import ValidationError

from ag_ui_kit.client.a2ui_values import (
    InterfaceError,
    OwnFunctions,
    Path,
    Scope,
    UnknownFunctionError,
    Values,
    Work,
    as_number,
    as_words,
    is_built_in,
    is_true,
    path_of,
    write,
)
from ag_ui_kit.client.catalog import CATALOG_ID, ROOT, Catalog, child_field, child_lists
from ag_ui_kit.client.function_calls import (
    ANSWER,
    CALL,
    CardCall,
    CardCalls,
    shown_words,
    write_messages,
)
from ag_ui_kit.client.json_text import is_too_deep, load_json
from ag_ui_kit.client.labels import Labels, fill, tool_label
from ag_ui_kit.client.media import check_hosts
from ag_ui_kit.client.patterns import PatternError, matches
from ag_ui_kit.config import (
    MAX_COMPONENTS,
    MAX_DRAWN_PARTS,
    MAX_SURFACE_DEPTH,
    MAX_SURFACE_SIZE,
    MAX_SURFACES,
)
from ag_ui_kit.models import (
    Actions,
    Audio,
    BarChart,
    Box,
    Button,
    Card,
    Chart,
    Checkbox,
    Collapsible,
    Columns,
    DateInput,
    Divider,
    Field,
    Fields,
    Gallery,
    GaugeChart,
    Header,
    HeatmapChart,
    Image,
    Input,
    LineChart,
    Links,
    Markdown,
    NumberInput,
    Option,
    PasswordInput,
    PieChart,
    Point,
    PointSeries,
    RadarChart,
    ScatterChart,
    Section,
    Select,
    Series,
    Slider,
    Tab,
    Table,
    Tabs,
    Text,
    TimeInput,
    Video,
)
from ag_ui_kit.models.base import MOST_NUMBER, Group
from ag_ui_kit.models.card import MOST_LEVELS

if TYPE_CHECKING:
    from ag_ui_kit.models.base import Model

ACTIVITY = "a2ui-surface"
"""The type of the activities that hold an interface, as AG-UI's own middleware names it."""

OPERATIONS = "a2ui_operations"
"""The key of the list of changes, in an activity and in the result of a tool."""

TOOL_NAME = "render_a2ui"
"""The tool of the interface, with the name and the arguments of AG-UI's own middleware."""

ACTION_PREFIX = "A2UI user action:\n"
"""Starts the message that tells the agent about a pressed button, as in the middleware."""

WIDGET_PREFIX = "a2ui"
"""Starts the id of each widget that an agent draws."""

TOOL_DESCRIPTION = """\
Show an interactive interface to the user, such as a form, a table or a chart, in A2UI 1.0.

`components` is a flat list. Each entry has a unique `id`, a `component` with its type, and the
properties of the type beside them. One entry has the id "root". Refer to children by id.

Types: Column, Row, List and Card (`children`: ids, or `child`: one id), Tabs (`tabs`:
[{"title", "child"}]), Modal (`trigger`: id of a Text, `content`: id of a part that the user
opens), Text (`text`, `variant`: h1 to h5, body or caption), Divider, Image (`url`,
`description`), Video and AudioPlayer (`url`, `description`), Button (`child`: id of a Text,
`variant`: primary, `action`: {"event": {"name": "...", "context": {...}}}), TextField (`label`,
`value`, `variant`: shortText, longText, number or obscured), CheckBox (`label`, `value`),
ChoicePicker (`label`, `value`, `options`: [{"label", "value"}], `variant`: mutuallyExclusive or
multipleSelection, `filterable`), Slider (`label`, `value`, `min`, `max`, `steps`),
DateTimeInput (`label`, `value`, `enableDate`, `enableTime`), Table (`columns`: [{"key",
"label"}], `rows`: a list of objects), BarChart, LineChart, AreaChart, PieChart, DonutChart,
RadarChart, HeatmapChart and ScatterChart (`title`, `unit`, `data`: a list of objects, whose
first key names the point and whose others hold numbers), GaugeChart (`title`, `unit`, `value`,
`min`, `max`).

{"@path": "/name"} in place of a value reads it from `data`, and an input writes there. Bind
the `value` of every input, and name the same paths in the `context` of the button, or you do
not get what the user typed. `"@checks": [{"condition": {"@call": "required", "args":
{"value": {"@path": "/name"}}}, "message": "Give a name"}]` checks an input.

A pressed button starts your next run with a message "A2UI user action:" and its event."""

CATALOG_TOOL_DESCRIPTION = """\
Show an interactive card to the user, with charts, tables, forms and other widgets.

"""
"""Stands before the catalog in the description of the tool."""

_FAILED = "a2ui_recovery_exhausted"
_USER_INPUT = "userInput"
_FUNCTION_ANSWER = "functionAnswer"
_MAX_ID = 200
_MAX_LINE = 120
_MAX_NAME = 40
_PICTURE_DATA = re.compile(r"data:image/(png|jpeg|gif|webp);base64,[A-Za-z0-9+/=]+")
_URL_SIGNS = "%/:?#@!$&'*+,;=~-._"
_CHILD_KEYS = ("child", "content", "header", "body", "footer", "trigger", "children")
_SKIPPED_KEYS = frozenset(
    [
        "id",
        "component",
        "weight",
        "accessibility",
        "checks",
        "variant",
        "align",
        "justify",
        "gap",
        "style",
        "color",
        "icon",
        "width",
        "height",
        "size",
        "catalogId",
    ]
)
_TABLE_KEYS = frozenset(["columns", "rows", "data", "labels", "series", "categories"])
_CHART_KEYS = _TABLE_KEYS | {"unit", "stacked", "horizontal"}
_GAUGE_KEYS = frozenset(["value", "min", "max", "unit"])
_MOST_COLUMNS = 6
_MOST_PROBLEMS = 10
_PICTURE_KEY = re.compile(r"(?i)(logo|image|avatar|icon|picture|photo|thumbnail)")
_NAME_KEYS = ("title", "label", "heading", "name", "caption")


@dataclass(frozen=True, kw_only=True)
class A2UI:
    """Lets the agent draw interfaces in the chat, such as a form or a table.

    Example:
        ```python
        web.run("http://127.0.0.1:8000/", a2ui=A2UI())
        ```
    """

    tool: bool = False
    """Whether to offer the agent the tool `render_a2ui`, with which an agent that knows
    nothing of A2UI can draw. Its description is part of every request."""
    picture_hosts: Sequence[str] = ()
    """The servers whose pictures are loaded, such as `images.example.com`. A picture from
    another server is a link, because its address can carry data out of the chat."""
    catalog: Catalog | None = None
    """The widgets of ag-ui-kit that the tool offers, in place of the general components of
    A2UI. Without it, the tool describes those, and an agent that names the catalog of
    ag-ui-kit in its own interface may use every widget."""
    agent_values: bool = False
    """Whether a value and a check of a card may also call a function of the agent, as a
    button can. Each such call starts a run without a message of the user."""

    def __post_init__(self) -> None:
        """Check the servers.

        Raises:
            ValueError: One is an address and not the name of a server.
        """
        check_hosts(self.picture_hosts)


@dataclass(frozen=True, kw_only=True)
class UserAction:
    """A pressed button that the agent has to hear of."""

    text: str
    """What the chat shows as the user's message."""
    content: str
    """What the agent receives."""
    kept: str
    """What a saved conversation holds in place of `content`: every password is empty."""


@dataclass
class _Surface:
    """One interface, as the changes so far have made it."""

    id: str
    version: str
    created: dict[str, Any]
    components: dict[str, dict[str, Any]] = field(default_factory=dict)
    data: Any = field(default_factory=dict)
    typed: dict[str, Any] = field(default_factory=dict)
    """The values of the inputs that are not bound to the data, by widget."""
    secret_ids: set[str] = field(default_factory=set)
    """The inputs that hid what the user typed, in any drawing since the last button."""
    secret_paths: set[Path] = field(default_factory=set)
    """The places in the data of those that are bound to it."""
    problems: dict[str, str] = field(default_factory=dict)
    """What is wrong with an input or a button, by widget, since the last click."""
    is_used: bool = False
    """Whether it holds anything that the user gave, which is no mistake of the agent."""

    @property
    def is_v1(self) -> bool:
        return self.version.lstrip("v").startswith("1")

    @property
    def has_secrets(self) -> bool:
        return bool(self.secret_ids or self.secret_paths)

    def without_secrets(self) -> tuple[Any, dict[str, Any]]:
        """Return the data and the typed values, with every password empty."""
        data = deepcopy(self.data)
        for path in self.secret_paths:
            data = write(data, path, "")
        typed = {k: v for k, v in self.typed.items() if k not in self.secret_ids}
        return data, typed


_MISSING: Any = object()


@dataclass
class _Control:
    """A widget that the user acts on, and the component behind it."""

    surface: _Surface
    component: dict[str, Any]
    scope: Scope
    path: Path | None = None
    label: str = ""
    event: dict[str, Any] | None = None
    call: dict[str, Any] | None = None
    """The function that a button calls in place of an event."""
    read: Callable[[Any], Any] = lambda value: value
    """Turns the value of the widget into the one that the agent expects."""
    is_given: bool = False
    """Whether the agent or the user gave it a value."""
    is_widget: bool = False
    """Whether it is a widget of the catalog, whose button sends the answers of all boxes."""
    drawn: Any = _MISSING
    """The value that the channel sends back when the user changes nothing."""

    @property
    def is_button(self) -> bool:
        return self.event is not None or self.call is not None


def new_surface(
    surface_id: str,
    components: list[dict[str, Any]],
    data: dict[str, Any],
    catalog: Catalog | None = None,
) -> list[dict[str, Any]]:
    """Turn the arguments of `render_a2ui` into the changes that make an interface.

    Args:
        surface_id: The id of the interface.
        components: The components.
        data: The data behind them.
        catalog: The widgets that the tool offers, None for the components of A2UI.

    Returns:
        The changes.

    Raises:
        InterfaceError: No component has the id "root", one has no type or names a child that
            is missing, or the components of a catalog do not fit together.
    """
    # Older versions of A2UI put the fields inside, which would draw nothing
    if unnamed := [
        f"{str(component.get('id'))[:80]!r}, field component: expected the name of the "
        'type as text, such as "Text", with the other fields beside it'
        for component in components
        if not _is_text(component.get("component"))
    ]:
        raise InterfaceError(_as_sentence(unnamed))
    if catalog is not None:
        if problems := catalog.problems(components, data):
            raise InterfaceError(_as_sentence(problems))
        return _changes(surface_id, components, data, "1.0", catalogId=catalog.id)
    ids = {
        component.get("id") for component in components if _is_text(component.get("id"))
    }
    if "root" not in ids:
        raise InterfaceError('no component has the id "root"')
    for component in components:
        children = component.get("children", component.get("child"))
        names = children if isinstance(children, list) else [children]
        if isinstance(children, dict):
            names = [children.get("componentId")]
        for name in names:
            if isinstance(name, str) and name not in ids:
                raise InterfaceError(
                    f"{str(component.get('id'))[:80]!r} names the child {name[:80]!r}, "
                    "which is missing"
                )
    # The two versions write a path in different ways, and models mix them up
    is_v1 = re.search(r'"@(path|call|checks)"', json.dumps(components)) is not None
    return _changes(surface_id, components, data, "1.0" if is_v1 else "v0.9")


def _changes(
    surface_id: str,
    components: list[dict[str, Any]],
    data: dict[str, Any],
    version: str,
    **settings: str,
) -> list[dict[str, Any]]:
    """Write the changes that make an interface."""
    name = {"surfaceId": surface_id}
    changes: list[dict[str, Any]] = [
        {"createSurface": name | settings},
        {"updateDataModel": name | {"value": data}},
        {"updateComponents": name | {"components": components}},
    ]
    return [{"version": version, **change} for change in changes]


def _as_sentence(problems: Sequence[str]) -> str:
    """Join what is wrong, so that an agent can correct all of it at once."""
    more = len(problems) - _MOST_PROBLEMS
    shown = "; ".join(problems[:_MOST_PROBLEMS])
    return f"{shown}; and {more} more" if more > 0 else shown


def drawn_by_call(arguments: dict[str, Any]) -> list[dict[str, Any]]:
    """Read the arguments of a call of `render_a2ui` that the agent answered itself.

    Args:
        arguments: The arguments.

    Returns:
        The changes that make the interface, none when the arguments describe none.
    """
    surface_id, components = arguments.get("surfaceId"), arguments.get("components")
    data = arguments.get("data")
    if not isinstance(surface_id, str) or not isinstance(components, list):
        return []
    components = [entry for entry in components if isinstance(entry, dict)]
    try:
        return new_surface(
            surface_id, components, data if isinstance(data, dict) else {}
        )
    except InterfaceError:
        return []


def operations_in(value: Any) -> list[dict[str, Any]] | None:
    """Find the changes to interfaces in the result of a tool.

    Args:
        value: The result, parsed or as text.

    Returns:
        The changes, or None for any other result.
    """
    if isinstance(value, str) and OPERATIONS in value and not is_too_deep(value):
        try:
            value = load_json(value)
        except ValueError:
            return None
    operations = value.get(OPERATIONS) if isinstance(value, dict) else None
    if not isinstance(operations, list):
        return None
    return [entry for entry in operations if isinstance(entry, dict)]


def has_failed(value: Any) -> bool:
    """Tell whether the result of a tool says that no interface could be made.

    Args:
        value: The parsed result.

    Returns:
        True for the result that AG-UI's adapters send after their last attempt.
    """
    return isinstance(value, dict) and value.get("code") == _FAILED


def surface_of(operation: dict[str, Any]) -> str:
    """Return the id of the interface that a change is about.

    Args:
        operation: The change.

    Returns:
        The id, or an empty text.
    """
    for value in operation.values():
        if isinstance(value, dict) and isinstance(value.get("surfaceId"), str):
            return str(value["surfaceId"])
    return ""


def shown_text(content: str) -> str | None:
    """Return what the chat shows for a message about a pressed button.

    Args:
        content: The text of a message of the user.

    Returns:
        The words, empty for a message that the chat does not show, and None for any other
        message.
    """
    if not content.startswith(ACTION_PREFIX):
        return shown_words(content)
    text = content.removeprefix(ACTION_PREFIX)
    try:
        action = {} if is_too_deep(text) else load_json(text)
    except ValueError:
        return None
    if not isinstance(action, dict) or not isinstance(action.get("name"), str):
        return None
    message = action.get("userMessage")
    return message if isinstance(message, str) and message else action["name"]


class Interfaces:
    """The interfaces in one place of the chat."""

    def __init__(
        self,
        options: A2UI,
        labels: Labels,
        *,
        hear: Callable[[str, Any, Any], None] | None = None,
        calls: CardCalls | None = None,
    ) -> None:
        """Start without an interface.

        Args:
            options: What the application allows.
            labels: The texts of the interface.
            hear: Takes the calls and the answers of the agent: the name of the message,
                its content, and the data of its interface or None.
            calls: The calls of the interfaces that these ones take the place of.
        """
        self._hear = hear
        self.calls = calls or CardCalls(options.catalog, options.agent_values)
        """The functions that the interfaces have called."""
        self._options = options
        self._labels = labels
        self._surfaces: dict[str, _Surface] = {}
        self._controls: dict[str, _Control] = {}
        # Whether something was pressed since the last drawing
        self._is_pressed = False

    def __contains__(self, surface_id: str) -> bool:
        """Tell whether one of the interfaces has this id."""
        return surface_id in self._surfaces

    def apply(
        self, operations: Iterable[dict[str, Any]], *, is_saved: bool = False
    ) -> None:
        """Take changes of the agent.

        Args:
            operations: The changes, in order. One that is not known is left out.
            is_saved: Whether they come from `operations`, with what the user typed.

        Raises:
            InterfaceError: An interface is too large.
        """
        # An agent may draw the same interface again with a later list, as Google ADK does
        made: set[str] = set()
        for operation in operations:
            self._apply(operation, is_saved, made)
        parts = [*map(vars, self._surfaces.values()), self.calls.answers]
        text = json.dumps(parts, default=str)
        if len(text) > MAX_SURFACE_SIZE:
            raise InterfaceError("the description of the interface is too large")

    @property
    def has_events(self) -> bool:
        """Whether the last drawing has a button that tells the agent something."""
        return any(control.event is not None for control in self._controls.values())

    def data_of(self, surface_id: str) -> Any:
        """Return the data of an interface.

        Args:
            surface_id: The interface.

        Returns:
            The data, or None when there is no such interface.
        """
        surface = self._surfaces.get(surface_id)
        return None if surface is None else surface.data

    def _apply(self, operation: dict[str, Any], is_saved: bool, made: set[str]) -> None:  # noqa: C901
        surface_id = surface_of(operation)
        if len(surface_id) > _MAX_ID:
            raise InterfaceError("the id of an interface is too long")
        version = str(operation.get("version") or "v0.9")[:20]
        created = operation.get("createSurface")
        if isinstance(created, dict) and surface_id:
            kept = {
                key: created[key]
                for key in ("catalogId", "sendDataModel")
                if isinstance(created.get(key), str | bool)
            }
            is_twice = surface_id in made and surface_id in self._surfaces
            if is_twice and version.lstrip("v").startswith("1"):
                # A2UI 1.0 wants the first one deleted before
                self.calls.fail(
                    "INTEGRITY_ERROR",
                    "createSurface names an interface that is there already. Delete it "
                    "first, or change it with updateComponents",
                    surfaceId=surface_id,
                )
                return
            made.add(surface_id)
            self._surfaces.pop(surface_id, None)
            surface = _Surface(surface_id, version, kept)
            # The user may have left a box with what no card starts with
            surface.is_used = is_saved
            self._surfaces[surface_id] = surface
            if len(self._surfaces) > MAX_SURFACES:
                raise InterfaceError("there are too many interfaces")
            if isinstance(created.get("dataModel"), dict):
                surface.data = deepcopy(created["dataModel"])
            self._add_components(surface, created.get("components"))
            return
        found = self._surfaces.get(surface_id)
        for name in (CALL, ANSWER):
            if name in operation:
                if self._hear is not None:
                    self._hear(name, operation[name], found.data if found else None)
                return
        if found is None:
            return
        if "deleteSurface" in operation:
            del self._surfaces[surface_id]
        elif isinstance(update := operation.get("updateComponents"), dict):
            self._add_components(found, update.get("components"))
        elif isinstance(update := operation.get("updateDataModel"), dict):
            path = update.get("path")
            found.data = write(
                found.data,
                path_of("/" + path if isinstance(path, str) else "/", Scope()),
                deepcopy(update.get("value")),
            )
        elif is_saved and isinstance(update := operation.get(_USER_INPUT), dict):
            found.typed[str(update.get("id"))] = update.get("value")
        elif is_saved and isinstance(update := operation.get(_FUNCTION_ANSWER), dict):
            self.calls.answers[str(update.get("key"))] = update.get("value")

    def _add_components(self, surface: _Surface, components: Any) -> None:
        for component in components if isinstance(components, list) else []:
            if not isinstance(component, dict):
                continue
            name = component.get("id")
            if isinstance(name, str) and isinstance(component.get("component"), str):
                if len(name) > _MAX_ID:
                    raise InterfaceError("the id of a component is too long")
                surface.components[name] = component
        if len(surface.components) > MAX_COMPONENTS:
            raise InterfaceError(
                f"the interface has more than {MAX_COMPONENTS} components"
            )

    def operations(self) -> list[dict[str, Any]]:
        """Write the interfaces as they are now, to keep them.

        Returns:
            The changes that make them again, without the passwords that the user typed.
        """
        made: list[dict[str, Any]] = []
        for surface in self._surfaces.values():
            name = {"surfaceId": surface.id}
            data, typed = surface.without_secrets()
            changes: list[dict[str, Any]] = [
                {"createSurface": name | surface.created},
                {
                    "updateComponents": name
                    | {"components": list(surface.components.values())}
                },
                {"updateDataModel": name | {"value": data}},
                *(
                    {_USER_INPUT: name | {"id": key, "value": value}}
                    for key, value in typed.items()
                ),
            ]
            made += [{"version": surface.version, **change} for change in changes]
        made += [{_FUNCTION_ANSWER: answer} for answer in self.calls.saved_answers()]
        return made

    def draw(self) -> Card | None:
        """Turn the interfaces into a card.

        Returns:
            The card, or None while there is nothing to see.

        Raises:
            InterfaceError: An interface is too deep or draws too much, or a component of
                the catalog has a mistake.
        """
        if self._is_pressed:
            self._is_pressed = False
            for surface in self._surfaces.values():
                surface.secret_ids.clear()
                surface.secret_paths.clear()
        controls: dict[str, _Control] = {}
        self._controls = {}
        self.calls.has_waited = False
        drawing = _Drawing(self._options, self._labels, controls, self.calls)
        groups = [drawing.surface(surface) for surface in self._surfaces.values()]
        if drawing.mistakes:
            raise InterfaceError(_as_sentence(drawing.mistakes))
        widgets = _merged(_divided([group for group in groups if group]))
        if self.calls.has_waited:
            words = self._labels.function_waiting
            widgets.append(Text(text=words, style="muted"))
        self._controls = controls
        card = Card(widgets=widgets)
        return card if widgets else None

    def act(
        self, widget_id: str, values: dict[str, Any]
    ) -> UserAction | CardCall | None:
        """Take what the user typed and pressed.

        A password is forgotten at the end, so the user types it again after a failed check.

        Args:
            widget_id: The button that was pressed, or the list that was changed.
            values: The values of all inputs, by widget.

        Returns:
            What to tell the agent, or the Python function to run. None when there is
            nothing to do, when a check failed, which the next `draw` shows, or when a
            check waits for the agent, which `calls.has_waited` says.
        """
        try:
            return self._act(widget_id, values)
        finally:
            for surface in self._surfaces.values():
                surface.data, surface.typed = surface.without_secrets()
            # The same drawing can be pressed again, so it still knows its passwords
            self._is_pressed = True

    def _act(  # noqa: C901
        self, widget_id: str, values: dict[str, Any]
    ) -> UserAction | CardCall | None:
        self.calls.press()
        for surface in self._surfaces.values():
            surface.problems.clear()
            surface.is_used = True
        for key, value in values.items():
            control = self._controls.get(key)
            if control is None or control.is_button:
                continue
            if value == control.drawn:
                # The widget may show less than the value holds, such as a time zone
                continue
            read = control.read(value)
            if control.path is None:
                control.surface.typed[key] = read
            else:
                control.surface.data = write(control.surface.data, control.path, read)
        pressed = self._controls.get(widget_id)
        if pressed is None or not pressed.is_button:
            return None
        # One limit for the whole click, however many inputs have a pattern
        work = Work()
        passes = self._passes(widget_id, pressed, work)
        if passes and self._options.agent_values:
            # What the button sends may need an answer of the agent first
            read = self._reader(pressed.surface, work)
            for value in _sent_by(pressed).values():
                _or_none(read, value, pressed.scope)
        if self.calls.has_waited:
            pressed.surface.problems.clear()
            return None
        if not passes:
            return None
        if pressed.call is not None:
            return self._called(widget_id, pressed, pressed.call, work)
        return self._action(pressed, pressed.event or {}, work, values)

    def _own(self, surface: _Surface, *, asks: bool = True) -> OwnFunctions:
        """Return what runs the functions of the application for an interface."""
        return self.calls.reader(
            surface.id,
            surface.created.get("catalogId"),
            is_v1=surface.is_v1,
            has_secrets=surface.has_secrets,
            asks=asks,
        )

    def _reader(self, surface: _Surface, work: Work, data: Any = _MISSING) -> Values:
        """Return what reads the values of an interface, or of its data without passwords."""
        is_public = data is not _MISSING
        return Values(
            data if is_public else surface.data,
            is_v1=surface.is_v1,
            work=work,
            own=self._own(surface, asks=not is_public),
        )

    def _called(
        self, widget_id: str, pressed: _Control, call: dict[str, Any], work: Work
    ) -> UserAction | CardCall:
        """Prepare the function of a button: ours, or a message for the one of the agent."""
        surface = pressed.surface
        name, catalog_id = _named(call, surface)
        written = _sent_by(pressed)

        def arguments(values: Values) -> dict[str, Any]:
            return {
                key: _or_none(values, value, pressed.scope)
                for key, value in written.items()
            }

        given = arguments(self._reader(surface, work))
        function = self.calls.find(name, catalog_id)
        if function is not None:
            return CardCall(widget_id, surface.id, function, given)
        asked = self.calls.ask(name, given, str(catalog_id), surface.id)
        asked.widget_id, asked.is_sent = widget_id, True
        body = asked.message["callAgentFunction"]
        public = arguments(self._reader(surface, work, surface.without_secrets()[0]))
        kept = {"callFunction": {**body["callFunction"], "args": public}}
        kept_message = {**asked.message, "callAgentFunction": {**body, **kept}}
        text = pressed.label or name
        return UserAction(
            text=text,
            content=write_messages([asked.message], text),
            kept=write_messages([kept_message], text),
        )

    def _passes(self, widget_id: str, pressed: _Control, work: Work) -> bool:
        """Check the button and the inputs whose values it sends."""
        surface = pressed.surface
        values = self._reader(surface, work)
        # The card shows and keeps the message of a check, which may name any value
        public = surface.without_secrets()[0]
        shown = self._reader(surface, work, public)
        sent = _bindings(_sent_by(pressed), values, pressed.scope)
        if surface.created.get("sendDataModel") is True:
            # The empty path stands for all of the data
            sent.append(())
        for key, control in self._controls.items():
            if key != widget_id:
                path = control.path
                if control.surface is not surface or control.is_button:
                    continue
                work.count(len(sent))
                # A button of the catalog sends the answers of all boxes, and one such as
                # Cancel checks none
                has_checks = pressed.component.get("checks") is not False
                is_sent = pressed.is_widget and control.is_widget and has_checks
                if path is not None and not is_sent:
                    is_sent = any(
                        path[: len(p)] == p or p[: len(path)] == path for p in sent
                    )
                if not is_sent:
                    continue
            problem = self._problem(control, values, shown, work)
            if problem:
                surface.problems[key] = problem
        return not surface.problems

    def _problem(
        self, control: _Control, values: Values, shown: Values, work: Work
    ) -> str:
        """Return why a check of a component fails, or an empty text.

        Args:
            control: The component.
            values: The values that the check reads.
            shown: The same without the passwords, for the text of the check.
            work: Counts what the check costs.
        """
        component, scope = control.component, control.scope
        rules = component.get("@checks", component.get("checks"))
        unnamed = fill(self._labels.value_invalid, field=control.label)
        for rule in rules if isinstance(rules, list) else []:
            if not isinstance(rule, dict):
                continue
            try:
                if is_true(values.value(rule.get("condition", rule), scope)):
                    continue
                result = shown.value(rule.get("condition", rule), scope)
            except (UnknownFunctionError, PatternError):
                # The agent checks the value itself, and the user is not held up
                continue
            given = result.get("message") if isinstance(result, dict) else None
            text = shown.text(rule.get("message"), scope)
            return text or (given if isinstance(given, str) else "") or unnamed
        pattern = component.get("validationRegexp")
        if isinstance(pattern, str) and control.path is not None:
            value = values.get(control.path)
            try:
                if value and not matches(pattern, as_words(value), work.steps):
                    return unnamed
            except PatternError:
                return ""
        return ""

    def _answers(
        self, surface: _Surface, given: dict[str, Any], *, has_secrets: bool
    ) -> dict[str, Any]:
        """Return the answer of every box of the catalog, by the id of its component."""
        found: dict[str, Any] = {}
        for key, control in self._controls.items():
            if not control.is_widget or control.surface is not surface:
                continue
            if key in given and not control.is_button:
                name = "/".join([control.component["id"], *control.scope.path])
                is_empty = key in surface.secret_ids and not has_secrets
                found[name] = "" if is_empty else given[key]
        return found

    def _action(
        self,
        pressed: _Control,
        event: dict[str, Any],
        work: Work,
        given_values: dict[str, Any],
    ) -> UserAction:
        """Write the message about a pressed button."""
        surface = pressed.surface
        public = surface.without_secrets()[0]
        shown = self._reader(surface, work, public)
        message = shown.text(event.get("userMessage"), pressed.scope)
        text = message or pressed.label or str(event["name"])
        given = event.get("context")
        context = given if isinstance(given, dict) else {}
        timestamp = datetime.now(UTC).isoformat(timespec="seconds")

        def written(data: Any, *, has_secrets: bool) -> str:
            values = self._reader(surface, work, data)
            answers: dict[str, Any] = {}
            if pressed.is_widget:
                answers = self._answers(surface, given_values, has_secrets=has_secrets)
            action: dict[str, Any] = {
                "name": event["name"],
                "surfaceId": surface.id,
                "sourceComponentId": pressed.component["id"],
                "context": answers
                | {
                    key: _or_none(values, value, pressed.scope)
                    for key, value in context.items()
                },
                "timestamp": timestamp,
                "userMessage": text,
            }
            if surface.created.get("sendDataModel") is True:
                action["dataModel"] = data
            return ACTION_PREFIX + json.dumps(action, ensure_ascii=False)

        return UserAction(
            text=text,
            content=written(surface.data, has_secrets=True),
            kept=written(public, has_secrets=False),
        )


def _or_none(values: Values, value: Any, scope: Scope) -> Any:
    """Work out a value, None when it needs a function that is not known."""
    try:
        return values.value(value, scope)
    except (UnknownFunctionError, PatternError):
        return None


def _sent_by(pressed: _Control) -> dict[str, Any]:
    """Return the values that a button sends: the context of its event, or the arguments."""
    given = pressed.call.get("args") if pressed.call else None
    if pressed.event is not None:
        given = pressed.event.get("context")
    return given if isinstance(given, dict) else {}


def _named(call: dict[str, Any], surface: _Surface) -> tuple[str, Any]:
    """Return the name of a called function, empty for none, and its catalog."""
    name = call.get("@call")
    if name is None and not surface.is_v1:
        name = call.get("call")
    catalog_id = call.get("catalogId", surface.created.get("catalogId"))
    return (name if isinstance(name, str) else ""), catalog_id


def _bindings(value: Any, values: Values, scope: Scope) -> list[Path]:
    """List the paths that a value reads."""
    path = values.binding(value, scope)
    if path is not None:
        return [path]
    inner: Iterable[Any] = ()
    if isinstance(value, dict):
        inner = value.values()
    elif isinstance(value, list):
        inner = value
    return [found for entry in inner for found in _bindings(entry, values, scope)]


class _Drawing:
    """One drawing of all interfaces of a place."""

    def __init__(
        self,
        options: A2UI,
        labels: Labels,
        controls: dict[str, _Control],
        calls: CardCalls,
    ) -> None:
        self._calls = calls
        self._options = options
        self._labels = labels
        self._controls = controls
        self._work = Work()
        self._parts = 0
        self.mistakes: list[str] = []
        """What is wrong with the components of the catalog, for the agent."""
        # A card holds three levels, and what lies deeper is drawn without a container
        self._level = 1
        self._seen: set[tuple[str, Path]] = set()
        self._surface: _Surface
        self._values: Values

    def surface(self, surface: _Surface) -> list[Any]:
        """Draw one interface from its root."""
        self._seen = set()
        self._surface = surface
        self._values = Values(
            surface.data,
            is_v1=surface.is_v1,
            work=self._work,
            own=self._calls.reader(
                surface.id,
                surface.created.get("catalogId"),
                is_v1=surface.is_v1,
                has_secrets=surface.has_secrets,
            ),
        )
        return self._draw("root", Scope(), 0)

    def _count(self, parts: int = 1) -> None:
        self._parts += parts
        if self._parts > MAX_DRAWN_PARTS:
            raise InterfaceError(f"the interface has more than {MAX_DRAWN_PARTS} parts")

    def _draw(self, name: Any, scope: Scope, depth: int) -> list[Any]:
        """Draw a component and what is inside it."""
        component = self._surface.components.get(name) if _is_text(name) else None
        # A component that names itself as its child is drawn once
        if component is None or (name, scope.path) in self._seen:
            return []
        self._seen.add((name, scope.path))
        if depth > MAX_SURFACE_DEPTH:
            raise InterfaceError("the interface is nested too deep")
        self._count()
        catalog = self._catalog_of(component)
        if catalog is not None:
            return self._widget(catalog, component, scope, depth)
        kind = component["component"]
        draw = _KNOWN.get(kind)
        if draw is None:
            return self._unknown(component, scope, depth)
        return draw(self, component, scope, depth)

    def _text(self, component: dict[str, Any], key: str, scope: Scope) -> str:
        return self._values.text(component.get(key), scope)

    def _value(self, component: dict[str, Any], key: str, scope: Scope) -> Any:
        return _or_none(self._values, component.get(key), scope)

    # Components of the catalog of ag-ui-kit

    def _catalog_of(self, component: dict[str, Any]) -> Catalog | None:
        """Return the catalog of a component when it is one with widgets."""
        name = component.get("@catalogId", self._surface.created.get("catalogId"))
        catalog = self._options.catalog
        if catalog is not None and name == catalog.id:
            return catalog
        return _ALL_WIDGETS if catalog is None and name == CATALOG_ID else None

    def _mistake(
        self,
        component: dict[str, Any],
        place: str,
        expected: str,
        given: Any = _MISSING,
    ) -> None:
        """Remember what an agent has to correct: the place, what it takes and what it has."""
        name = f"{component['id'][:80]!r} ({component['component'][:80]})"
        text = f"{name}, field {place[:80]}: {expected}"
        if given is not _MISSING:
            written = as_words(given) if given is not None else "null"
            text += f", not {written[:80]!r}"
        self.mistakes.append(text)

    def _widget(  # noqa: C901
        self, catalog: Catalog, component: dict[str, Any], scope: Scope, depth: int
    ) -> list[Any]:
        """Draw a widget from the fields that the agent wrote."""
        name = component["component"]
        if name == ROOT:
            if component["id"] != "root":
                self._mistake(
                    component, "component", 'only the entry with the id "root" is one'
                )
                return []
            (widgets,) = self._held(catalog, component, scope, depth) or [[]]
            return widgets
        kind = catalog.find(name)
        if kind is None:
            names = ", ".join(catalog.names())
            self._mistake(component, "component", f"expected one of {names}", name)
            return []
        is_level = issubclass(kind, Group) and kind.is_level
        if is_level and self._level >= MOST_LEVELS:
            reason = (
                "is inside two other containers, and a card has no room for a third"
            )
            self._mistake(component, "component", reason)
            return []
        fields, waiting = self._values_of(component, scope)
        notes: list[Any] = []
        if issubclass(kind, Group):
            with self._inside(is_level):
                held = self._held(catalog, component, scope, depth)
            if held is None:
                return []
            if name == "Actions":
                # It takes no text, so what stands below a button or a box follows it
                notes = [w for w in held[0] if isinstance(w, Text)]
                held = [[w for w in held[0] if not isinstance(w, Text)]]
            fields |= _with_children(name, component, held)
        control = self._control_of(kind, component, scope, fields)
        widget = self._built(catalog, kind, component, fields, waiting)
        if widget is None:
            return []
        self._count_words(fields)
        if control is not None and isinstance(widget, Box):
            return self._box(widget, getattr(widget, "value", None))
        if control is not None:
            return self._with_problem(widget.id, widget)
        return [*self._allowed(component, widget), *notes]

    def _held(
        self, catalog: Catalog, component: dict[str, Any], scope: Scope, depth: int
    ) -> list[list[Any]] | None:
        """Draw the children, one list for each group, or return None after a mistake."""
        allowed = catalog.children(component["component"])
        place = child_field(component["component"])
        groups: list[list[Any]] = []
        for group in child_lists(component):
            if not isinstance(group, list | dict):
                given = "nothing" if group is None else group
                self._mistake(component, place, "expected a list of ids", given)
                return None
            widgets: list[Any] = []
            for name, inner in self._children(group, scope):
                child = self._surface.components.get(name) if _is_text(name) else None
                kind = child["component"] if child else ""
                if (
                    child
                    and self._catalog_of(child) is catalog
                    and catalog.find(kind)
                    and kind not in allowed
                ):
                    names = ", ".join(allowed)
                    self._mistake(
                        component, place, f"holds only {names}", f"{name}: {kind}"
                    )
                    continue
                widgets += self._draw(name, inner, depth + 1)
            groups.append(widgets)
        return groups

    def _values_of(
        self, component: dict[str, Any], scope: Scope
    ) -> tuple[dict[str, Any], set[str]]:
        """Work out the fields, and name those whose data has not come yet."""
        fields: dict[str, Any] = {}
        waiting: set[str] = set()
        held = child_field(component["component"])
        for key, raw in component.items():
            if key in ("id", "component", held) or key.startswith("@"):
                continue
            if key == "action" and component["component"] == "Button":
                continue
            try:
                value = self._values.value(raw, scope)
            except (UnknownFunctionError, PatternError) as error:
                self._mistake(component, key, str(error))
                continue
            if value is None and raw is not None:
                waiting.add(key)
            else:
                fields[key] = value
        return fields, waiting

    def _control_of(
        self,
        kind: type[Model],
        component: dict[str, Any],
        scope: Scope,
        fields: dict[str, Any],
    ) -> _Control | None:
        """Prepare a button or a box: its id, its event and what the user gave."""
        if not issubclass(kind, Button | Box):
            return None
        label = as_words(fields.get("label"))[:_MAX_ID]
        control = _Control(self._surface, component, scope, label=label, is_widget=True)
        fields["id"] = widget_id = self._add(control)
        if issubclass(kind, Button):
            action = component.get("action", {"event": {"name": component["id"]}})
            control.call = self._call_in(action)
            if control.call is not None:
                return control
            event = action.get("event") if isinstance(action, dict) else None
            if not isinstance(event, dict) or not isinstance(event.get("name"), str):
                expected = 'expected {"event": {"name": ...}}'
                if self._options.catalog and self._options.catalog.functions:
                    expected += ' or {"functionCall": {"@call": ...}} with a function'
                self._mistake(component, "action", expected, action)
            control.event = event if isinstance(event, dict) else {"name": ""}
            return control
        if issubclass(kind, PasswordInput):
            self._surface.secret_ids.add(widget_id)
            return control
        control.path = self._values.binding(component.get("value"), scope)
        if control.path is None and widget_id in self._surface.typed:
            fields["value"] = self._surface.typed[widget_id]
        control.is_given = fields.get("value") is not None
        return control

    def _built(
        self,
        catalog: Catalog,
        kind: type[Model],
        component: dict[str, Any],
        fields: dict[str, Any],
        waiting: set[str],
    ) -> Any:
        """Build a widget, or say what is wrong with its fields and return None."""
        given = {key: value for key, value in fields.items() if key != "type"}
        try:
            return kind.model_validate(given)
        except ValidationError as error:
            mistakes = error.errors(include_url=False)
        if self._surface.is_used and "value" in given:
            # The user can leave a box with something that no card starts with
            del given["value"]
            return self._built(catalog, kind, component, given, waiting)
        for mistake in mistakes:
            # A class of a widget is a part of the place, and says nothing to an agent
            place = [str(p) for p in mistake["loc"] if not str(p).startswith("(")]
            if place and place[0] in waiting:
                continue
            expected = mistake["msg"].removeprefix("Value error, ")
            if mistake["type"] == "extra_forbidden":
                takes = ", ".join(catalog.fields(component["component"]))
                expected = f"there is no such field. It takes {takes}"
                self._mistake(component, ".".join(place), expected)
            elif mistake["type"] == "missing":
                self._mistake(component, ".".join(place), "is missing")
            elif not place:
                self._mistake(component, "(all)", expected)
            else:
                self._mistake(component, ".".join(place), expected, mistake["input"])
        return None

    def _count_words(self, value: Any) -> None:
        """Count what a widget shows, as the values of A2UI's own components are."""
        if isinstance(value, dict):
            value = list(value.values())
        if isinstance(value, list):
            self._work.count(len(value))
            for entry in value:
                self._count_words(entry)
        elif isinstance(value, str):
            self._work.count(len(value))

    def _allowed(self, component: dict[str, Any], widget: Any) -> list[Any]:
        """Put a link in the place of a picture, a film or a sound of any other server."""
        if isinstance(widget, Links):
            for number, link in enumerate(widget.items):
                if not web_address(link.url):
                    place = f"items.{number}.url"
                    self._mistake(
                        component, place, "is no address of a web page", link.url
                    )
            return [widget]
        if isinstance(widget, Image | Gallery):
            pictures = widget.images if isinstance(widget, Gallery) else [widget]
            if all(self._may_load(one.url, is_picture=True) for one in pictures):
                return [widget]
            return [w for one in pictures for w in _link(one.alt, web_address(one.url))]
        if isinstance(widget, Video | Audio) and not self._may_load(widget.url):
            return _link(widget.title, web_address(widget.url))
        return [widget]

    def _may_load(self, url: str, *, is_picture: bool = False) -> bool:
        """Tell whether a browser may ask for an address without a click."""
        if is_picture and _PICTURE_DATA.fullmatch(url):
            return True
        address = web_address(url)
        return (
            bool(address) and urlsplit(address).hostname in self._options.picture_hosts
        )

    # Components that hold others

    @contextmanager
    def _inside(self, is_container: bool = True) -> Iterator[None]:
        """Draw what a container holds, one level deeper in the card."""
        self._level += is_container
        try:
            yield
        finally:
            self._level -= is_container

    def _children(self, value: Any, scope: Scope) -> list[tuple[Any, Scope]]:
        """List the children, one for each entry of the data with a template."""
        if isinstance(value, str):
            return [(value, scope)]
        if isinstance(value, list):
            return [(entry, scope) for entry in value]
        if isinstance(value, dict) and isinstance(value.get("path"), str):
            path = path_of(value["path"], scope)
            entries = self._values.get(path)
            if isinstance(entries, list):
                return [
                    (value.get("componentId"), Scope((*path, str(number)), number))
                    for number in range(min(len(entries), MAX_DRAWN_PARTS + 1))
                ]
        return []

    def _groups(
        self, component: dict[str, Any], scope: Scope, depth: int
    ) -> list[list[Any]]:
        value = component.get("children", component.get("child"))
        groups = [
            self._draw(name, inner, depth + 1)
            for name, inner in self._children(value, scope)
        ]
        return [group for group in groups if group]

    def _column(self, component: dict[str, Any], scope: Scope, depth: int) -> list[Any]:
        groups = self._groups(component, scope, depth)
        is_list = component["component"] == "List"
        if is_list and len(groups) > 1 and all(_is_line(group) for group in groups):
            is_ordered = component.get("listStyle") == "ordered"
            lines = [
                f"{f'{number}.' if is_ordered else '-'} {_item(group[0].text)}"
                for number, group in enumerate(groups, start=1)
            ]
            return [Markdown(text="\n".join(lines))]
        return self._joined(component, groups)

    def _labelled(self, widgets: list[Any]) -> Any:
        """Give an input without a label the words beside it, or return None."""
        if len(widgets) != 2 or not _words_of(widgets[0]):
            return None
        words, box = _words_of(widgets[0]), widgets[1]
        if not isinstance(box, Box) or not words:
            return None
        control = self._controls[box.id]
        if not box.label or control.label != tool_label(control.component["id"]):
            return None
        control.label = words
        return box.model_copy(update={"label": words})

    def _joined(self, component: dict[str, Any], groups: list[list[Any]]) -> list[Any]:
        """Put groups below each other, with lines between cards and repeated parts."""
        children = component.get("children")
        kinds = [
            self._surface.components.get(name, {}).get("component", "Text")
            for name in (children if isinstance(children, list) else [])
            if _is_text(name)
        ]
        has_cards = any(kind == "Card" or kind not in _KNOWN for kind in kinds)
        is_repeated = isinstance(children, dict)
        if (is_repeated or has_cards) and any(len(group) > 1 for group in groups):
            return _divided(groups)
        return [widget for group in groups for widget in group]

    def _row(self, component: dict[str, Any], scope: Scope, depth: int) -> list[Any]:
        """Draw children beside each other: as one line, as fields or as columns."""
        value = component.get("children", component.get("child"))
        children = self._children(value, scope)
        has_room = self._level < MOST_LEVELS and 1 < len(children) <= _MOST_COLUMNS
        groups: list[list[Any]] = []
        weights: list[Any] = []
        with self._inside(has_room):
            for name, inner in children:
                if group := self._draw(name, inner, depth + 1):
                    groups.append(group)
                    weights.append(self._surface.components[name].get("weight"))
        widgets = [widget for group in groups for widget in group]
        line = self._line(groups, widgets)
        if line is not None:
            return line
        if not has_room or len(groups) < 2:
            return self._joined(component, groups)
        numbers = [
            as_number(w) if isinstance(w, int | float) else None for w in weights
        ]
        widths = [n for n in numbers if n is not None and n > 0]
        return [
            Columns(
                columns=[_merged(group) for group in groups],
                widths=widths if len(widths) == len(groups) else None,
            )
        ]

    def _line(self, groups: list[list[Any]], widgets: list[Any]) -> list[Any] | None:  # noqa: C901
        """Draw a row as one line or as fields, or return None when it takes more."""
        if len(widgets) < 2:
            return widgets
        if all(isinstance(widget, Button | Box | Actions) for widget in widgets):
            items: list[Any] = []
            for widget in widgets:
                items += widget.items if isinstance(widget, Actions) else [widget]
            return [Actions(items=items)]
        labelled = self._labelled(widgets)
        if labelled is not None:
            return [labelled]
        pairs = [_pair(group) for group in groups] if len(groups) > 1 else []
        if len(groups) == len(widgets) == 2:
            pairs = [_pair(widgets, in_order=True)]
        if pairs and all(pairs):
            return [Fields(fields=[pair for pair in pairs if pair is not None])]
        if not all(_words_of(widget) for widget in widgets):
            return None
        first, rest = widgets[0], widgets[1:]
        if all(isinstance(widget, Header) for widget in widgets):
            return [Header(text=" ".join(widget.text for widget in widgets))]
        if isinstance(first, Header | Section):
            text = " · ".join(_words_of(widget) for widget in rest)
            if isinstance(first, Header):
                return [Header(text=first.text, subtitle=text)]
            return [Section(title=first.title, text=text)]
        if all(map(_is_caption, widgets)):
            text = " · ".join(_item(widget.text) for widget in widgets)
            return [Text(text=text, style="muted")]
        text = " · ".join(_as_markdown(widget) for widget in widgets)
        # The address of a link takes no room in the line
        if len(re.sub(r"\]\([^)]*\)", "]", text)) <= _MAX_LINE:
            return [Markdown(text=text)]
        return None

    def _tabs(self, component: dict[str, Any], scope: Scope, depth: int) -> list[Any]:
        """Draw tabs, or each of them below its title where the card is too deep for them."""
        has_room = self._level < MOST_LEVELS
        drawn: list[tuple[str, list[Any]]] = []
        tabs = component.get("tabs")
        with self._inside(has_room):
            for tab in tabs if isinstance(tabs, list) else []:
                if isinstance(tab, dict):
                    title = _plain(self._values.text(tab.get("title"), scope)).strip()
                    inner = self._draw(tab.get("child"), scope, depth + 1)
                    if title or inner:
                        drawn.append((title, _merged(inner)))
        if has_room and len(drawn) > 1:
            return [
                Tabs(
                    tabs=[
                        Tab(label=title or str(number), widgets=inner)
                        for number, (title, inner) in enumerate(drawn, start=1)
                    ]
                )
            ]
        widgets: list[Any] = []
        for title, inner in drawn:
            widgets += [Section(title=title), *inner] if title else inner
        return widgets

    def _modal(self, component: dict[str, Any], scope: Scope, depth: int) -> list[Any]:
        """Draw what a window would show as a part that opens below its button's words."""
        title = self._words(component.get("trigger"), scope, depth + 1)
        has_room = bool(title) and self._level < MOST_LEVELS
        with self._inside(has_room):
            inner = self._draw(component.get("content"), scope, depth + 1)
        if has_room and inner:
            return [Collapsible(title=title, widgets=_merged(inner))]
        return [Section(title=title), *inner] if title and inner else inner

    # Components that show something

    def _show_text(
        self, component: dict[str, Any], scope: Scope, depth: int
    ) -> list[Any]:
        text = self._text(component, "text", scope)
        if not text.strip():
            return []
        variant = component.get("variant")
        if variant == "caption":
            return [Text(text=_plain(text), style="muted")]
        level, title = _heading(text.strip())
        if isinstance(variant, str) and re.fullmatch(r"h[1-6]", variant):
            level = int(variant[1])
        if not level or "\n" in text.strip():
            return [Markdown(text=text)]
        words = _plain(title)
        return [Header(text=words) if level <= 3 else Section(title=words)]

    def _title(self, component: dict[str, Any], scope: Scope, _: int) -> list[Any]:
        """Draw a title, which many catalogs have beside those of the basic one."""
        text = self._text(component, "text", scope) or self._text(
            component, "title", scope
        )
        return [Header(text=_plain(text))] if text.strip() else []

    def _divider(self, component: dict[str, Any], _: Scope, __: int) -> list[Any]:
        return [] if component.get("axis") == "vertical" else [Divider()]

    def _icon(self, component: dict[str, Any], scope: Scope, _: int) -> list[Any]:
        """Draw the words that a screen reader has for a sign, if there are any."""
        label = self._spoken(component, scope)
        return [Text(text=label, style="muted")] if label else []

    def _picture(self, component: dict[str, Any], scope: Scope, _: int) -> list[Any]:
        url = self._text(component, "url", scope).strip()
        alt = (
            self._text(component, "description", scope)
            or self._spoken(component, scope)
            or self._labels.image
        )
        if _PICTURE_DATA.fullmatch(url):
            return [Image(url=url, alt=alt)]
        address = web_address(url)
        if address and urlsplit(address).hostname in self._options.picture_hosts:
            return [Image(url=address, alt=alt)]
        is_small = component.get("variant") in ("icon", "avatar", "smallFeature")
        if is_small and alt == self._labels.image:
            # A link to a small sign tells the user nothing
            return []
        return _link(alt, address)

    def _media(self, component: dict[str, Any], scope: Scope, _: int) -> list[Any]:
        """Draw a film or a sound, or a link to it when its server is not a named one."""
        url = web_address(self._text(component, "url", scope).strip())
        label = self._text(component, "description", scope) or self._spoken(
            component, scope
        )
        label = label or urlsplit(url).path.rpartition("/")[2] or url
        if not url or urlsplit(url).hostname not in self._options.picture_hosts:
            return _link(label, url)
        player = Video if component["component"] == "Video" else Audio
        return [player(url=url, title=_plain(label))]

    def _spoken(self, component: dict[str, Any], scope: Scope) -> str:
        """Return the label of a component for a screen reader."""
        given = component.get("@accessibility", component.get("accessibility"))
        if not isinstance(given, dict):
            return ""
        return self._values.text(given.get("label"), scope)

    def _words(self, name: Any, scope: Scope, depth: int) -> str:
        """Return the text of a component and of all inside it, for a button."""
        component = self._surface.components.get(name) if _is_text(name) else None
        if component is None:
            return ""
        if depth > MAX_SURFACE_DEPTH:
            raise InterfaceError("the interface is nested too deep")
        self._count()
        if component["component"] == "Text":
            return _plain(self._text(component, "text", scope)).strip()
        inner = component.get("children", component.get("child"))
        words = [
            self._words(child, place, depth + 1)
            for child, place in self._children(inner, scope)
        ]
        return " ".join(word for word in words if word) or self._spoken(
            component, scope
        )

    # Components that the user acts on

    def _add(self, control: _Control, part: str = "") -> str:
        """Remember a widget, and return its id.

        Args:
            control: The widget.
            part: Which one it is, for a component that has several.
        """
        name: list[Any] = [control.surface.id, control.component["id"]]
        name += control.scope.path
        if part:
            # In a list of its own, so it is never taken for a step of the path
            name.append([part])
        widget_id = f"{WIDGET_PREFIX}{json.dumps(name)}"
        self._controls[widget_id] = control
        return widget_id

    def _field(
        self, component: dict[str, Any], scope: Scope, **more: Any
    ) -> tuple[str, str, Any]:
        """Prepare an input: its id, its label and its value now."""
        label = (
            self._text(component, "label", scope)
            or self._spoken(component, scope)
            or tool_label(component["id"])
        )
        path = self._values.binding(component.get("value"), scope)
        control = _Control(
            self._surface, component, scope, path=path, label=label, **more
        )
        widget_id = self._add(control)
        if path is None and widget_id in self._surface.typed:
            value = self._surface.typed[widget_id]
        else:
            value = self._value(component, "value", scope)
        control.is_given = value is not None
        return widget_id, label, value

    def _box(self, box: Box, first: Any) -> list[Any]:
        """Draw an input, and remember the answer that it gives when nothing changes."""
        control = self._controls[box.id]
        if control.is_given:
            control.drawn = first
        return self._with_problem(box.id, box)

    def _with_problem(self, widget_id: str, widget: Any) -> list[Any]:
        """Draw a widget with what is wrong with it, or what its function returned."""
        problem = self._surface.problems.get(widget_id)
        if problem:
            return [widget, Text(text=problem, style="danger")]
        if self._calls.waits(widget_id):
            words = self._labels.function_waiting
            return [widget, Text(text=words, style="muted")]
        words, is_problem = self._calls.words.get(widget_id, ("", False))
        if not words:
            return [widget]
        return [widget, Text(text=words, style="danger" if is_problem else "normal")]

    def _call_in(self, action: Any) -> dict[str, Any] | None:
        """Return the function that a button may call, or None."""
        call = action.get("functionCall") if isinstance(action, dict) else None
        if not isinstance(call, dict):
            return None
        name, catalog_id = _named(call, self._surface)
        if not name or name.startswith("@") or is_built_in(name):
            return None
        function = self._calls.find(name, catalog_id)
        place = {"surfaceId": self._surface.id}
        if function is not None:
            if function.called_by != "agent":
                return call
            reason = f"{name}: only the agent can call it"
            self._calls.fail("EXPRESSION_ERROR", reason, **place)
            return None
        # The one that has no function of this name asks the agent for it, since A2UI 1.0
        if self._surface.is_v1 and isinstance(catalog_id, str):
            return call
        if self._surface.is_v1:
            reason = f"{name[:80]}: neither the call nor its interface has a catalogId"
            self._calls.fail("CATALOG_ERROR", reason, **place)
        return None

    def _button(self, component: dict[str, Any], scope: Scope, depth: int) -> list[Any]:
        label = self._words(component.get("child"), scope, depth + 1)
        label = label or self._text(component, "label", scope)
        return self._press(component, component.get("action"), label, scope)

    def _press(
        self,
        component: dict[str, Any],
        action: Any,
        label: str,
        scope: Scope,
        part: str = "",
    ) -> list[Any]:
        """Draw a button that tells the agent something, or a link that opens a page."""
        event = action.get("event") if isinstance(action, dict) else None
        own = self._call_in(action)
        name = "" if own is None else _named(own, self._surface)[0]
        if isinstance(event, dict) and isinstance(event.get("name"), str):
            name, own = event["name"], None
        else:
            event = None
        if event is not None or own is not None:
            label = label or tool_label(name) or component["id"]
            control = _Control(
                self._surface,
                component,
                scope,
                label=label[:_MAX_ID],
                event=event,
                call=own,
            )
            widget_id = self._add(control, part)
            is_primary = component.get("variant") == "primary"
            # `act` checks the boxes whose values this button sends, and no others
            button = Button(
                id=widget_id,
                label=label,
                style="primary" if is_primary else "default",
                checks=False,
            )
            return self._with_problem(widget_id, button)
        call = action.get("functionCall") if isinstance(action, dict) else None
        if isinstance(call, dict) and call.get("@call", call.get("call")) == "openUrl":
            arguments = call.get("args")
            url = arguments.get("url") if isinstance(arguments, dict) else None
            address = web_address(self._values.text(url, scope).strip())
            return _link(label or address, address)
        return [Text(text=label, style="muted")] if label else []

    def _text_field(self, component: dict[str, Any], scope: Scope, _: int) -> list[Any]:
        variant = component.get("variant")
        widget_id, label, value = self._field(component, scope)
        if variant == "number":
            number = NumberInput(id=widget_id, label=label, value=as_number(value))
            return self._box(number, number.value)
        placeholder = self._text(component, "placeholder", scope)
        if variant == "obscured":
            control = self._controls[widget_id]
            if control.path is None:
                self._surface.secret_ids.add(widget_id)
            else:
                self._surface.secret_paths.add(control.path)
            # The box is empty whatever the agent gave, so what it holds is always taken
            control.is_given = False
            hidden = PasswordInput(id=widget_id, label=label, placeholder=placeholder)
            return self._box(hidden, None)
        words = as_words(value)
        self._work.count(len(words))
        box = Input(
            id=widget_id,
            label=label,
            value=words,
            placeholder=placeholder,
            multiline=variant == "longText",
        )
        return self._box(box, words)

    def _slider(self, component: dict[str, Any], scope: Scope, _: int) -> list[Any]:
        least = as_number(self._value(component, "min", scope))
        most = as_number(self._value(component, "max", scope))

        def read(value: Any) -> Any:
            number = as_number(value)
            if number is None:
                return None
            number = number if least is None else max(number, least)
            return number if most is None else min(number, most)

        widget_id, label, value = self._field(component, scope, read=read)
        start = 0 if least is None else least
        end = 100 if most is None else most
        if start >= end:
            number = NumberInput(id=widget_id, label=label, value=as_number(value))
            return self._box(number, number.value)
        steps = as_number(self._value(component, "steps", scope))
        # Without steps, a short way still has a hundred places or more
        step = (end - start) / steps if steps and steps > 0 else 1
        if not steps and end - start < 5:
            step = 0.01
        if not 0 < step <= end - start:
            # The agent asked for less than one step, or for more than a number can divide
            step = end - start
        given = as_number(value)
        slider = Slider(
            id=widget_id,
            label=label,
            min=start,
            max=end,
            step=int(step) if step == int(step) else step,
            value=None if given is None else min(max(given, start), end),
        )
        return self._box(slider, slider.value)

    def _date(self, component: dict[str, Any], scope: Scope, _: int) -> list[Any]:
        has_time = component.get("enableTime") is True
        has_date = component.get("enableDate", not has_time) is True
        widget_id, label, value = self._field(component, scope)
        # The box shows no seconds and no time zone
        date, _t, time = as_words(value).replace(" ", "T").partition("T")
        box: DateInput | TimeInput
        if has_time and not has_date:
            box = TimeInput(id=widget_id, label=label)
            text = (time or date)[:5]
        else:
            box = DateInput(id=widget_id, label=label, time=has_time)
            text = f"{date[:10]}T{time[:5]}" if has_time else date[:10]
        # An agent can send anything, and what is no date leaves the box empty
        box = box.model_copy(update={"value": box.answer(text)})
        return self._box(box, box.value)

    def _check_box(self, component: dict[str, Any], scope: Scope, _: int) -> list[Any]:
        widget_id, label, value = self._field(component, scope, read=bool)
        box = Checkbox(id=widget_id, label=label, value=is_true(value))
        return self._box(box, box.value)

    def _choice(self, component: dict[str, Any], scope: Scope, _: int) -> list[Any]:
        is_multiple = component.get("variant") == "multipleSelection"

        def read(value: Any) -> Any:
            if isinstance(value, list):
                return value
            return [] if value in (None, "") else [value]

        widget_id, label, value = self._field(component, scope, read=read)
        options: dict[str, str] = {}
        given = self._value(component, "options", scope)
        for option in given if isinstance(given, list) else []:
            if isinstance(option, dict):
                key = as_words(option.get("value"))
                options.setdefault(key, as_words(option.get("label")) or key)
            elif option is not None:
                options.setdefault(as_words(option), as_words(option))
        self._count(len(options))
        self._work.count(sum(len(k) + len(text) for k, text in options.items()))
        if not options:
            del self._controls[widget_id]
            return [Text(text=label, style="muted")]
        chosen = [as_words(v) for v in (value if isinstance(value, list) else [value])]
        chosen = [key for key in options if key in chosen]
        choice = Select(
            id=widget_id,
            label=label,
            options=[Option(label=text, value=key) for key, text in options.items()],
            multiple=is_multiple,
            value=chosen if is_multiple else next(iter(chosen), None),
            look="list" if component.get("displayStyle") == "checkbox" else None,
            search=component.get("filterable") is True,
        )
        return self._box(choice, choice.value)

    # Components of a catalog that is not known here

    def _unknown(  # noqa: C901
        self, component: dict[str, Any], scope: Scope, depth: int
    ) -> list[Any]:
        """Draw what the properties hold: rows as a table, values as fields, and an action."""
        kind = component["component"]
        name = next(
            (text for key in _NAME_KEYS if (text := self._text(component, key, scope))),
            "",
        )
        table = self._gauge(component, scope, name) or self._table(
            component, scope, name
        )
        widgets: list[Any] = []
        if table is not None:
            widgets.append(table)
        elif name:
            widgets.append(Section(title=_plain(name)))
        drawn = _CHART_KEYS if isinstance(table, Chart) else _TABLE_KEYS
        if isinstance(table, GaugeChart):
            drawn = _GAUGE_KEYS
        fields: list[Field] = []
        buttons: list[Any] = []
        used = {next((k for k in _NAME_KEYS if component.get(k)), "")}
        for key, value in component.items():
            is_drawn = table is not None and key in drawn
            if key in _SKIPPED_KEYS or is_drawn or key in used or key.startswith("@"):
                continue
            if isinstance(value, dict) and (
                "event" in value or "functionCall" in value
            ):
                buttons += self._press(component, value, "", scope, part=key)
                continue
            if key in _CHILD_KEYS and self._is_reference(value):
                for child, place in self._children(value, scope):
                    widgets += self._draw(child, place, depth + 1)
                continue
            shown = self._value(component, key, scope)
            if _PICTURE_KEY.search(key) and isinstance(shown, str) and "/" in shown:
                # The address of a picture tells the user nothing
                continue
            if (
                isinstance(shown, list)
                and shown
                and all(isinstance(entry, dict) for entry in shown)
            ):
                self._count(len(shown))
                widgets.append(self._as_table(shown, None, tool_label(key)))
            elif shown not in (None, "", [], {}) and len(fields) < 50:
                text = as_words(shown)
                if isinstance(shown, list):
                    text = ", ".join(as_words(entry) for entry in shown)
                self._work.count(len(text))
                fields.append(Field(label=tool_label(key), value=text))
        if len(fields) == 1 and len(widgets) == 1 and isinstance(widgets[0], Section):
            # One number with its name, such as "Orders" and "14"
            widgets = [Section(title=widgets[0].title, text=fields[0].value)]
        elif fields:
            widgets.append(Fields(fields=fields))
        return [*widgets, *buttons] or [Text(text=tool_label(kind), style="muted")]

    def _as_table(self, rows: list[Any], columns: Any, caption: str | None) -> Table:
        """Build a table, and count the words that it shows."""
        table = _as_table(rows, columns, caption)
        lines: list[Sequence[object]] = [table.columns, *table.rows]
        for cells in lines:
            self._work.count(
                sum(len(c) if isinstance(c, str) else 1 for c in cells) + len(cells)
            )
        return table

    def _is_reference(self, value: Any) -> bool:
        """Tell whether a property names components."""
        if isinstance(value, dict):
            return "componentId" in value
        names = value if isinstance(value, list) else [value]
        return bool(names) and all(
            _is_text(name) and name in self._surface.components for name in names
        )

    def _gauge(
        self, component: dict[str, Any], scope: Scope, name: str
    ) -> GaugeChart | None:
        """Read a gauge, which has one number in place of rows."""
        value = as_number(self._value(component, "value", scope))
        if "gauge" not in component["component"].lower() or value is None:
            return None
        least = as_number(self._value(component, "min", scope))
        most = as_number(self._value(component, "max", scope))
        start, end = 0 if least is None else least, 100 if most is None else most
        if start >= end:
            return None
        return GaugeChart(
            title=_plain(name) or None,
            value=value,
            min=start,
            max=end,
            unit=_plain(self._text(component, "unit", scope)) or None,
            text=self._spoken(component, scope) or None,
        )

    def _table(
        self, component: dict[str, Any], scope: Scope, name: str
    ) -> Table | Chart | None:
        """Read the rows of a table or of a chart from the usual names of properties."""
        kind = component["component"].lower()
        rows = self._value(component, "rows", scope)
        rows = rows if isinstance(rows, list) else self._value(component, "data", scope)
        columns = self._value(component, "columns", scope)
        labels = self._value(component, "labels", scope)
        labels = labels or self._value(component, "categories", scope)
        if isinstance(labels, list):
            rows = _from_series(labels, self._value(component, "series", scope) or rows)
        if not isinstance(rows, list) or not rows:
            return None
        self._count(len(rows))
        table = self._as_table(rows, columns, _plain(name) or None)
        if not any(word in kind for word in ("chart", "graph", "heatmap")):
            return table
        numbers = [n for n in range(len(table.columns)) if table.is_numeric(n)]
        if not numbers:
            return table
        return _as_chart(
            kind,
            table,
            numbers,
            unit=_plain(self._text(component, "unit", scope)) or None,
            text=self._spoken(component, scope) or None,
            is_stacked=is_true(self._value(component, "stacked", scope)),
            is_lying=is_true(self._value(component, "horizontal", scope)),
        )


_KNOWN: dict[str, Callable[[_Drawing, dict[str, Any], Scope, int], list[Any]]] = {
    "Column": _Drawing._column,
    "List": _Drawing._column,
    "Card": _Drawing._column,
    "Row": _Drawing._row,
    "Tabs": _Drawing._tabs,
    "Modal": _Drawing._modal,
    "Text": _Drawing._show_text,
    "Title": _Drawing._title,
    "Heading": _Drawing._title,
    "Divider": _Drawing._divider,
    "Icon": _Drawing._icon,
    "Image": _Drawing._picture,
    "Video": _Drawing._media,
    "AudioPlayer": _Drawing._media,
    "Button": _Drawing._button,
    "TextField": _Drawing._text_field,
    "Slider": _Drawing._slider,
    "DateTimeInput": _Drawing._date,
    "CheckBox": _Drawing._check_box,
    "ChoicePicker": _Drawing._choice,
}


_ALL_WIDGETS = Catalog()


def _with_children(
    name: str, component: dict[str, Any], held: list[list[Any]]
) -> dict[str, Any]:
    """Return the field of a container with the widgets in the place of their ids."""
    place = child_field(name)
    if name in ("Columns", "Carousel"):
        return {place: held}
    if name == "Tabs":
        return {
            place: [
                {**tab, "widgets": widgets}
                for tab, widgets in zip(component[place], held, strict=True)
            ]
        }
    return {place: held[0]}


def _is_text(value: Any) -> bool:
    return isinstance(value, str)


def _is_line(widgets: list[Any]) -> bool:
    """Tell whether a component is one line of Markdown."""
    return (
        len(widgets) == 1
        and isinstance(widgets[0], Markdown)
        and "\n" not in widgets[0].text.strip()
    )


def _is_caption(widget: Any) -> bool:
    return isinstance(widget, Text) and widget.style == "muted"


def _words_of(widget: Any) -> str:
    """Return the text of a widget that is one line, and an empty one for any other."""
    if isinstance(widget, Header):
        return "" if widget.subtitle else widget.text.strip()
    if isinstance(widget, Section):
        return "" if widget.text else widget.title.strip()
    if _is_caption(widget) or _is_line([widget]):
        return _item(_plain(widget.text))
    return ""


def _pair(widgets: list[Any], *, in_order: bool = False) -> Field | None:
    """Read two short lines as a value with its name, which a caption or a title is.

    With `in_order`, the name has to stand first.
    """
    if len(widgets) != 2 or not all(map(_words_of, widgets)):
        return None
    if any(isinstance(widget, Markdown) and "](" in widget.text for widget in widgets):
        return None
    first, last = widgets
    if _is_caption(last) and not _is_caption(first) and not in_order:
        first, last = last, first
    elif not (
        _is_caption(first)
        or (
            isinstance(first, Section | Markdown) and isinstance(last, Header | Section)
        )
    ):
        return None
    name, value = _words_of(first), _words_of(last)
    if len(name) > _MAX_NAME or len(value) > _MAX_LINE or _is_caption(last):
        return None
    return Field(label=name.removesuffix(":"), value=value)


def _as_markdown(widget: Any) -> str:
    """Write a line as Markdown, in which the signs of a plain text stay as they are."""
    if isinstance(widget, Markdown):
        return _item(widget.text)
    return re.sub(r"([\\`*_\[\]])", r"\\\1", _words_of(widget))


def _item(text: str) -> str:
    """Take the sign of a list from a line that becomes a part of another one."""
    return text.strip().removeprefix("- ")


def _heading(text: str) -> tuple[int, str]:
    """Return the level of a heading in Markdown and its words, or 0 and the text.

    A regular expression would try every way to divide a long row of spaces.
    """
    rest = text.lstrip("#")
    level, words = len(text) - len(rest), rest.strip()
    if not 1 <= level <= 6 or not rest[:1].isspace() or not words:
        return 0, text
    return level, words.rstrip("#").rstrip() or words


def _merged(widgets: list[Any]) -> list[Any]:
    """Make one widget of fields that stand below each other."""
    merged: list[Any] = []
    for widget in widgets:
        if merged and isinstance(widget, Fields) and isinstance(merged[-1], Fields):
            merged[-1] = Fields(fields=[*merged[-1].fields, *widget.fields])
        else:
            merged.append(widget)
    return merged


def _plain(text: str) -> str:
    """Take the signs of bold and italic text away, where only plain text is shown."""
    return re.sub(r"\*\*|__|`|^#{1,6}\s+", "", text)


def _divided(groups: list[list[Any]]) -> list[Any]:
    """Put a line between groups of widgets."""
    widgets: list[Any] = []
    for group in groups:
        widgets += [Divider(), *group] if widgets else group
    return widgets


def web_address(url: str) -> str:
    """Return an address that is safe to show as a link, or an empty text.

    The rules are those of the proposal for A2UI: no other scheme than http and https, no
    name or password before the server, and no sign that a browser reads in its own way.

    Args:
        url: The address, as the agent wrote it.

    Returns:
        The address, or an empty text for any other.
    """
    if len(url) > 2000 or not url.isprintable() or re.search(r"[\s\\]", url):
        return ""
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return ""
    if parts.scheme.lower() not in ("http", "https") or not host or "@" in parts.netloc:
        return ""
    # A browser goes to another name than the one shown: ev%69l.example is evil.example
    if not host.isascii() or "%" in parts.netloc:
        return ""
    # The brackets of an IPv6 address stay, and only there
    end = url.index("//") + 2 + len(parts.netloc)
    server = quote(url[:end], safe=_URL_SIGNS + "[]")
    return server + quote(url[end:], safe=_URL_SIGNS)


def _link(label: str, address: str) -> list[Any]:
    """Draw a link, or its words alone when the address is not a safe one."""
    words = " ".join(re.sub(r"[\[\]\\<>`]", "", label).split())
    if not address:
        return [Text(text=words, style="muted")] if words else []
    return [Markdown(text=f"[{words or 'Link'}]({address})")]


def _from_series(labels: list[Any], series: Any) -> list[dict[str, Any]]:
    """Turn the names of points and one or more rows of numbers into records."""
    if not isinstance(series, list):
        return []
    if not any(isinstance(entry, dict) for entry in series):
        series = [{"data": series}]
    rows: list[dict[str, Any]] = [{"": label} for label in labels]
    for number, entry in enumerate(series[:20], start=1):
        if not isinstance(entry, dict):
            continue
        points = entry.get("data", entry.get("values"))
        name = as_words(entry.get("name") or entry.get("label")) or str(number)
        for row, point in zip(
            rows, points if isinstance(points, list) else [], strict=False
        ):
            row[name] = point
    return rows


def _as_table(rows: list[Any], columns: Any, caption: str | None) -> Table:
    """Build a table from records or from lists of cells."""
    names: dict[str, str] = {}
    for number, column in enumerate(columns if isinstance(columns, list) else []):
        if isinstance(column, dict):
            keys = [column.get(k) for k in ("key", "field", "accessor", "id", "name")]
            key = next((k for k in keys if isinstance(k, str)), str(number))
            title = next(
                (t for k in ("label", "header", "title") if (t := column.get(k))), key
            )
            names[key] = as_words(title)
        else:
            names[as_words(column)] = as_words(column)
    records: list[dict[str, Any]] = []
    for row in rows:
        if isinstance(row, dict):
            records.append(row)
        else:
            cells = row if isinstance(row, list) else [row]
            keys_now = list(names) or [str(n) for n in range(1, len(cells) + 1)]
            records.append(dict(zip(keys_now, cells, strict=False)))
    if not names:
        for record in records:
            for key in record:
                names.setdefault(key, tool_label(key))
    names = dict(list(names.items())[:20]) or {"": ""}
    return Table(
        columns=list(names.values()),
        rows=[[_as_cell(record.get(key)) for key in names] for record in records],
        caption=caption,
    )


def _as_chart(
    kind: str,
    table: Table,
    numbers: list[int],
    *,
    unit: str | None,
    text: str | None,
    is_stacked: bool,
    is_lying: bool,
) -> Chart | Table:
    """Draw the rows as the chart that the name of a component asks for.

    The first column names the points, and each column of numbers is a series. A pie shows the
    first of them, and a scatter chart sets the second against the first.
    """
    shared: dict[str, Any] = {"title": table.caption, "unit": unit, "text": text}
    if "scatter" in kind or "bubble" in kind:
        return _as_points(table, numbers, shared) or table
    labels = [as_words(row[0]) for row in table.rows]
    rows = [[_in_chart(row[n]) for row in table.rows] for n in numbers]
    if "heatmap" in kind:
        return HeatmapChart(
            **shared,
            columns=[table.columns[n] for n in numbers],
            rows=labels,
            values=[[_in_chart(row[n]) for n in numbers] for row in table.rows],
        )
    shared["labels"] = labels
    if "pie" in kind or "donut" in kind or "doughnut" in kind:
        return PieChart(**shared, values=rows[0], ring="pie" not in kind)
    shared["series"] = [
        Series(name=table.columns[n], values=values)
        for n, values in zip(numbers, rows, strict=True)
    ]
    if "radar" in kind and len(labels) > 2:
        return RadarChart(**shared)
    if "line" in kind or "area" in kind:
        return LineChart(**shared, stacked=is_stacked, area="area" in kind)
    return BarChart(**shared, stacked=is_stacked, horizontal=is_lying)


def _in_chart(value: Any) -> float | None:
    """Return a number that a chart takes, and None, a gap, for any other value."""
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    return value if is_number and abs(value) < MOST_NUMBER else None


def _as_points(
    table: Table, numbers: list[int], shared: dict[str, Any]
) -> ScatterChart | None:
    """Set two columns of numbers against each other."""
    if len(numbers) < 2:
        return None
    x, y = numbers[:2]
    pairs = [(as_number(row[x]), as_number(row[y])) for row in table.rows]
    points = [Point(x=a, y=b) for a, b in pairs if a is not None and b is not None]
    return ScatterChart(
        **shared,
        x_label=table.columns[x],
        y_label=table.columns[y],
        series=[PointSeries(name=table.columns[y], points=points)],
    )


def _as_cell(value: Any) -> Any:
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or isinstance(value, str | int | float | bool):
        return value
    return as_words(value)
