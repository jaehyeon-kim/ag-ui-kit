"""Turns an interrupt into a question with buttons or a form, and the answer into a resume."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from typing import Any

from ag_ui.core import Interrupt, ResumeEntry

from ag_ui_kit.client.items import ApprovalItem
from ag_ui_kit.client.json_text import is_too_deep, load_json
from ag_ui_kit.client.labels import Labels, fill, tool_label
from ag_ui_kit.models import (
    Actions,
    Button,
    Card,
    Divider,
    Fields,
    Header,
    Input,
    Option,
    Select,
    Text,
)

APPROVE = "approve"
DENY = "deny"
SUBMIT = "submit"
CANCEL = "cancel"

# The marks of Unicode that turn the direction of the text after them
_ORDER_SIGNS = dict.fromkeys([*range(0x202A, 0x202F), *range(0x2066, 0x206A)])


def approval_controls(
    item: ApprovalItem, interrupt: Interrupt | None, labels: Labels
) -> Card:
    """Build the part of an approval card that the user answers with.

    Args:
        item: The question.
        interrupt: What the agent asked, or None for the approval of a front-end tool.
        labels: The texts of the interface.

    Returns:
        The buttons or the form while the question is open, and the answer afterwards.
    """
    if item.status != "open":
        going_on = item.status in ("approved", "answered")
        text = getattr(labels, item.status)
        return Card(widgets=[Text(text=text, style="success" if going_on else "muted")])
    schema = _form_schema(interrupt)
    if schema is None:
        return Card(
            widgets=[
                Actions(
                    items=[
                        Button(id=APPROVE, label=labels.approve, style="primary"),
                        Button(id=DENY, label=labels.deny, checks=False),
                    ]
                )
            ]
        )
    ids = _field_ids(schema)
    fields = [
        _form_field(ids[name], name, field, labels)
        for name, field in _properties(schema).items()
    ]
    buttons = Actions(
        items=[
            Button(id=SUBMIT, label=labels.submit, style="primary"),
            Button(id=CANCEL, label=labels.cancel, checks=False),
        ]
    )
    return Card(widgets=[*fields, buttons])


def drawn_controls(drawn: Card, labels: Labels) -> Card:
    """Build the part of an approval card that the agent has drawn itself.

    Args:
        drawn: The card of the agent.
        labels: The texts of the interface.

    Returns:
        The card of the agent under a line that says whose it is, and a button of the chat
        that ends the question when no button of the agent does.
    """
    cancel = Button(id=CANCEL, label=labels.cancel, checks=False)
    return Card(
        widgets=[
            Divider(),
            Text(text=labels.page_note, style="muted"),
            *drawn.widgets,
            Actions(items=[cancel]),
        ]
    )


def approval_card(item: ApprovalItem, body: Card | None, labels: Labels) -> Card:
    """Build the whole card of a question.

    Args:
        item: The question, with its `controls`.
        body: The card of the application, shown above the controls. Without it, the card
            shows the message and the arguments of the call.
        labels: The texts of the interface.

    Returns:
        The card.
    """
    if body is None:
        title = labels.agent_asks
        if item.name:
            title = fill(labels.question, tool=labels.tool(item.name))
        widgets: list[Any] = [Header(text=title)]
        # Pydantic AI writes the call into the message, which the fields show already
        if item.message and not item.arguments:
            widgets.append(Text(text=item.message))
        if item.arguments:
            names = {name: tool_label(name) for name in item.arguments}
            widgets.append(Fields.from_mapping(item.arguments, labels=names))
        body = Card(widgets=widgets)
    return Card(widgets=[*body.widgets, *item.controls.widgets])


def resume_entry(
    item: ApprovalItem, interrupt: Interrupt, values: dict[str, Any], labels: Labels
) -> ResumeEntry:
    """Build the answer to an interrupt for the next run.

    Args:
        item: The answered question.
        interrupt: What the agent asked.
        values: The answers of the lists and boxes of the card.
        labels: The texts of the interface.

    Returns:
        The entry.

    Raises:
        ValueError: A value of the form is missing or has the wrong type.
    """
    if item.status in ("cancelled", "expired"):
        return ResumeEntry(interrupt_id=interrupt.id, status="cancelled")
    payload: Any
    if item.status == "answered":
        payload = _form_payload(_form_schema(interrupt) or {}, values, labels)
    else:
        payload = {"approved": item.status == "approved"}
        if item.status == "denied" and values.get("reason"):
            payload["reason"] = values["reason"]
    return ResumeEntry(interrupt_id=interrupt.id, status="resolved", payload=payload)


def is_expired(interrupt: Interrupt | None) -> bool:
    """Tell whether an interrupt can no longer be answered.

    Args:
        interrupt: What the agent asked, or None for the approval of a front-end tool.

    Returns:
        True when its time has passed. A time that is not in ISO 8601 never passes, because
        AG-UI does not fix the format.
    """
    if interrupt is None or interrupt.expires_at is None:
        return False
    try:
        expires = datetime.fromisoformat(interrupt.expires_at)
    except ValueError:
        return False
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    return expires <= datetime.now(UTC)


def in_order(text: str) -> str:
    """Remove the signs that show a part of a text in another order.

    With them, a question could show another command than the one that would run.

    Args:
        text: Text from an agent.

    Returns:
        The text, whose letters stand on the screen in the order that they have.
    """
    return text.translate(_ORDER_SIGNS)


def _form_schema(interrupt: Interrupt | None) -> dict[str, Any] | None:
    """Return the schema of the form to show, or None when approve and deny answer it."""
    schema = interrupt.response_schema if interrupt else None
    if not schema:
        return None
    properties = schema.get("properties")
    if isinstance(properties, dict) and "approved" in properties:
        required = schema.get("required")
        # The buttons send nothing but `approved`, and a reason when the user denies
        if not isinstance(required, list) or set(map(str, required)) <= {"approved"}:
            return None
    # An object without properties and a schema without a type describe no form
    return schema if _properties(schema) else None


def _properties(schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the fields of a form, one named `value` when the answer is not an object."""
    if isinstance(schema.get("properties"), dict):
        fields = schema["properties"]
    elif (
        schema.get("type") in ("string", "number", "integer", "boolean")
        or "enum" in schema
    ):
        fields = {"value": schema}
    else:
        return {}
    return {name: f if isinstance(f, dict) else {} for name, f in fields.items()}


def _field_ids(schema: dict[str, Any]) -> dict[str, str]:
    """Return the id of the widget for each field: its name, unless a button has that id."""
    fields = _properties(schema)
    ids: dict[str, str] = {}
    for name in fields:
        widget_id = name
        while widget_id in ("", SUBMIT, CANCEL) or (
            widget_id != name and widget_id in fields
        ):
            widget_id = f"field-{widget_id}"
        ids[name] = widget_id
    return ids


def _form_field(
    widget_id: str, name: str, field: dict[str, Any], labels: Labels
) -> Select | Input:
    """Build the widget for one field of a form."""
    label = str(field.get("title") or name)
    choices = _choices(field, labels)
    default = field.get("default")
    if choices:
        # The text of a truth value is Yes or No, so the default is found by its value
        first = next(
            (text for text, value in choices.items() if value == default), None
        )
        options = [Option(label=text, value=text) for text in choices]
        return Select(id=widget_id, label=label, options=options, value=first)
    if isinstance(default, dict | list):
        default = json.dumps(default, ensure_ascii=False)
    return Input(
        id=widget_id,
        label=label,
        value="" if default is None else str(default),
        placeholder=str(field.get("description") or ""),
    )


def _choices(field: dict[str, Any], labels: Labels) -> dict[str, Any]:
    """Map the text of each allowed value to the value, empty for a free field."""
    if isinstance(field.get("enum"), list):
        return {str(value): value for value in field["enum"]}
    if field.get("type") == "boolean":
        return {labels.yes: True, labels.no: False}
    return {}


def _form_payload(  # noqa: C901
    schema: dict[str, Any], values: dict[str, Any], labels: Labels
) -> Any:
    """Turn the texts of a form into the values its schema asks for."""
    fields = _properties(schema)
    if not fields:
        raise ValueError("this question has no form to send")
    single = not isinstance(schema.get("properties"), dict)
    required = list(fields) if single else schema.get("required")
    if not isinstance(required, list):
        required = []
    ids = _field_ids(schema)
    payload: dict[str, Any] = {}
    for name, field in fields.items():
        text = values.get(ids[name])
        label = field.get("title") or name
        if text is None or text == "":
            if name in required:
                raise ValueError(fill(labels.value_missing, field=str(label)))
            continue
        choices = _choices(field, labels)
        kind = field.get("type")
        if choices:
            payload[name] = choices.get(str(text), text)
        elif kind in ("integer", "number"):
            try:
                number = int(text) if kind == "integer" else float(text)
                # JSON has no text for them, and the agent would get null
                if isinstance(number, float) and not math.isfinite(number):
                    raise ValueError(text)
                payload[name] = number
            except ValueError:
                message = fill(
                    labels.value_no_number, field=str(label), value=repr(text)
                )
                raise ValueError(message) from None
        elif kind in ("array", "object"):
            payload[name] = _json_value(str(text), kind, str(label), labels)
        else:
            payload[name] = text
    return payload["value"] if single else payload


def _json_value(text: str, kind: str, label: str, labels: Labels) -> Any:
    """Return the list or the object that the user wrote as JSON."""
    expected, example = (list, '["a", "b"]') if kind == "array" else (dict, '{"a": 1}')
    try:
        value = None if is_too_deep(text) else load_json(text)
    except ValueError:
        value = None
    if isinstance(value, expected):
        return value
    raise ValueError(
        fill(labels.value_no_json, field=label, example=example, value=repr(text))
    )
