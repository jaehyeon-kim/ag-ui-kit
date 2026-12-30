"""Reads the A2UI card that an agent puts into an interrupt, and writes its answer.

AG-UI says nothing of such a card. The shape follows CopilotKit's pull request 8979, which is
open, so it may change. The places are those that it names. The arguments of a tool are never
one of them, because a model writes those.
"""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from typing import Any, Literal

from ag_ui.core import Interrupt

from ag_ui_kit.client.a2ui import (
    A2UI,
    ACTION_PREFIX,
    Interfaces,
    operations_in,
)
from ag_ui_kit.client.a2ui_values import InterfaceError
from ag_ui_kit.client.json_text import is_too_deep, load_json
from ag_ui_kit.client.labels import Labels

_log = logging.getLogger("ag_ui_kit.client")


def card_operations(interrupt: Interrupt) -> list[dict[str, Any]]:
    """Find the changes that draw the card of a question.

    Args:
        interrupt: What the agent asks.

    Returns:
        The changes, empty for a question without a card.
    """
    places = (
        interrupt.metadata,
        _mastra(interrupt).get("suspendPayload"),
        interrupt.message,
    )
    return next((found for place in places if (found := operations_in(place))), [])


def words_of(interrupt: Interrupt) -> str:
    """Return what the agent asks in words.

    Args:
        interrupt: What the agent asks.

    Returns:
        The message, or the reason when the message is missing or holds a card.
    """
    message = interrupt.message or ""
    return interrupt.reason if operations_in(message) else message or interrupt.reason


def tool_in(interrupt: Interrupt) -> tuple[str, dict[str, Any]]:
    """Return the tool that a Mastra interrupt names, for a call that the chat never got.

    Args:
        interrupt: What the agent asks.

    Returns:
        The name of the tool and its arguments, both empty when the interrupt names none.
    """
    mastra = _mastra(interrupt)
    name, arguments = mastra.get("toolName"), mastra.get("args")
    return (
        name if isinstance(name, str) else "",
        arguments if isinstance(arguments, dict) and isinstance(name, str) else {},
    )


def draw_question(
    interrupt: Interrupt, options: A2UI, labels: Labels
) -> Interfaces | None:
    """Draw the card of a question.

    Args:
        interrupt: What the agent asks.
        options: What the application allows.
        labels: The texts of the interface.

    Returns:
        The card, or None when there is none that the user can answer with. The ready card
        then takes its place.
    """
    operations = card_operations(interrupt)
    if not operations:
        return None
    # The agent waits for the answer, so a value cannot ask it for anything
    shown = Interfaces(replace(options, agent_values=False), labels)
    try:
        shown.apply(operations)
        card = shown.draw()
    except InterfaceError as error:
        _log.warning("the card of a question is refused: %s", error)
        return None
    if card is None or not shown.has_events:
        _log.warning("the card of a question has no button that answers it")
        return None
    return shown


def read_answer(
    content: str, interrupt: Interrupt
) -> tuple[Literal["approved", "denied", "answered"], dict[str, Any]] | None:
    """Turn a pressed button of the card into the answer to its question.

    Args:
        content: The `content` or the `kept` of the `UserAction`.
        interrupt: What the agent asks.

    Returns:
        How the question ends, and the payload: the context of the action, and its name as
        `action`. None for a button that calls a function of the agent.
    """
    if not content.startswith(ACTION_PREFIX):
        return None
    action = json.loads(content.removeprefix(ACTION_PREFIX))
    context: dict[str, Any] = action["context"]
    schema = interrupt.response_schema or {}
    properties = schema.get("properties")
    is_listed = isinstance(properties, dict) and "action" in properties
    if schema.get("additionalProperties") is False and not is_listed:
        payload = context
    else:
        payload = {"action": action["name"], **context}
    approved = payload.get("approved")
    if approved is True:
        return "approved", payload
    return "denied" if approved is False else "answered", payload


def _mastra(interrupt: Interrupt) -> dict[str, Any]:
    """Return what Mastra says about the tool that it suspended."""
    value = (interrupt.metadata or {}).get("mastra")
    if isinstance(value, str) and not is_too_deep(value):
        try:
            value = load_json(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}
