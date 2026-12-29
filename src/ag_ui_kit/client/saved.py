"""Writes a conversation as JSON, and reads it again, for the store."""

from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass, field
from typing import Any

from ag_ui.core import Interrupt, Message, ResumeEntry
from pydantic import TypeAdapter
from pydantic_core import to_json

from ag_ui_kit.client.errors import StoreError
from ag_ui_kit.client.items import (
    ActivityItem,
    ApprovalItem,
    Item,
    MessageItem,
    NoticeItem,
    ReasoningItem,
    StateItem,
    SubagentItem,
    ToolItem,
)

_KINDS: dict[str, type[Item]] = {
    kind.kind: kind
    for kind in (
        MessageItem,
        ReasoningItem,
        ToolItem,
        SubagentItem,
        StateItem,
        ActivityItem,
        ApprovalItem,
        NoticeItem,
    )
}
# A card is built again, so that a changed function of the application shows its new card.
# The files are in the messages already.
_BUILT_AGAIN = {"card", "controls", "attachments"}
_MESSAGES: TypeAdapter[list[Message]] = TypeAdapter(list[Message])


@dataclass(kw_only=True)
class SavedChat:
    """What a session needs to go on with a conversation."""

    messages: list[Message] = field(default_factory=list)
    state: Any = None
    items: list[Item] = field(default_factory=list)
    interrupts: dict[str, Interrupt] = field(default_factory=dict)
    """What the agent asked, by the id of the question."""
    calls: dict[str, str] = field(default_factory=dict)
    """The question about each call of a front-end tool, by the id of the call."""
    answers: dict[str, ResumeEntry] = field(default_factory=dict)
    """The answers that wait for the others, by the id of the question."""
    resume: list[ResumeEntry] = field(default_factory=list)
    """The answers that the last run took."""
    unsent: list[ResumeEntry] = field(default_factory=list)
    """The answers that no run took yet."""
    hidden_calls: list[str] = field(default_factory=list)
    """The calls that only ask about another call, which the chat does not show."""
    sent: int = 0
    """How many messages the last run took."""
    thoughts: dict[str, str] = field(default_factory=dict)
    """The reasoning that each message belongs to."""
    subagents: dict[str, str] = field(default_factory=dict)
    """The item of each sub-agent, by the id that the agent gave it."""
    is_running: bool = False
    """Whether a run was going when the conversation was saved."""


def write_chat(chat: SavedChat) -> str:
    """Write a conversation as JSON.

    Args:
        chat: The conversation.

    Returns:
        The JSON.

    Raises:
        StoreError: The state holds a value that JSON has no form for.
    """
    try:
        content = {
            entry.name: getattr(chat, entry.name) for entry in dataclasses.fields(chat)
        }
        content["messages"] = _MESSAGES.dump_python(
            chat.messages, mode="json", by_alias=True, exclude_none=True
        )
        content["items"] = [
            {"kind": item.kind}
            | {
                entry.name: getattr(item, entry.name)
                for entry in dataclasses.fields(item)
                if entry.name not in _BUILT_AGAIN
            }
            for item in chat.items
        ]
        return to_json(content, by_alias=True).decode()
    except ValueError as error:
        raise StoreError(f"the conversation cannot be written: {error}") from error


def read_chat(content: str) -> SavedChat:
    """Read a conversation that `write_chat` wrote.

    Args:
        content: The JSON. What a newer version added to it is left out.

    Returns:
        The conversation, whose items have no cards yet.

    Raises:
        StoreError: The content is damaged.
    """
    try:
        values = json.loads(content)
        chat = SavedChat(state=values["state"])
        for name, empty in vars(SavedChat()).items():
            if name != "state":
                value = values.get(name, empty)
                if type(value) is not type(empty):
                    raise ValueError(f"{name} is {type(value).__name__}")
                setattr(chat, name, value)
        chat.messages = _MESSAGES.validate_python(chat.messages)
        chat.items = [_read_item(item) for item in chat.items if item["kind"] in _KINDS]  # type: ignore[index,arg-type]
        chat.interrupts = {
            key: Interrupt.model_validate(value)
            for key, value in chat.interrupts.items()
        }
        chat.answers = {
            key: ResumeEntry.model_validate(value)
            for key, value in chat.answers.items()
        }
        chat.resume = [ResumeEntry.model_validate(value) for value in chat.resume]
        chat.unsent = [ResumeEntry.model_validate(value) for value in chat.unsent]
    # A damaged file can hold any JSON in any place
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as error:
        raise StoreError(f"the conversation cannot be read: {error}") from error
    return chat


def _read_item(values: dict[str, Any]) -> Item:
    """Build an item from its values."""
    kind = _KINDS[values["kind"]]
    known = {entry.name for entry in dataclasses.fields(kind)} - _BUILT_AGAIN
    return kind(**{key: values[key] for key in known & set(values)})
