"""Turns the JSON of an event into its AG-UI model.

What the protocol does not describe is removed with a warning, because a newer agent may send
it. A field the protocol does describe, holding a wrong value, is an error, because that is a
defect of the agent. The rule is in the Processing Model page of the AG-UI specification.

The one exception is `error` on `TOOL_CALL_RESULT`, which the draft of AG-UI 1.1 describes. The
client keeps it, because nothing else says at once that a tool failed.
"""

from __future__ import annotations

import json
import re
import types
from collections.abc import Callable
from enum import Enum
from functools import cache
from typing import Annotated, Any, Literal, TypeVar, Union, get_args, get_origin

from ag_ui.core import BaseEvent, Event, RunStartedEvent
from pydantic import BaseModel, ValidationError

from ag_ui_kit.client.errors import StreamError
from ag_ui_kit.config import PROTOCOL_VERSION

EventT = TypeVar("EventT", bound=BaseEvent)

Warn = Callable[[str], None]
"""Receives one sentence on something the client removed or could not apply."""


class _Drop:
    """Marks a value the protocol does not know, whose container decides what goes."""


_DROP = _Drop()


def parse_event(data: Any, warn: Warn) -> BaseEvent | None:
    """Turn the JSON of one event into its AG-UI model.

    Args:
        data: The parsed JSON of the event.
        warn: Called with a sentence for each part that is removed.

    Returns:
        The event, or None when its type is unknown, or a field that it needs holds something
        that the protocol does not describe.

    Raises:
        StreamError: The event is not an object with a type, or a field has a wrong value.
    """
    if not isinstance(data, dict) or not isinstance(data.get("type"), str):
        raise StreamError(f"an event is not a JSON object with a type: {_short(data)}")
    name = data["type"]
    model = _event_models().get(name)
    if model is None:
        warn(
            f"dropped the event {name}, which AG-UI {PROTOCOL_VERSION} does not describe"
        )
        return None
    removed: list[str] = []
    draft = _draft_fields(data, name)
    known = _strip(
        {key: value for key, value in data.items() if key not in draft},
        model,
        "",
        removed,
    )
    if known is _DROP:
        warn(
            f"dropped an event {name}, which holds a value that AG-UI {PROTOCOL_VERSION} "
            "does not describe"
        )
        return None
    for path in removed:
        warn(
            f"removed {path} from {name}, which AG-UI {PROTOCOL_VERSION} does not describe"
        )
    known.update(draft)
    if draft.get("error") == "":
        warn(f"{name} has an empty error, which gives no reason for the failure")
    try:
        # Strict, so that a number sent as text is an error and is not turned into a number
        event = model.model_validate_json(json.dumps(known), strict=True)
    except ValidationError as error:
        raise StreamError(f"{name} is malformed: {_explain(error)}") from error
    if isinstance(event, RunStartedEvent):
        _check_version(event.protocol_version, warn)
    return event


def _draft_fields(data: dict[str, Any], name: str) -> dict[str, Any]:
    """Return the fields of the AG-UI 1.1 draft that the client keeps.

    The models of AG-UI allow a field that they do not know, so the event carries it. A value
    that is no text goes the way of every unknown field.
    """
    if name == "TOOL_CALL_RESULT" and isinstance(data.get("error"), str):
        return {"error": data["error"]}
    return {}


@cache
def _event_models() -> dict[str, type[BaseEvent]]:
    """Map the name of each event type to its model."""
    return {
        str(model.model_fields["type"].default.value): model
        for model in _models_of(Event)
        if issubclass(model, BaseEvent)
    }


def _check_version(declared: str | None, warn: Warn) -> None:
    """Warn when the agent speaks a newer AG-UI than this client, which still runs."""
    if declared is None:
        return
    if not re.fullmatch(r"\d{1,9}\.\d{1,9}", declared):
        warn(f"cannot interpret the agent's protocol version {declared!r}")
    elif _numbers(declared) > _numbers(PROTOCOL_VERSION):
        warn(
            f"the agent speaks AG-UI {declared}, newer than {PROTOCOL_VERSION} of this "
            "client, which leaves out what it does not know"
        )


def _numbers(version: str) -> tuple[int, ...]:
    """Return a version as numbers, so 1.10 is newer than 1.9."""
    return tuple(int(part) for part in version.split("."))


def _explain(error: ValidationError) -> str:
    """Name each field with a wrong value, what it takes and what it holds."""
    return "; ".join(
        f"{'.'.join(str(part) for part in details['loc'])}: {details['msg']}, "
        f"got {_short(details['input'])}"
        for details in error.errors(include_url=False)
    )


def _short(value: Any) -> str:
    """Return a value as JSON, cut so that an error message stays on one line."""
    text = json.dumps(value, default=str)
    return text if len(text) <= 80 else f"{text[:80]}..."


def _strip(value: Any, annotation: Any, path: str, removed: list[str]) -> Any:
    """Return a value without what its type does not describe.

    Args:
        value: The JSON value.
        annotation: The type of the value in the AG-UI models.
        path: Where the value is in the event.
        removed: Receives the path of each part that is removed.

    Returns:
        The value, or `_DROP` when it is a member of a union, or a text of a closed set such
        as the roles, that the protocol does not know.
    """
    if isinstance(value, dict):
        models = _models_of(annotation)
        if len(models) > 1:
            return _strip_union(value, models, path, removed)
        if models:
            return _strip_model(value, models[0], path, removed)
    elif isinstance(value, list) and (element := _element_of(annotation)) is not None:
        return _strip_list(value, element, path, removed)
    elif isinstance(value, str) and (known := _closed_set(annotation)) is not None:
        # A single value is fixed, so another one is a defect and not a new member
        return value if len(known) == 1 or value in known else _DROP
    # A text, a number or free JSON, or a value of the wrong kind for the validation to refuse
    return value


def _strip_union(
    value: dict[str, Any],
    models: tuple[type[BaseModel], ...],
    path: str,
    removed: list[str],
) -> Any:
    """Strip an object by the model its tag names, such as `type` or `role`."""
    tag = _tag_of(models)
    named = value.get(tag)
    if not isinstance(named, str):
        return value
    for model in models:
        if named in _tag_values(model, tag):
            return _strip_model(value, model, path, removed)
    return _DROP


def _strip_model(
    value: dict[str, Any], model: type[BaseModel], path: str, removed: list[str]
) -> Any:
    """Strip each field of an object, and the fields its model does not describe."""
    fields = _wire_fields(model)
    result: dict[str, Any] = {}
    for key, child in value.items():
        if key not in fields:
            # An operation of a JSON Patch may hold members RFC 6902 does not define
            if "op" in fields:
                result[key] = child
            else:
                removed.append(f"{path}/{key}")
            continue
        annotation, required = fields[key]
        inside: list[str] = []
        kept = _strip(child, annotation, f"{path}/{key}", inside)
        if kept is not _DROP:
            removed.extend(inside)
            result[key] = kept
        elif required:
            # Without this field the object would be malformed, so the object goes
            return _DROP
        else:
            removed.append(f"{path}/{key}")
    return result


def _strip_list(
    value: list[Any], element: Any, path: str, removed: list[str]
) -> list[Any]:
    """Strip each element of a list, and leave out the ones the protocol does not know."""
    result = []
    for index, child in enumerate(value):
        inside: list[str] = []
        kept = _strip(child, element, f"{path}/{index}", inside)
        if kept is _DROP:
            removed.append(f"{path}/{index}")
        else:
            removed.extend(inside)
            result.append(kept)
    return result


@cache
def _wire_fields(model: type[BaseModel]) -> dict[str, tuple[Any, bool]]:
    """Map the JSON name of each field to its type and whether it is required."""
    return {
        field.alias or name: (field.annotation, field.is_required())
        for name, field in model.model_fields.items()
    }


@cache
def _models_of(annotation: Any) -> tuple[type[BaseModel], ...]:
    """List the models a type allows, through unions and `Annotated`."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return (annotation,)
    return tuple(model for part in _parts(annotation) for model in _models_of(part))


@cache
def _element_of(annotation: Any) -> Any:
    """Return the element type of the list a type allows, or None without a list."""
    if get_origin(annotation) is list:
        return get_args(annotation)[0]
    for part in _parts(annotation):
        if (element := _element_of(part)) is not None:
            return element
    return None


@cache
def _closed_set(annotation: Any) -> frozenset[str] | None:
    """Return the only texts a type allows, or None when it allows any text or none."""
    if get_origin(annotation) is Literal:
        values = get_args(annotation)
    elif isinstance(annotation, type) and issubclass(annotation, Enum):
        values = tuple(annotation)
    else:
        parts = [part for part in _parts(annotation) if part is not type(None)]
        sets = [_closed_set(part) for part in parts]
        known = [one for one in sets if one is not None]
        # A free text beside a closed set takes any text
        return frozenset().union(*known) if known and len(known) == len(sets) else None
    return frozenset(str(getattr(value, "value", value)) for value in values)


def _parts(annotation: Any) -> tuple[Any, ...]:
    """Return what a union or an `Annotated` type holds."""
    origin = get_origin(annotation)
    if origin is Annotated:
        return get_args(annotation)[:1]
    if origin in (Union, types.UnionType):
        return get_args(annotation)
    return ()


@cache
def _tag_of(models: tuple[type[BaseModel], ...]) -> str:
    """Return the field whose value tells the models of a union apart."""
    for name in ("type", "role", "op"):
        if all(name in model.model_fields for model in models):
            return name
    raise TypeError(f"no field tells {models} apart")


@cache
def _tag_values(model: type[BaseModel], tag: str) -> tuple[str, ...]:
    """Return the values of the tag that name one model."""
    annotation = model.model_fields[tag].annotation
    values = get_args(annotation) if get_origin(annotation) is Literal else ()
    return tuple(str(getattr(value, "value", value)) for value in values)
