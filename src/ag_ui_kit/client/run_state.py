"""Keeps the messages, the state and the open interrupts of a thread as its events arrive."""

from __future__ import annotations

from collections.abc import Iterable
from copy import deepcopy
from typing import Any

import jsonpatch
import jsonpointer
from ag_ui.core import (
    ActivityDeltaEvent,
    ActivityMessage,
    ActivitySnapshotEvent,
    AssistantMessage,
    BaseEvent,
    DeveloperMessage,
    FunctionCall,
    Interrupt,
    Message,
    MessagesSnapshotEvent,
    ReasoningEncryptedValueEvent,
    ReasoningMessage,
    ReasoningMessageContentEvent,
    ReasoningMessageStartEvent,
    RunFinishedEvent,
    RunFinishedInterruptOutcome,
    RunStartedEvent,
    StateDeltaEvent,
    StateSnapshotEvent,
    SystemMessage,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCall,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
    ToolMessage,
    UserMessage,
)
from pydantic import BaseModel

from ag_ui_kit.client.enforce import Warn
from ag_ui_kit.client.errors import StreamError
from ag_ui_kit.config import MAX_EVENT_SIZE, MAX_JSON_DEPTH

_TEXT_MESSAGES: dict[str, type[Message]] = {
    "assistant": AssistantMessage,
    "developer": DeveloperMessage,
    "system": SystemMessage,
    "user": UserMessage,
}


class RunState:
    """The conversation of one thread, as the events of its runs built it."""

    def __init__(self, messages: Iterable[Message] = (), state: Any = None) -> None:
        """Start from a conversation the application already has.

        Args:
            messages: The messages so far.
            state: The state the first run starts from. None is the empty object.
        """
        self.messages: list[Message] = list(messages)
        self.state: Any = {} if state is None else state
        self.interrupts: list[Interrupt] = []
        """What the last run asks for, empty when it did not end with an interrupt."""
        self.repeated_calls: set[str] = set()
        """Ids of calls that already had a result when this run started them again. AG-UI
        gives each call its own id, so what the run says about them is left out."""
        self.corrected_calls: set[str] = set()
        """Ids of failed calls for which the last snapshot had another result, and no
        error."""
        # What the agent said of each call that it streamed as failed
        self._failed: dict[str, Any] = {}
        # Calls without a result that a run started again, until their arguments arrive
        self._restarted: set[str] = set()

    def apply(self, event: BaseEvent, warn: Warn) -> None:  # noqa: C901
        """Take one event into the messages, the state or the interrupts.

        Args:
            event: The next event of a checked stream.
            warn: Called with a sentence when a patch cannot be applied.

        Raises:
            StreamError: A message, the arguments of a call or a patched value pass the
                limit on size, or a patched value is nested too deep.
        """
        if isinstance(event, RunStartedEvent):
            self._start_run(event)
        elif isinstance(event, RunFinishedEvent):
            outcome = event.outcome
            interrupted = isinstance(outcome, RunFinishedInterruptOutcome)
            self.interrupts = list(outcome.interrupts) if interrupted else []  # type: ignore[union-attr]
        elif isinstance(event, StateSnapshotEvent):
            self.state = event.snapshot
        elif isinstance(event, StateDeltaEvent):
            self.state = _patched(self.state, event.delta, "state", warn)
        elif isinstance(event, MessagesSnapshotEvent):
            self._replace_messages(event.messages)
        elif isinstance(event, ActivitySnapshotEvent | ActivityDeltaEvent):
            self._apply_activity(event, warn)
        elif isinstance(event, ToolCallResultEvent):
            if event.tool_call_id not in self.repeated_calls:
                self._add_result(event)
        elif isinstance(
            event, ToolCallStartEvent | ToolCallArgsEvent | ToolCallEndEvent
        ):
            self._apply_tool_call(event, warn)
        elif isinstance(event, ReasoningEncryptedValueEvent):
            self._set_encrypted_value(event)
        else:
            self._apply_text(event)

    def find(self, message_id: str) -> Message | None:
        """Return the message with an id.

        Args:
            message_id: Id of the message.

        Returns:
            The message, or None when there is none.
        """
        # From the end, because events concern the latest messages
        for message in reversed(self.messages):
            if message.id == message_id:
                return message
        return None

    def find_call(self, tool_call_id: str) -> ToolCall | None:
        """Return the tool call with an id.

        Args:
            tool_call_id: Id of the call.

        Returns:
            The latest call with that id, or None when there is none.
        """
        for message in reversed(self.messages):
            for call in _calls_of(message):
                if call.id == tool_call_id:
                    return call
        return None

    def unanswered_calls(self) -> list[ToolCall]:
        """List the tool calls that have no result.

        Returns:
            The calls, in the order they were made.
        """
        answered = {m.tool_call_id for m in self.messages if isinstance(m, ToolMessage)}
        return [
            call
            for message in self.messages
            for call in _calls_of(message)
            if call.id not in answered
        ]

    def add_tool_message(self, answer: ToolMessage) -> None:
        """Put the result of a tool call behind the message that made the call.

        A model refuses a history in which another message stands between the two.

        Args:
            answer: The result.
        """
        place = len(self.messages)
        for index in range(len(self.messages) - 1, -1, -1):
            if any(
                call.id == answer.tool_call_id
                for call in _calls_of(self.messages[index])
            ):
                place = index + 1
                while place < len(self.messages) and isinstance(
                    self.messages[place], ToolMessage | ActivityMessage
                ):
                    place += 1
                break
        self.messages.insert(place, answer)

    def _start_run(self, event: RunStartedEvent) -> None:
        """Forget the last run's interrupts, and take messages the agent restates."""
        self.interrupts = []
        self.repeated_calls = set()
        self._restarted = set()
        known = {message.id for message in self.messages}
        for message in event.input.messages if event.input else []:
            if message.id not in known:
                self.messages.append(message.model_copy(deep=True))

    def _apply_text(self, event: BaseEvent) -> None:
        """Open a text or reasoning message, or add to it."""
        if isinstance(event, TextMessageStartEvent):
            message = self.find(event.message_id)
            if message is None:
                values: dict[str, Any] = {"id": event.message_id, "content": ""}
                if event.name is not None:
                    values["name"] = event.name
                message = _TEXT_MESSAGES[event.role or "assistant"](
                    **values, subagent_run_id=event.subagent_run_id
                )
                self.messages.append(message)
        elif isinstance(event, ReasoningMessageStartEvent):
            message = self.find(event.message_id)
            if message is None:
                message = ReasoningMessage(
                    id=event.message_id,
                    content="",
                    subagent_run_id=event.subagent_run_id,
                )
                self.messages.append(message)
        elif isinstance(event, TextMessageContentEvent | ReasoningMessageContentEvent):
            message = self.find(event.message_id)
            if message is not None and not isinstance(message.content, list | dict):
                message.content = _joined(message.content, event.delta, "a message")
        elif isinstance(event, TextMessageEndEvent):
            message = self.find(event.message_id)
        else:
            return
        _merge_metadata(message, event)

    def _apply_tool_call(
        self,
        event: ToolCallStartEvent | ToolCallArgsEvent | ToolCallEndEvent,
        warn: Warn,
    ) -> None:
        """Open a tool call on its message, or add to its arguments."""
        call = self.find_call(event.tool_call_id)
        if isinstance(event, ToolCallStartEvent) and self._has_result(call):
            self.repeated_calls.add(event.tool_call_id)
            warn(
                f"the id {event.tool_call_id!r} belongs to an earlier tool call that has "
                "its result, so the new call is left out"
            )
        if event.tool_call_id in self.repeated_calls:
            return
        if isinstance(event, ToolCallStartEvent) and call is None:
            call = ToolCall(
                id=event.tool_call_id,
                function=FunctionCall(name=event.tool_call_name, arguments=""),
            )
            parent = self._parent_of(event)
            parent.tool_calls = [*(parent.tool_calls or []), call]
        elif isinstance(event, ToolCallStartEvent):
            # LangGraph states a call again when it goes on after an approval
            self._restarted.add(event.tool_call_id)
        elif isinstance(event, ToolCallArgsEvent) and call is not None:
            if event.tool_call_id in self._restarted:
                self._restarted.discard(event.tool_call_id)
                call.function.arguments = ""
            call.function.arguments = _joined(
                call.function.arguments, event.delta, "the arguments of a tool call"
            )
        _merge_metadata(call, event)

    def _has_result(self, call: ToolCall | None) -> bool:
        """Tell whether a call has its result."""
        return call is not None and any(
            isinstance(message, ToolMessage) and message.tool_call_id == call.id
            for message in self.messages
        )

    def _parent_of(self, event: ToolCallStartEvent) -> AssistantMessage:
        """Return the assistant message a call belongs to, new when the agent sent none."""
        parent = self.find(event.parent_message_id) if event.parent_message_id else None
        if isinstance(parent, AssistantMessage):
            return parent
        # A message of another role with that id cannot hold calls, so the call names its own
        taken = parent is not None or event.parent_message_id is None
        message_id = event.tool_call_id if taken else str(event.parent_message_id)
        while self.find(message_id) is not None:
            message_id = f"{message_id}-call"
        created = AssistantMessage(
            id=message_id,
            subagent_run_id=event.subagent_run_id,
        )
        self.messages.append(created)
        return created

    def _add_result(self, event: ToolCallResultEvent) -> None:
        """Add the result of a call, or replace the one with the same message id."""
        error = error_of(event)
        self.corrected_calls.discard(event.tool_call_id)
        if error is None:
            self._failed.pop(event.tool_call_id, None)
        else:
            self._failed[event.tool_call_id] = event.content
        answer = ToolMessage(
            id=event.message_id,
            tool_call_id=event.tool_call_id,
            content=event.content,
            error=error,
            subagent_run_id=event.subagent_run_id,
            metadata=event.metadata,
        )
        for index, message in enumerate(self.messages):
            if (
                isinstance(message, ToolMessage)
                and message.id == event.message_id
                and message.tool_call_id == event.tool_call_id
            ):
                self.messages[index] = answer
                return
        self.add_tool_message(answer)

    def _apply_activity(
        self, event: ActivitySnapshotEvent | ActivityDeltaEvent, warn: Warn
    ) -> None:
        """Create, replace or patch an activity message."""
        current = self.find(event.message_id)
        if isinstance(event, ActivityDeltaEvent):
            if not isinstance(current, ActivityMessage):
                warn(
                    f"no activity {event.message_id!r} to change, so its patch is left out"
                )
                return
            name = f"activity {event.message_id!r}"
            content = _patched(current.content, event.patch, name, warn)
            if isinstance(content, dict):
                current.content = content
            current.activity_type = event.activity_type
        elif not isinstance(current, ActivityMessage):
            current = ActivityMessage(
                id=event.message_id,
                activity_type=event.activity_type,
                content=event.content,
                subagent_run_id=event.subagent_run_id,
            )
            self.messages.append(current)
        elif event.replace is not False:
            current.activity_type = event.activity_type
            current.content = event.content
            current.subagent_run_id = event.subagent_run_id
        _merge_metadata(current, event)

    def _replace_messages(self, messages: list[Message]) -> None:
        """Take the messages of a snapshot by id, in place of the ones it leaves out.

        Activity and reasoning stay when the snapshot has none of their kind, because an
        agent that does not store them cannot restate them.
        """
        self.corrected_calls = {
            message.tool_call_id
            for message in messages
            if isinstance(message, ToolMessage)
            and message.error is None
            # An agent of AG-UI 1.0 can leave the error out of the same result
            and self._failed.get(message.tool_call_id, message.content)
            != message.content
        }
        for call_id in self.corrected_calls:
            del self._failed[call_id]
        new = {message.id: message.model_copy(deep=True) for message in messages}
        restated = {type(message) for message in messages}
        kept: list[Message] = []
        for message in self.messages:
            if message.id in new:
                kept.append(new.pop(message.id))
            elif (
                isinstance(message, ActivityMessage | ReasoningMessage)
                and type(message) not in restated
            ):
                kept.append(message)
        self.messages = [*kept, *new.values()]

    def _set_encrypted_value(self, event: ReasoningEncryptedValueEvent) -> None:
        """Store a value the model's provider wants back on the next run."""
        target: Message | ToolCall | None
        if event.subtype == "tool-call":
            target = self.find_call(event.entity_id)
        else:
            target = self.find(event.entity_id)
        if target is not None and "encrypted_value" in type(target).model_fields:
            target.encrypted_value = event.encrypted_value  # type: ignore[union-attr]


def error_of(event: ToolCallResultEvent) -> str | None:
    """Return why a tool failed, from the result that the agent streams.

    Args:
        event: The result.

    Returns:
        The reason, which can be empty, or None when the agent reports no failure.
    """
    # A field of the AG-UI 1.1 draft, which the model of 1.0 only carries
    error = getattr(event, "error", None)
    return error if isinstance(error, str) else None


def _calls_of(message: Message) -> list[ToolCall]:
    """Return the tool calls of a message, none for one that cannot have any."""
    return (message.tool_calls or []) if isinstance(message, AssistantMessage) else []


def _joined(text: str | None, delta: str, what: str) -> str:
    """Add a piece of streamed text, up to the limit on its size."""
    joined = (text or "") + delta
    if len(joined) > MAX_EVENT_SIZE:
        raise StreamError(
            f"{what} is longer than {MAX_EVENT_SIZE} characters, the limit"
        )
    return joined


def _patched(value: Any, operations: list[Any], what: str, warn: Warn) -> Any:
    """Return a value with a JSON Patch applied, or the value itself when one step fails."""
    patch = [
        operation.model_dump(by_alias=True, mode="json")
        if isinstance(operation, BaseModel)
        else operation
        for operation in operations
    ]
    try:
        # A step that fails changes nothing, so the steps work on a copy
        changed = deepcopy(value)
        # A copied value takes a few characters in the patch and any size in the result, so
        # a short patch could double the state again and again
        size = _measure(value)[0] if any(_moves(step) for step in patch) else 0
        for step in patch:
            operation = jsonpatch.JsonPatch([step])
            added = step.get("value")
            if _moves(step) and "from" in step:
                added = jsonpointer.resolve_pointer(changed, step["from"])
                size += _measure(added)[0]
                if size > MAX_EVENT_SIZE:
                    raise StreamError(
                        f"a patch makes the {what} longer than {MAX_EVENT_SIZE} "
                        "characters, the limit"
                    )
            if str(step["path"]).count("/") + _measure(added)[1] > MAX_JSON_DEPTH:
                raise StreamError(
                    f"a patch nests the {what} deeper than {MAX_JSON_DEPTH} levels"
                )
            changed = operation.apply(changed, in_place=True)
        # Many patches that are small one by one could fill the memory
        if _measure(changed)[0] > MAX_EVENT_SIZE:
            raise StreamError(
                f"a patch makes the {what} longer than {MAX_EVENT_SIZE} characters, the "
                "limit"
            )
        return changed
    except (
        jsonpatch.JsonPatchException,
        jsonpointer.JsonPointerException,
        # What jsonpatch lets through when a path runs into a text, a number or null
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
    ) as error:
        warn(f"Failed to apply {what} patch, so the value before it stays: {error}")
        return value


def _moves(step: Any) -> bool:
    """Tell whether a step of a patch takes its value from the document."""
    return isinstance(step, dict) and step.get("op") in ("copy", "move")


def _measure(value: Any) -> tuple[int, int]:
    """Return about how many characters a value has as JSON, and how deep it is nested."""
    size = deepest = 0
    left = [(value, 1)]
    while left:
        current, depth = left.pop()
        size += 2
        if isinstance(current, str):
            size += len(current)
        elif isinstance(current, dict | list):
            deepest = max(deepest, depth)
            if isinstance(current, dict):
                size += sum(len(str(key)) + 3 for key in current)
                current = list(current.values())
            left.extend((child, depth + 1) for child in current)
    return size, deepest


def _merge_metadata(target: BaseModel | None, event: BaseEvent) -> None:
    """Add the metadata of an event to the item it is about, the last value for each key."""
    if target is not None and event.metadata:
        current = getattr(target, "metadata", None) or {}
        target.metadata = {**current, **event.metadata}  # type: ignore[attr-defined]
