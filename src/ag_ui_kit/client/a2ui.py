"""Interfaces that an agent describes with A2UI, drawn as cards of the kit's own widgets.

An agent sends a list of components and the data behind them, and never code. The versions 0.9
and 1.0 of A2UI are read. What the agent sends is not trusted: its size, its depth and the work
of one drawing have limits, and an address has to be one of the web.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Iterable, Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote, urlsplit

from ag_ui_kit.client.a2ui_values import (
    InterfaceError,
    Path,
    Scope,
    UnknownFunctionError,
    Values,
    Work,
    as_number,
    as_words,
    is_true,
    path_of,
    write,
)
from ag_ui_kit.client.json_text import is_too_deep, load_json
from ag_ui_kit.client.labels import Labels, fill, tool_label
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
    BarChart,
    Box,
    Button,
    Card,
    Chart,
    DateInput,
    Divider,
    Field,
    Fields,
    Header,
    Image,
    Input,
    LineChart,
    Markdown,
    NumberInput,
    Option,
    PasswordInput,
    PieChart,
    Section,
    Select,
    Series,
    Table,
    Text,
    TimeInput,
)

ACTIVITY = "a2ui-surface"
"""The type of the activities that hold an interface, as AG-UI's own middleware names it."""

OPERATIONS = "a2ui_operations"
"""The key of the list of changes, in an activity and in the result of a tool."""

TOOL_NAME = "render_a2ui"
"""The tool of the interface, with the name and the arguments of AG-UI's own middleware."""

ACTION_PREFIX = "A2UI user action:\n"
"""Starts the message that tells the agent about a pressed button, as in the middleware."""

TOOL_DESCRIPTION = """\
Show an interactive interface to the user, such as a form, a table or a chart, in A2UI 1.0.

`components` is a flat list. Each entry has a unique `id`, a `component` with its type, and the
properties of the type beside them. One entry has the id "root". Refer to children by id.

Types: Column, Row, List and Card (`children`: ids, or `child`: one id), Text (`text`,
`variant`: h1 to h5, body or caption), Divider, Button (`child`: id of a Text, `variant`:
primary, `action`: {"event": {"name": "...", "context": {...}}}), TextField (`label`, `value`,
`variant`: shortText, longText, number or obscured), CheckBox (`label`, `value`), ChoicePicker
(`label`, `value`, `options`: [{"label", "value"}], `variant`: mutuallyExclusive or
multipleSelection), Slider (`label`, `value`, `min`, `max`), DateTimeInput (`label`, `value`,
`enableDate`, `enableTime`), Table (`columns`: [{"key", "label"}], `rows`: a list of objects),
BarChart, LineChart and PieChart (`title`, `unit`, `data`: [{"label", "value"}]).

{"@path": "/name"} in place of a value reads it from `data`, and an input writes there. Bind
the `value` of every input, and name the same paths in the `context` of the button, or you do
not get what the user typed. `"@checks": [{"condition": {"@call": "required", "args":
{"value": {"@path": "/name"}}}, "message": "Give a name"}]` checks an input.

A pressed button starts your next run with a message "A2UI user action:" and its event."""

_FAILED = "a2ui_recovery_exhausted"
_USER_INPUT = "userInput"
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
_CHART_KEYS = _TABLE_KEYS | {"unit"}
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

    def __post_init__(self) -> None:
        """Check the servers.

        Raises:
            ValueError: One is an address and not the name of a server.
        """
        if isinstance(self.picture_hosts, str):
            raise ValueError('`picture_hosts` takes a list, such as ["example.com"]')  # noqa: TRY004
        for host in self.picture_hosts:
            if not host or "/" in host or ":" in host:
                raise ValueError(
                    f"{host!r} is not the name of a server. Write it as example.com"
                )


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

    @property
    def is_v1(self) -> bool:
        return self.version.lstrip("v").startswith("1")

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
    read: Callable[[Any], Any] = lambda value: value
    """Turns the value of the widget into the one that the agent expects."""
    is_given: bool = False
    """Whether the agent or the user gave it a value."""
    drawn: Any = _MISSING
    """The value that the channel sends back when the user changes nothing."""


def new_surface(
    surface_id: str, components: list[dict[str, Any]], data: dict[str, Any]
) -> list[dict[str, Any]]:
    """Turn the arguments of `render_a2ui` into the changes that make an interface.

    Args:
        surface_id: The id of the interface.
        components: The components.
        data: The data behind them.

    Returns:
        The changes.

    Raises:
        InterfaceError: No component has the id "root", or one has no type or names a child
            that is missing.
    """
    for component in components:
        # Older versions of A2UI put the fields inside, which would draw nothing
        if not _is_text(component.get("component")):
            raise InterfaceError(
                f"{str(component.get('id'))[:80]!r}, field component: expected the name of "
                'the type as text, such as "Text", with the other fields beside it'
            )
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
    version = "1.0" if is_v1 else "v0.9"
    name = {"surfaceId": surface_id}
    changes: list[dict[str, Any]] = [
        {"createSurface": name},
        {"updateDataModel": name | {"value": data}},
        {"updateComponents": name | {"components": components}},
    ]
    return [{"version": version, **change} for change in changes]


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
        The words, or None for any other message.
    """
    if not content.startswith(ACTION_PREFIX):
        return None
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

    def __init__(self, options: A2UI, labels: Labels) -> None:
        """Start without an interface.

        Args:
            options: What the application allows.
            labels: The texts of the interface.
        """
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
        for operation in operations:
            self._apply(operation, is_saved)
        text = json.dumps([vars(s) for s in self._surfaces.values()], default=str)
        if len(text) > MAX_SURFACE_SIZE:
            raise InterfaceError("the description of the interface is too large")

    def _apply(self, operation: dict[str, Any], is_saved: bool) -> None:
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
            self._surfaces.pop(surface_id, None)
            surface = _Surface(surface_id, version, kept)
            self._surfaces[surface_id] = surface
            if len(self._surfaces) > MAX_SURFACES:
                raise InterfaceError("there are too many interfaces")
            if isinstance(created.get("dataModel"), dict):
                surface.data = deepcopy(created["dataModel"])
            self._add_components(surface, created.get("components"))
            return
        found = self._surfaces.get(surface_id)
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
        return made

    def draw(self) -> Card | None:
        """Turn the interfaces into a card.

        Returns:
            The card, or None while there is nothing to see.

        Raises:
            InterfaceError: An interface is too deep, or draws too much.
        """
        if self._is_pressed:
            self._is_pressed = False
            for surface in self._surfaces.values():
                surface.secret_ids.clear()
                surface.secret_paths.clear()
        controls: dict[str, _Control] = {}
        self._controls = {}
        drawing = _Drawing(self._options, self._labels, controls)
        groups = [drawing.surface(surface) for surface in self._surfaces.values()]
        widgets = _merged(_divided([group for group in groups if group]))
        self._controls = controls
        card = Card(widgets=widgets)
        return card if widgets else None

    def act(self, widget_id: str, values: dict[str, Any]) -> UserAction | None:
        """Take what the user typed and pressed.

        A password is forgotten at the end, so the user types it again after a failed check.

        Args:
            widget_id: The button that was pressed, or the list that was changed.
            values: The values of all inputs, by widget.

        Returns:
            What to tell the agent. None when there is nothing to tell, or when a check
            failed, which the next `draw` shows.
        """
        try:
            return self._act(widget_id, values)
        finally:
            for surface in self._surfaces.values():
                surface.data, surface.typed = surface.without_secrets()
            # The same drawing can be pressed again, so it still knows its passwords
            self._is_pressed = True

    def _act(self, widget_id: str, values: dict[str, Any]) -> UserAction | None:
        for surface in self._surfaces.values():
            surface.problems.clear()
        for key, value in values.items():
            control = self._controls.get(key)
            if control is None or control.event is not None:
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
        if pressed is None or pressed.event is None:
            return None
        # One limit for the whole click, however many inputs have a pattern
        work = Work()
        if not self._passes(widget_id, pressed, work):
            return None
        return self._action(pressed, pressed.event, work)

    def _passes(self, widget_id: str, pressed: _Control, work: Work) -> bool:
        """Check the button and the inputs whose values it sends."""
        surface, event = pressed.surface, pressed.event or {}
        values = Values(surface.data, is_v1=surface.is_v1, work=work)
        # The card shows and keeps the message of a check, which may name any value
        public = surface.without_secrets()[0]
        shown = Values(public, is_v1=surface.is_v1, work=work)
        sent = _bindings(event.get("context"), values, pressed.scope)
        if surface.created.get("sendDataModel") is True:
            # The empty path stands for all of the data
            sent.append(())
        for key, control in self._controls.items():
            if key != widget_id:
                path = control.path
                if control.surface is not surface or path is None:
                    continue
                work.count(len(sent))
                if not any(path[: len(p)] == p or p[: len(path)] == path for p in sent):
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

    def _action(
        self, pressed: _Control, event: dict[str, Any], work: Work
    ) -> UserAction:
        """Write the message about a pressed button."""
        surface = pressed.surface
        public = surface.without_secrets()[0]
        shown = Values(public, is_v1=surface.is_v1, work=work)
        message = shown.text(event.get("userMessage"), pressed.scope)
        text = message or pressed.label or str(event["name"])
        given = event.get("context")
        context = given if isinstance(given, dict) else {}
        timestamp = datetime.now(UTC).isoformat(timespec="seconds")

        def written(data: Any) -> str:
            values = Values(data, is_v1=surface.is_v1, work=work)
            action: dict[str, Any] = {
                "name": event["name"],
                "surfaceId": surface.id,
                "sourceComponentId": pressed.component["id"],
                "context": {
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
            text=text, content=written(surface.data), kept=written(public)
        )


def _or_none(values: Values, value: Any, scope: Scope) -> Any:
    """Work out a value, None when it needs a function that is not known."""
    try:
        return values.value(value, scope)
    except (UnknownFunctionError, PatternError):
        return None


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
        self, options: A2UI, labels: Labels, controls: dict[str, _Control]
    ) -> None:
        self._options = options
        self._labels = labels
        self._controls = controls
        self._work = Work()
        self._parts = 0
        self._seen: set[tuple[str, Path]] = set()
        self._surface: _Surface
        self._values: Values

    def surface(self, surface: _Surface) -> list[Any]:
        """Draw one interface from its root."""
        self._seen = set()
        self._surface = surface
        self._values = Values(surface.data, is_v1=surface.is_v1, work=self._work)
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
        kind = component["component"]
        draw = _KNOWN.get(kind)
        if draw is None:
            return self._unknown(component, scope, depth)
        return draw(self, component, scope, depth)

    def _text(self, component: dict[str, Any], key: str, scope: Scope) -> str:
        return self._values.text(component.get(key), scope)

    def _value(self, component: dict[str, Any], key: str, scope: Scope) -> Any:
        return _or_none(self._values, component.get(key), scope)

    # Components that hold others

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
        groups = self._groups(component, scope, depth)
        widgets = [widget for group in groups for widget in group]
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
            return self._joined(component, groups)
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
        return self._joined(component, groups)

    def _tabs(self, component: dict[str, Any], scope: Scope, depth: int) -> list[Any]:
        """Draw every tab below its title, so that nothing is hidden."""
        widgets: list[Any] = []
        tabs = component.get("tabs")
        for tab in tabs if isinstance(tabs, list) else []:
            if isinstance(tab, dict):
                title = self._values.text(tab.get("title"), scope)
                inner = self._draw(tab.get("child"), scope, depth + 1)
                widgets += [Section(title=title), *inner] if title else inner
        return widgets

    def _modal(self, component: dict[str, Any], scope: Scope, depth: int) -> list[Any]:
        """Draw what a window would show, below the words of its button."""
        title = self._words(component.get("trigger"), scope, depth + 1)
        inner = self._draw(component.get("content"), scope, depth + 1)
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
        """Draw a link to a film or a sound, which plays outside the chat."""
        url = web_address(self._text(component, "url", scope).strip())
        label = self._text(component, "description", scope) or self._spoken(
            component, scope
        )
        return _link(label or urlsplit(url).path.rpartition("/")[2] or url, url)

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
        widget_id = f"a2ui{json.dumps(name)}"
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
        """Draw a widget with what is wrong with it."""
        problem = self._surface.problems.get(widget_id)
        return [widget, Text(text=problem, style="danger")] if problem else [widget]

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
        if isinstance(event, dict) and isinstance(event.get("name"), str):
            label = label or tool_label(event["name"]) or component["id"]
            control = _Control(
                self._surface, component, scope, label=label[:_MAX_ID], event=event
            )
            widget_id = self._add(control, part)
            is_primary = component.get("variant") == "primary"
            button = Button(
                id=widget_id, label=label, style="primary" if is_primary else "default"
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
        if least is not None and most is not None:
            label = f"{label} ({as_words(least)} … {as_words(most)})"
        box = NumberInput(id=widget_id, label=label, value=as_number(value))
        return self._box(box, box.value)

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
        """Draw a list with one option, which the user picks or not."""
        widget_id, label, value = self._field(component, scope, read=bool)
        box = Select(
            id=widget_id,
            label="",
            options=[Option(label=label, value="true")],
            multiple=True,
            value=["true"] if is_true(value) else [],
        )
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
        )
        return self._box(choice, choice.value)

    # Components of a catalog that is not known here

    def _unknown(
        self, component: dict[str, Any], scope: Scope, depth: int
    ) -> list[Any]:
        """Draw what the properties hold: rows as a table, values as fields, and an action."""
        kind = component["component"]
        name = next(
            (text for key in _NAME_KEYS if (text := self._text(component, key, scope))),
            "",
        )
        table = self._table(component, scope, name)
        widgets: list[Any] = []
        if table is not None:
            widgets.append(table)
        elif name:
            widgets.append(Section(title=_plain(name)))
        drawn = _CHART_KEYS if isinstance(table, Chart) else _TABLE_KEYS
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
        if "chart" not in kind and "graph" not in kind:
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
    return quote(url, safe=_URL_SIGNS)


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
    kind: str, table: Table, numbers: list[int], *, unit: str | None, text: str | None
) -> Chart:
    """Draw the rows as the chart that the name of a component asks for.

    The first column names the points, and each column of numbers is a series. A pie shows the
    first of them.
    """
    labels = [as_words(row[0]) for row in table.rows]
    rows: list[Any] = [[row[n] for row in table.rows] for n in numbers]
    shared: dict[str, Any] = {
        "title": table.caption,
        "unit": unit,
        "text": text,
        "labels": labels,
    }
    if "pie" in kind or "donut" in kind or "doughnut" in kind:
        return PieChart(**shared, values=rows[0])
    series = [
        Series(name=table.columns[n], values=values)
        for n, values in zip(numbers, rows, strict=True)
    ]
    if "line" in kind or "area" in kind:
        return LineChart(**shared, series=series)
    return BarChart(**shared, series=series)


def _as_cell(value: Any) -> Any:
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if value is None or isinstance(value, str | int | float | bool):
        return value
    return as_words(value)
