"""Checks the order of the events of a stream against the rules of AG-UI.

The rules are those of `verifyEvents` in `@ag-ui/client`: a run starts before anything else,
every message, tool call, step and subagent is opened once and closed before the run finishes,
and an event names the same subagent as the event that opened its item.
"""

from __future__ import annotations

from typing import NamedTuple

from ag_ui.core import (
    ActivityDeltaEvent,
    ActivitySnapshotEvent,
    BaseEvent,
    Message,
    MessagesSnapshotEvent,
    ReasoningEncryptedValueEvent,
    ReasoningEndEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    RunErrorEvent,
    RunFinishedEvent,
    RunStartedEvent,
    StepFinishedEvent,
    StepStartedEvent,
    SubagentErrorEvent,
    SubagentFinishedEvent,
    SubagentStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
)

from ag_ui_kit.client.errors import StreamError


class _Kind(NamedTuple):
    """One kind of item a stream opens and closes."""

    noun: str
    plural: str
    id_field: str
    owners: str
    """Which items share their owners: a reasoning span and its message do."""


_TEXT = _Kind("text message", "text messages", "message_id", "message")
_TOOL = _Kind("tool call", "tool calls", "tool_call_id", "tool")
_REASONING = _Kind("reasoning message", "reasoning messages", "message_id", "reasoning")
_SPAN = _Kind("reasoning span", "reasoning spans", "message_id", "reasoning")

_OPENS: dict[type[BaseEvent], _Kind] = {
    TextMessageStartEvent: _TEXT,
    ToolCallStartEvent: _TOOL,
    ReasoningMessageStartEvent: _REASONING,
    ReasoningStartEvent: _SPAN,
}
_CONTINUES: dict[type[BaseEvent], _Kind] = {
    TextMessageContentEvent: _TEXT,
    ToolCallArgsEvent: _TOOL,
    ReasoningMessageContentEvent: _REASONING,
}
_CLOSES: dict[type[BaseEvent], _Kind] = {
    TextMessageEndEvent: _TEXT,
    ToolCallEndEvent: _TOOL,
    ReasoningMessageEndEvent: _REASONING,
    ReasoningEndEvent: _SPAN,
}


class Verifier:
    """Checks a stream one event at a time.

    After an error the caller may go on, as `check_stream` does to find every broken rule.
    """

    def __init__(self) -> None:
        self._first = True
        self.ended: str | None = None
        """Name of the event that ended the last run, None while a run is going."""
        self._reset()

    def _reset(self) -> None:
        """Forget what the last run opened."""
        self._open: dict[_Kind, dict[str, None]] = {
            kind: {} for kind in (_TEXT, _REASONING, _SPAN, _TOOL)
        }
        self._owners: dict[tuple[str, str], str | None] = {}
        self._steps: dict[tuple[str | None, str], None] = {}
        self._subagents: dict[str, None] = {}
        self._closed_subagents: set[str] = set()

    def check(self, event: BaseEvent) -> None:
        """Check the next event of the stream.

        Args:
            event: The event, after chunks are expanded.

        Raises:
            StreamError: The event breaks a rule on the order of events.
        """
        self._check_run(event)
        kind = type(event)
        if kind in _OPENS:
            self._check_open(event, _OPENS[kind])
        elif kind in _CONTINUES:
            self._check_continue(event, _CONTINUES[kind])
        elif kind in _CLOSES:
            self._check_continue(event, _CLOSES[kind])
            self._open[_CLOSES[kind]].pop(_id_of(event, _CLOSES[kind]))
        elif isinstance(event, StepStartedEvent | StepFinishedEvent):
            self._check_step(event)
        elif isinstance(
            event, SubagentStartedEvent | SubagentFinishedEvent | SubagentErrorEvent
        ):
            self._check_subagent(event)
        else:
            self._check_owner(event)

    def _check_run(self, event: BaseEvent) -> None:  # noqa: C901
        """Check the event against the start and the end of the run."""
        name = event.type.value
        starts = isinstance(event, RunStartedEvent)
        if self._first:
            self._first = False
            if not isinstance(event, RunStartedEvent | RunErrorEvent):
                raise StreamError(f"First event must be 'RUN_STARTED', not '{name}'")
        elif starts and self.ended is None:
            self._reset()
            raise StreamError(
                "Cannot send 'RUN_STARTED' while a run is still active. Finish it with "
                "'RUN_FINISHED' first"
            )
        elif self.ended == "RUN_ERROR" and not starts:
            raise StreamError(
                f"Cannot send '{name}': The run has already errored with 'RUN_ERROR'"
            )
        elif self.ended and not isinstance(event, RunStartedEvent | RunErrorEvent):
            raise StreamError(
                f"Cannot send '{name}': The run has already finished with 'RUN_FINISHED'"
            )
        if isinstance(event, RunStartedEvent):
            if self.ended:
                self._reset()
            self.ended = None
            if event.input is not None:
                self._learn_owners(event.input.messages, replace=False)
        elif isinstance(event, RunErrorEvent):
            self.ended = name
        elif isinstance(event, RunFinishedEvent):
            self.ended = name
            self._check_all_closed()

    def _check_all_closed(self) -> None:
        """Check that a run that finishes leaves nothing open."""
        still_open = [("steps", [name for _, name in self._steps])]
        still_open += [(kind.plural, list(ids)) for kind, ids in self._open.items()]
        still_open.append(("subagents", list(self._subagents)))
        for plural, ids in still_open:
            if ids:
                raise StreamError(
                    f"Cannot send 'RUN_FINISHED' while {plural} are still active: "
                    f"{', '.join(ids)}"
                )

    def _check_open(self, event: BaseEvent, kind: _Kind) -> None:
        """Check an event that opens a message, a tool call or a reasoning span."""
        item = _id_of(event, kind)
        if item in self._open[kind]:
            raise StreamError(
                f"Cannot send '{event.type.value}': A {kind.noun} with ID '{item}' is "
                "already in progress"
            )
        self._open[kind][item] = None
        owner: str | None = getattr(event, "subagent_run_id", None)
        if (
            isinstance(event, ToolCallStartEvent)
            and event.parent_message_id is not None
        ):
            parent = ("message", event.parent_message_id)
            self._check_tag(event, parent, "parent message")
            owner = owner or self._owners.get(parent)
        key = (kind.owners, item)
        self._check_tag(event, key, kind.noun)
        self._owners.setdefault(key, owner)

    def _check_continue(self, event: BaseEvent, kind: _Kind) -> None:
        """Check an event that adds to an open item or closes it."""
        item = _id_of(event, kind)
        if item not in self._open[kind]:
            raise StreamError(
                f"Cannot send '{event.type.value}': No active {kind.noun} found with ID "
                f"'{item}'"
            )
        self._check_tag(event, (kind.owners, item), kind.noun)

    def _check_tag(self, event: BaseEvent, key: tuple[str, str], noun: str) -> None:
        """Check that an event names the subagent that owns the item, or names none."""
        tag: str | None = getattr(event, "subagent_run_id", None)
        if tag is not None and key in self._owners and self._owners[key] != tag:
            raise StreamError(
                f"Cannot send '{event.type.value}': subagentRunId '{tag}' does not match the "
                f"{noun} '{key[1]}', which belongs to "
                f"'{self._owners[key] or '(the agent itself)'}'"
            )

    def _check_step(self, event: StepStartedEvent | StepFinishedEvent) -> None:
        """Check that a step is opened once and finished by whoever opened it."""
        step = (event.subagent_run_id, event.step_name)
        if isinstance(event, StepStartedEvent):
            if step in self._steps:
                raise StreamError(f"Step '{event.step_name}' is already active")
            self._steps[step] = None
        elif step in self._steps:
            del self._steps[step]
        else:
            raise StreamError(
                f"Cannot send 'STEP_FINISHED' for step '{event.step_name}' that was not "
                "started by the same agent"
            )

    def _check_subagent(
        self, event: SubagentStartedEvent | SubagentFinishedEvent | SubagentErrorEvent
    ) -> None:
        """Check that a subagent starts once and ends after it started."""
        subagent = event.subagent_run_id
        if isinstance(event, SubagentStartedEvent):
            if subagent in self._subagents or subagent in self._closed_subagents:
                raise StreamError(
                    f"Cannot send 'SUBAGENT_STARTED': subagent '{subagent}' has already "
                    "started in this run"
                )
            self._subagents[subagent] = None
            parent = event.parent_subagent_run_id
            known = {*self._subagents, *self._closed_subagents} - {subagent}
            if parent is not None and parent not in known:
                raise StreamError(
                    f"Cannot send 'SUBAGENT_STARTED': parentSubagentRunId '{parent}' has "
                    "not been started in this run"
                )
        elif subagent not in self._subagents:
            raise StreamError(
                f"Cannot send '{event.type.value}': no active subagent found with ID "
                f"'{subagent}'"
            )
        else:
            del self._subagents[subagent]
            self._closed_subagents.add(subagent)

    def _check_owner(self, event: BaseEvent) -> None:
        """Learn or check who owns the item of an event that opens and closes nothing."""
        if isinstance(event, MessagesSnapshotEvent):
            self._learn_owners(event.messages, replace=True)
        elif isinstance(event, ToolCallResultEvent):
            self._owners[("message", event.message_id)] = event.subagent_run_id
        elif isinstance(event, ActivitySnapshotEvent):
            key = ("activity", event.message_id)
            if event.replace is False:
                self._check_tag(event, key, "activity")
                self._owners.setdefault(key, event.subagent_run_id)
            else:
                self._owners[key] = event.subagent_run_id
        elif isinstance(event, ActivityDeltaEvent):
            self._check_tag(event, ("activity", event.message_id), "activity")
        elif isinstance(event, ReasoningEncryptedValueEvent):
            groups = (
                ("tool",) if event.subtype == "tool-call" else ("message", "reasoning")
            )
            for group in groups:
                if (group, event.entity_id) in self._owners:
                    self._check_tag(event, (group, event.entity_id), group)
                    break

    def _learn_owners(self, messages: list[Message], *, replace: bool) -> None:
        """Take the owners of messages the stream restates, and of their tool calls."""
        groups = {"reasoning": "reasoning", "activity": "activity"}
        for message in messages:
            keys = [(groups.get(message.role or "", "message"), message.id)]
            calls = getattr(message, "tool_calls", None) or []
            keys += [("tool", call.id) for call in calls]
            for key in keys:
                if replace or key not in self._owners:
                    self._owners[key] = message.subagent_run_id


def _id_of(event: BaseEvent, kind: _Kind) -> str:
    """Return the id of the item an event is about."""
    return str(getattr(event, kind.id_field))
