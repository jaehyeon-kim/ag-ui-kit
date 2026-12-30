"""The widgets of the kit as a catalog of A2UI, made from the card models.

An agent that knows the catalog draws with the widgets themselves, and not with the general
components of A2UI. Each component has the name and the fields of its class. Only what holds
other widgets differs, because A2UI names a child by its id.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from types import UnionType
from typing import Any, Literal, Union, get_args, get_origin

from pydantic import BaseModel, create_model
from pydantic.fields import FieldInfo

from ag_ui_kit.client.a2ui_values import Scope, is_built_in, path_of, read
from ag_ui_kit.client.functions import CatalogFunction
from ag_ui_kit.models import (
    WIDGETS,
    Box,
    Button,
    CustomWidget,
)
from ag_ui_kit.models.base import Model

CATALOG_VERSION = 1
"""The version of the catalog. It grows when an agent that knows the last one would fail."""

CATALOG_ID = (
    f"https://jaehyeon.me/ag-ui-kit/latest/a2ui/v{CATALOG_VERSION}/catalog.json"
)
"""The name of the catalog with the widgets of the kit."""

ROOT = "Card"
"""The component at the top, which holds the widgets of the card."""

_COMMON = "https://a2ui.org/specification/v1_0/common_types.json#/$defs/"
_CHILDREN = {"$ref": f"{_COMMON}ChildList"}
_HOLDS: dict[str, tuple[str, dict[str, Any], str]] = {
    ROOT: ("widgets", _CHILDREN, "ids"),
    "Columns": (
        "columns",
        {"type": "array", "minItems": 1, "items": _CHILDREN},
        "[ids]",
    ),
    "Carousel": (
        "slides",
        {"type": "array", "minItems": 1, "items": _CHILDREN},
        "[ids]",
    ),
    "Tabs": (
        "tabs",
        {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "properties": {
                    "label": {"$ref": f"{_COMMON}DynamicString"},
                    "widgets": _CHILDREN,
                },
                "required": ["label", "widgets"],
                "additionalProperties": False,
            },
        },
        "[{label, widgets: ids}]",
    ),
    "Collapsible": ("widgets", _CHILDREN, "ids"),
    "Actions": ("items", _CHILDREN, "ids"),
}
"""For each component that holds others: the field, its schema and its short form."""

_ACTION_WORDS = "What a click tells the agent. Without it, the event has the id of the button as its name"
_INSTRUCTIONS = f"""\
`components` is a flat list. Each entry has a unique `id`, a `component` with its type, and the
fields of the type beside them. One entry has the id "root" and is a {ROOT}, such as
{{"id": "root", "component": "{ROOT}", "widgets": ["title", "sales"]}}. A field of `ids` is a list
of the ids of other entries, and each entry stands in one place only. Columns,
Carousel, Tabs and Collapsible may hold another one of the four, and that one may not hold a third.

A click on a Button starts your next run with a message "A2UI user action:" and its event, whose
`context` holds the answer of every box of the card under the id of the box. A card with boxes
needs a Button. {{"@path": "/name"}} in place of a value reads it from `data`."""
_FUNCTION_INSTRUCTIONS = """\
{"@call": "name", "args": {"key": "a value"}} in place of a value calls one of the functions,
and an argument can be a path. "@checks": [{"condition": {"@call": ...}, "message": "What to
change"}] on a box checks its answer when a Button is pressed. "action": {"functionCall":
{"@call": ...}} on a Button calls a function in place of its event, and starts no run of yours."""


@dataclass(frozen=True, kw_only=True)
class Catalog:
    """The widgets that an agent may draw with, as a catalog of A2UI.

    Offer only what the agent needs, because an agent chooses worse from a long list.

    Example:
        ```python
        catalog = Catalog(widgets=[Header, Table, BarChart])
        web.run("http://127.0.0.1:8000/", a2ui=A2UI(tool=True, catalog=catalog))
        ```
    """

    widgets: Sequence[type[Model]] = WIDGETS
    """The classes of the widgets, also subclasses of `CustomWidget`. Without it, all of
    ag-ui-kit."""
    id: str = CATALOG_ID
    """The `catalogId`, with which an agent names the catalog. A catalog with custom
    widgets or functions needs a separate id."""
    functions: Sequence[Callable[..., Any] | CatalogFunction] = ()
    """Python functions that a value, a check or a button of a card can call. `catalog_function`
    sets more for a function, for example that the agent may call it."""

    def __post_init__(self) -> None:  # noqa: C901
        """Check the widgets.

        Raises:
            TypeError: One is not the class of a widget.
            ValueError: There is none, two have one name, a box has no Button that sends
                its answer, or a widget or a function of the application is in the catalog
                of the kit.
        """
        functions = tuple(
            f if isinstance(f, CatalogFunction) else CatalogFunction(f)
            for f in self.functions
        )
        object.__setattr__(self, "functions", functions)
        for name, count in Counter(f.name for f in functions).items():
            if is_built_in(name):
                raise ValueError(
                    f"A2UI has a function {name!r} itself. Give another name"
                )
            if count > 1:
                raise ValueError(f"two functions of the catalog are named {name!r}")
        if functions and self.id == CATALOG_ID:
            raise ValueError(
                f"{functions[0].name} is not in the catalog of ag-ui-kit. Set `id` "
                "of the catalog, such as https://example.com/catalogs/shop/v1/catalog.json"
            )
        if not self.widgets:
            raise ValueError("a catalog needs at least one widget")
        for widget in self.widgets:
            is_own = isinstance(widget, type) and issubclass(widget, CustomWidget)
            if widget not in WIDGETS and not is_own:
                raise TypeError(
                    f"{widget!r} is not the class of a widget, such as Table"
                )
            if is_own and self.id == CATALOG_ID:
                raise ValueError(
                    f"{widget.__name__} is not in the catalog of ag-ui-kit. Set "
                    "`id` of the catalog, such as https://example.com/catalogs/shop/v1/catalog.json"
                )
        boxes = [w.__name__ for w in self.widgets if issubclass(w, Box)]
        if boxes and Button not in self.widgets:
            raise ValueError(
                f"{boxes[0]} needs a Button that sends its answer. Add Button to the catalog"
            )
        for name, count in Counter([ROOT, *(w.__name__ for w in self.widgets)]).items():
            if count > 1:
                raise ValueError(f"two components of the catalog are named {name!r}")

    def find(self, name: str) -> type[Model] | None:
        """Return the class that a component names.

        Args:
            name: The type of the component.

        Returns:
            The class, or None when the catalog does not offer it.
        """
        return next((w for w in self.widgets if w.__name__ == name), None)

    def function(self, name: str) -> CatalogFunction | None:
        """Return a function of the application.

        Args:
            name: Its name.

        Returns:
            The function, or None when the catalog has none of this name.
        """
        return next((f for f in self._functions() if f.name == name), None)

    def names(self) -> list[str]:
        """List the components.

        Returns:
            The names, the one at the top first.
        """
        return [ROOT, *(widget.__name__ for widget in self.widgets)]

    def fields(self, name: str) -> list[str]:
        """List what a component takes beside its id and its type.

        Args:
            name: The type of the component.

        Returns:
            The names of the fields.
        """
        widget = self.find(name)
        held = [_HOLDS[name][0]] if name in _HOLDS else []
        own = [] if widget is None else list(_own_fields(widget))
        return [*held, *own, *(["action"] if widget is Button else [])]

    def children(self, name: str) -> list[str]:
        """List what may stand in a component.

        Args:
            name: The type of the component.

        Returns:
            The names, none for a component that holds nothing.
        """
        if name not in _HOLDS:
            return []
        return [
            widget.__name__
            for widget in self.widgets
            if name != "Actions" or issubclass(widget, Button | Box)
        ]

    def as_json(self) -> dict[str, Any]:
        """Write the catalog in the format of A2UI 1.0, for an agent or its toolkit.

        Returns:
            The catalog. Every component has its fields with their types, what may stand in
            it, and a mark on a field that a later version takes away.
        """
        shared: dict[str, Any] = {}
        components = {name: self._component(name, shared) for name in self.names()}
        functions = {f.name: _written(f, shared) for f in self._functions()}
        any_function: dict[str, Any] = {"not": {}}
        if functions:
            references = [{"$ref": f"#/functions/{name}"} for name in functions]
            any_function = {"oneOf": references}
        return {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": self.id,
            "protocolVersion": "1.0",
            "title": "Widgets of ag-ui-kit",
            "description": "The widgets that ag-ui-kit draws on the web and in the terminal.",
            "catalogId": self.id,
            "instructions": self._instructions(),
            "components": components,
            "functions": functions,
            "$defs": {
                **shared,
                "anyComponent": {
                    "oneOf": [{"$ref": f"#/components/{name}"} for name in components],
                    "discriminator": {"propertyName": "component"},
                },
                "anyFunction": any_function,
            },
        }

    def _functions(self) -> list[CatalogFunction]:
        """Return the functions, which `__post_init__` has turned into one type."""
        return [f for f in self.functions if isinstance(f, CatalogFunction)]

    def _instructions(self) -> str:
        """Tell an agent how it writes a card, and how it calls a function if there is one."""
        if any(f.called_by != "agent" for f in self._functions()):
            return f"{_INSTRUCTIONS}\n\n{_FUNCTION_INSTRUCTIONS}"
        return _INSTRUCTIONS

    def _component(self, name: str, shared: dict[str, Any]) -> dict[str, Any]:
        """Write the schema of one component, and collect the parts that several use."""
        widget = self.find(name)
        properties: dict[str, Any] = {"component": {"const": name}}
        required = ["component"]
        if name in _HOLDS:
            field, schema, _ = _HOLDS[name]
            described = {} if widget is None else widget.model_fields
            words = described[field].description if field in described else None
            properties[field] = {
                **schema,
                "description": words or "The widgets, from top to bottom",
            }
            required.append(field)
        if widget is not None:
            written = _schema(widget)
            for key, part in written.pop("$defs", {}).items():
                if shared.setdefault(key, part) != part:
                    raise ValueError(f"two parts of the catalog are named {key!r}")
            for key, value in written.get("properties", {}).items():
                properties[key] = _or_bound(value)
            required += written.get("required", [])
        if widget is Button:
            properties["action"] = {
                "$ref": f"{_COMMON}Action",
                "description": _ACTION_WORDS,
            }
        return {
            "type": "object",
            "description": "The card, which stands at the top."
            if widget is None
            else _first_sentence(widget),
            "allowedParents": ["Surface"]
            if name == ROOT
            else [parent for parent in self.names() if name in self.children(parent)],
            "allowedChildren": self.children(name),
            "properties": properties,
            "required": required,
        }

    def as_text(self) -> str:
        """Write the catalog in a short form, for the instructions of an agent.

        Returns:
            How an interface is written, and one line for each component with its fields. A
            question mark is behind a field that can be left out.
        """
        lines = [f"- {ROOT}(widgets: ids)"]
        for widget in self.widgets:
            name = widget.__name__
            parts = [f"{_HOLDS[name][0]}: {_HOLDS[name][2]}"] if name in _HOLDS else []
            for key, field in _own_fields(widget).items():
                if not field.deprecated:
                    parts.append(_short_field(key, field))
            if widget is Button:
                parts.append("action?: {event: {name: text, context?: object}}")
            lines.append(f"- {name}({', '.join(parts)}). {_first_sentence(widget)}")
        offered = [f for f in self._functions() if f.called_by != "agent"]
        if offered:
            lines += ["", "Functions:", *map(_short_function, offered)]
        return "\n".join([self._instructions(), "", "Components:", *lines])

    def problems(self, components: Sequence[dict[str, Any]], data: Any) -> list[str]:
        """Find what is wrong between the components of a whole interface.

        The drawing itself checks the fields of each component.

        Args:
            components: The components.
            data: The data behind them.

        Returns:
            One sentence for each mistake.
        """
        found: list[str] = []
        counts = Counter(str(c.get("id")) for c in components)
        found += [
            f"two components have the id {i!r}" for i, n in counts.items() if n > 1
        ]
        kinds = {str(c.get("id")): str(c.get("component")) for c in components}
        if "root" not in kinds:
            found.append('no component has the id "root"')
        parents: dict[str, str] = {}
        for component in components:
            name = str(component.get("id"))
            for child in _ids_in(component):
                if child not in kinds:
                    found.append(
                        f"{name!r} names the child {child!r}, which is missing"
                    )
                elif child in parents:
                    found.append(
                        f"{child!r} stands in {parents[child]!r} and in {name!r}"
                    )
                parents.setdefault(child, name)
            if self.find(kinds[name]) is not None:
                found += _missing_data(component, data)
        # What an unknown component or a wrong list holds is not known either. The drawing
        # names both mistakes
        is_known = set(kinds.values()) <= set(self.names()) and all(
            isinstance(group, list | dict)
            for component in components
            for group in child_lists(component)
        )
        if is_known:
            found += [
                f"{name!r} stands in no other component"
                for name in kinds
                if name != "root" and name not in parents
            ]
        drawn = [self.find(kind) for kind in kinds.values()]
        has_boxes = any(w is not None and issubclass(w, Box) for w in drawn)
        if has_boxes and Button not in drawn:
            found.append("the card has boxes and no Button that sends their answers")
        return found


def _written(function: CatalogFunction, shared: dict[str, Any]) -> dict[str, Any]:
    """Write the schema of a function, and collect the parts that several use."""
    for key, part in function.parameters.get("$defs", {}).items():
        if shared.setdefault(key, part) != part:
            raise ValueError(f"two parts of the catalog are named {key!r}")
    properties = function.parameters.get("properties", {})
    return function.as_json(
        {key: _or_bound(value) for key, value in properties.items()}
    )


def _short_function(function: CatalogFunction) -> str:
    """Write a function in one line, as an agent reads it."""
    schema = function.parameters
    required = schema.get("required", [])
    parts = [
        f"{key}{'' if key in required else '?'}: {_short_schema(value)}"
        for key, value in schema.get("properties", {}).items()
    ]
    place = ", for a Button only" if function.needs_click or function.is_async else ""
    words = " ".join(function.description.split())
    return f"- {function.name}({', '.join(parts)}): {function.returns}{place}. {words}"


def _short_schema(schema: dict[str, Any]) -> str:
    """Write the type of a parameter in a few characters."""
    if "enum" in schema:
        return "|".join(str(value) for value in schema["enum"])
    if "const" in schema:
        return str(schema["const"])
    if "anyOf" in schema:
        return "|".join(dict.fromkeys(_short_schema(part) for part in schema["anyOf"]))
    if schema.get("type") == "array":
        return f"[{_short_schema(schema.get('items', {}))}]"
    names = {"string": "text", "integer": "number", "boolean": "true|false"}
    kind = str(schema.get("type", "object" if "$ref" in schema else "any"))
    return names.get(kind, kind)


def child_lists(component: dict[str, Any]) -> list[Any]:
    """List what a component names as its children, one entry for each group of them.

    Args:
        component: The component.

    Returns:
        For each group a list of ids, or a template for the entries of a list. A value of
        another type is left as it is.
    """
    name = component.get("component")
    if not isinstance(name, str) or name not in _HOLDS:
        return []
    value = component.get(_HOLDS[name][0])
    if name in ("Columns", "Carousel"):
        return value if isinstance(value, list) else [value]
    if name == "Tabs":
        if not isinstance(value, list):
            return [None]
        return [tab.get("widgets") if isinstance(tab, dict) else None for tab in value]
    return [value]


def child_field(name: str) -> str:
    """Return the field in which a component names its children.

    Args:
        name: The type of the component.

    Returns:
        The field, empty for a component that holds nothing.
    """
    return _HOLDS[name][0] if name in _HOLDS else ""


def _ids_in(component: dict[str, Any]) -> Iterator[str]:
    """Name every child of a component."""
    for group in child_lists(component):
        if isinstance(group, dict):
            group = [group.get("componentId")]
        for name in group if isinstance(group, list) else []:
            if isinstance(name, str):
                yield name


def _missing_data(component: dict[str, Any], data: Any) -> list[str]:
    """Name the paths of a component that lead to nothing.

    A path without a slash goes on from the entry of a list. The value of a box may have no
    data yet, because the user gives it.
    """
    found = []
    for key, value in component.items():
        path = value.get("@path") if isinstance(value, dict) else None
        if not isinstance(path, str) or not path.startswith("/") or key == "value":
            continue
        if read(data, path_of(path, Scope())) is None:
            found.append(
                f"{component.get('id')!r} reads {path!r} for `{key}`, which is not in the "
                "data"
            )
    return found


def _own_fields(widget: type[Model]) -> dict[str, Any]:
    """Return the fields of a widget that an agent fills in as they are."""
    left_out = {"type", "id", child_field(widget.__name__)}
    if widget is Button:
        # The event of A2UI carries what a click means
        left_out.add("value")
    return {
        name: field
        for name, field in widget.model_fields.items()
        if name not in left_out
        or (name == "id" and not issubclass(widget, Button | Box))
    }


def _schema(widget: type[Model]) -> dict[str, Any]:
    """Return the JSON schema of the fields that an agent fills in."""
    fields: dict[str, Any] = {
        name: (field.annotation, field) for name, field in _own_fields(widget).items()
    }
    model = create_model(widget.__name__, **fields)
    written: dict[str, Any] = model.model_json_schema(ref_template="#/$defs/{model}")
    return written


def _or_bound(schema: dict[str, Any]) -> dict[str, Any]:
    """Let a value also be a path into the data, or the call of a function."""
    shared = ["description", "default", "deprecated"]
    kept: dict[str, Any] = {key: schema[key] for key in shared if key in schema}
    left_out = {*kept, "title"}
    plain = {key: value for key, value in schema.items() if key not in left_out}
    return {
        **kept,
        "anyOf": [
            plain,
            {"$ref": f"{_COMMON}DataBinding"},
            {"$ref": f"{_COMMON}FunctionCall"},
        ],
    }


def _first_sentence(widget: type[BaseModel]) -> str:
    """Return the first sentence of the description of a class."""
    words = " ".join((widget.__doc__ or "").split())
    return words.partition(". ")[0].removesuffix(".") + "."


def _short_field(name: str, field: FieldInfo, seen: tuple[Any, ...] = ()) -> str:
    """Write a field with its type. One that can be left out needs no null."""
    words = _short(field.annotation, seen)
    if field.is_required():
        return f"{name}: {words}"
    return f"{name}?: {words.removesuffix('|null')}"


def _short(annotation: Any, seen: tuple[Any, ...] = ()) -> str:
    """Write a type in a few characters, as an agent reads it."""
    origin, args = get_origin(annotation), get_args(annotation)
    if hasattr(annotation, "__metadata__"):
        return _short(args[0], seen)
    if origin is Literal:
        return "|".join(str(value) for value in args)
    if origin is dict:
        return f"{{{_short(args[0], seen)}: {_short(args[1], seen)}}}"
    if origin is list:
        return f"[{_short(args[0], seen)}]"
    if origin in (Union, UnionType):
        return "|".join(dict.fromkeys(_short(arg, seen) for arg in args))
    if annotation is type(None):
        return "null"
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        if annotation in seen:
            return "the same"
        fields = [
            _short_field(name, field, (*seen, annotation))
            for name, field in annotation.model_fields.items()
        ]
        return f"{{{', '.join(fields)}}}"
    return {str: "text", bool: "true|false", int: "number", float: "number"}.get(
        annotation, "any"
    )
