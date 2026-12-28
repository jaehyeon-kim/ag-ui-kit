"""Expands the chunk events of AG-UI into the start, content and end events they stand for."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ag_ui.core import (
    ActivityDeltaEvent,
    ActivitySnapshotEvent,
    BaseEvent,
    MessagesSnapshotEvent,
    RawEvent,
    ReasoningEncryptedValueEvent,
    ReasoningMessageChunkEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    RunErrorEvent,
    RunFinishedEvent,
    RunStartedEvent,
    SubagentStartedEvent,
    TextMessageChunkEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallChunkEvent,
    ToolCallEndEvent,
    ToolCallStartEvent,
)

from ag_ui_kit.client.errors import StreamError

# These events close no open chunk stream.
_ASIDE = (
    RawEvent,
    ActivitySnapshotEvent,
    ActivityDeltaEvent,
    ReasoningEncryptedValueEvent,
    SubagentStartedEvent,
)
# These events belong to the whole run, so they close every open chunk stream.
_RUN_LEVEL = (RunStartedEvent, RunFinishedEvent, RunErrorEvent, MessagesSnapshotEvent)


@dataclass(frozen=True)
class _Family:
    """The events and fields of one kind of chunk."""

    noun: str
    chunk_name: str
    id_field: str
    """Attribute that holds the id, and its name in JSON."""
    id_wire: str
    start: Callable[..., BaseEvent]
    content: Callable[..., BaseEvent]
    end: Callable[..., BaseEvent]
    opener: dict[str, str] = field(default_factory=dict)
    """Attributes the first chunk sets, with their names in JSON."""


_TEXT = _Family(
    "text message",
    "TEXT_MESSAGE_CHUNK",
    "message_id",
    "messageId",
    TextMessageStartEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    {"role": "role", "name": "name"},
)
_TOOL = _Family(
    "tool call",
    "TOOL_CALL_CHUNK",
    "tool_call_id",
    "toolCallId",
    ToolCallStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    {"tool_call_name": "toolCallName", "parent_message_id": "parentMessageId"},
)
_REASONING = _Family(
    "reasoning message",
    "REASONING_MESSAGE_CHUNK",
    "message_id",
    "messageId",
    ReasoningMessageStartEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
)
_FAMILIES: dict[type[BaseEvent], _Family] = {
    TextMessageChunkEvent: _TEXT,
    ToolCallChunkEvent: _TOOL,
    ReasoningMessageChunkEvent: _REASONING,
}


@dataclass
class _Open:
    """A message or a call that chunks are assembling."""

    family: _Family
    id: str
    owner: str | None
    values: dict[str, Any]


class ChunkExpander:
    """Expands chunks, one open stream for the agent and one for each subagent."""

    def __init__(self) -> None:
        self._open: dict[str | None, _Open] = {}

    def expand(self, event: BaseEvent) -> list[BaseEvent]:
        """Return the events one event stands for.

        Args:
            event: The next event of the stream.

        Returns:
            The event itself, after the end of a chunk stream it closes, or the start and
            content events of a chunk.

        Raises:
            StreamError: A chunk lacks an id or a name, or disagrees with the first chunk.
        """
        family = _FAMILIES.get(type(event))
        if family is not None:
            return self._expand_chunk(event, family)
        if isinstance(event, _ASIDE):
            return [event]
        if isinstance(event, _RUN_LEVEL):
            return [*self._close_all(), event]
        return [*self._close(getattr(event, "subagent_run_id", None)), event]

    def _expand_chunk(self, chunk: BaseEvent, family: _Family) -> list[BaseEvent]:
        """Return the start event of a new item, if any, and the content of the chunk."""
        chunk_id: str | None = getattr(chunk, family.id_field)
        owner = self._owner_of(chunk, family, chunk_id)
        current = self._open.get(owner)
        events: list[BaseEvent] = []
        if (
            current is not None
            and current.family is family
            and chunk_id in (None, current.id)
        ):
            self._check_agreement(chunk, current)
        else:
            events.extend(self._close(owner))
            current = self._start(chunk, family, chunk_id, owner)
            events.append(
                family.start(
                    **{family.id_field: current.id},
                    **{k: v for k, v in current.values.items() if v is not None},
                    subagent_run_id=owner,
                    metadata=chunk.metadata,
                )
            )
        delta: str | None = getattr(chunk, "delta", None)
        # Metadata of a chunk without text still has to reach the item it continues
        if delta is not None or (not events and chunk.metadata is not None):
            events.append(
                family.content(
                    **{family.id_field: current.id},
                    delta=delta or "",
                    subagent_run_id=owner,
                    metadata=chunk.metadata,
                    raw_event=chunk.raw_event,
                )
            )
        return events

    def _start(
        self, chunk: BaseEvent, family: _Family, chunk_id: str | None, owner: str | None
    ) -> _Open:
        """Open the item the first chunk names."""
        if chunk_id is None:
            raise StreamError(f"First {family.chunk_name} must have a {family.id_wire}")
        values = {name: getattr(chunk, name) for name in family.opener}
        if family is _TOOL and values["tool_call_name"] is None:
            raise StreamError(f"First {family.chunk_name} must have a toolCallName")
        if family is _TEXT and values["role"] is None:
            values["role"] = "assistant"
        opened = _Open(family, chunk_id, owner, values)
        self._open[owner] = opened
        return opened

    def _check_agreement(self, chunk: BaseEvent, current: _Open) -> None:
        """Check that a later chunk repeats the fields of the first one with the same value."""
        for name, wire in current.family.opener.items():
            value = getattr(chunk, name)
            if value is not None and value != current.values[name]:
                raise StreamError(
                    f"Cannot continue {current.family.noun} '{current.id}': chunk {wire} "
                    f"'{value}' does not match the open stream's {wire} "
                    f"'{current.values[name]}'"
                )

    def _owner_of(
        self, chunk: BaseEvent, family: _Family, chunk_id: str | None
    ) -> str | None:
        """Return the subagent whose stream a chunk continues, None for the agent itself."""
        tag: str | None = getattr(chunk, "subagent_run_id", None)
        same_kind = [item for item in self._open.values() if item.family is family]
        if chunk_id is not None:
            for item in same_kind:
                if item.id == chunk_id:
                    if tag is not None and tag != item.owner:
                        raise StreamError(
                            f"Cannot continue {family.noun} '{chunk_id}': chunk "
                            f"subagentRunId '{tag}' does not match the open stream's "
                            f"'{item.owner or '(the agent itself)'}'"
                        )
                    return item.owner
            return tag
        if tag is not None or any(item.owner is None for item in same_kind):
            return tag
        if len(same_kind) > 1:
            raise StreamError(
                f"{family.chunk_name} has neither a {family.id_wire} nor a subagentRunId, "
                f"and {len(same_kind)} subagents have an open {family.noun}"
            )
        return same_kind[0].owner if same_kind else None

    def _close(self, owner: str | None) -> list[BaseEvent]:
        """Return the end event of the open stream of one owner, if there is one."""
        current = self._open.pop(owner, None)
        if current is None:
            return []
        family = current.family
        return [family.end(**{family.id_field: current.id}, subagent_run_id=owner)]

    def _close_all(self) -> list[BaseEvent]:
        """Return the end event of every open stream."""
        return [event for owner in list(self._open) for event in self._close(owner)]
