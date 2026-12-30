"""Checks a saved stream of an agent against the rules of AG-UI."""

from __future__ import annotations

from collections import Counter
from typing import Literal
from uuid import uuid4

from ag_ui.core import (
    BaseEvent,
    MessagesSnapshotEvent,
    RunAgentInput,
    RunErrorEvent,
    RunFinishedCancelledOutcome,
    RunFinishedEvent,
    RunFinishedInterruptOutcome,
    ToolCallResultEvent,
    ToolCallStartEvent,
    ToolMessage,
    UserMessage,
)
from pydantic import BaseModel, Field

from ag_ui_kit.client.agent import HttpAgent
from ag_ui_kit.client.chunks import ChunkExpander
from ag_ui_kit.client.enforce import parse_event
from ag_ui_kit.client.errors import StreamError
from ag_ui_kit.client.sse import parse_data, split_events
from ag_ui_kit.client.verify import Verifier
from ag_ui_kit.config import PROTOCOL_VERSION


class StreamProblem(BaseModel):
    """One broken rule, or one part of an event that AG-UI does not describe."""

    event: int = Field(
        description="Number of the event, from 1. A rule on the end of the stream has the "
        "number of the last event"
    )
    message: str = Field(description="What is wrong")


class OpenCall(BaseModel):
    """A tool call without a result."""

    id: str = Field(description="Id of the call")
    name: str = Field(description="Name of the tool")


class OpenInterrupt(BaseModel):
    """Something the agent asks for at the end of the stream."""

    id: str = Field(description="Id of the interrupt, which the answer names")
    reason: str = Field(description="Why the agent stopped")
    message: str | None = Field(default=None, description="What it asks")


class StreamCheck(BaseModel):
    """The result of `check_stream`."""

    valid: bool = Field(description="Whether the stream breaks no rule")
    events: dict[str, int] = Field(description="How often each event type occurs")
    ended: Literal["success", "interrupt", "cancelled", "error"] | None = Field(
        description="How the last run ended, or null when it did not"
    )
    calls_without_result: list[OpenCall] = Field(
        description="Tool calls without a result. The interface answers those of its own "
        "tools, and those of an approval have their result in the next run"
    )
    open_interrupts: list[OpenInterrupt] = Field(description="What the agent waits for")
    errors: list[StreamProblem] = Field(description="The broken rules")
    warnings: list[StreamProblem] = Field(
        description="Parts that AG-UI does not describe, which a client leaves out"
    )


def check_stream(text: str) -> StreamCheck:  # noqa: C901
    """Check the events of a stream, and go on after an error to find every one.

    Args:
        text: The Server-Sent Events of one answer of an agent, such as the output of
            `curl --no-buffer`.

    Returns:
        What the stream holds and each rule of AG-UI it breaks.

    Raises:
        StreamError: The text holds no event at all.
    """
    expander, verifier = ChunkExpander(), Verifier()
    counts: Counter[str] = Counter()
    errors: list[StreamProblem] = []
    warnings: list[StreamProblem] = []
    calls: dict[str, str] = {}
    last_end: RunFinishedEvent | RunErrorEvent | None = None
    number = 0
    for data in split_events(text):
        number += 1
        notes: list[str] = []
        expanded: list[BaseEvent] = []
        try:
            event = parse_event(parse_data(data), notes.append)
            if event is not None:
                counts[event.type.value] += 1
                expanded = expander.expand(event)
        except StreamError as error:
            errors.append(StreamProblem(event=number, message=str(error)))
        warnings.extend(StreamProblem(event=number, message=note) for note in notes)
        for part in expanded:
            try:
                verifier.check(part)
            except StreamError as error:
                errors.append(StreamProblem(event=number, message=str(error)))
            if isinstance(part, ToolCallStartEvent):
                calls[part.tool_call_id] = part.tool_call_name
            elif isinstance(part, ToolCallResultEvent):
                calls.pop(part.tool_call_id, None)
            elif isinstance(part, MessagesSnapshotEvent):
                for restated in part.messages:
                    if isinstance(restated, ToolMessage):
                        calls.pop(restated.tool_call_id, None)
            elif isinstance(part, RunFinishedEvent | RunErrorEvent):
                last_end = part
    if number == 0:
        raise StreamError(
            "there is no event in the text. Save the answer of the agent as it was sent, "
            "with its lines that start with data:"
        )
    if verifier.ended is None:
        message = "the stream ended before the run did: no RUN_FINISHED or RUN_ERROR"
        errors.append(StreamProblem(event=number, message=message))
        last_end = None
    outcome = last_end.outcome if isinstance(last_end, RunFinishedEvent) else None
    interrupts = (
        outcome.interrupts if isinstance(outcome, RunFinishedInterruptOutcome) else []
    )
    return StreamCheck(
        valid=not errors,
        events=dict(counts),
        ended=_ending(last_end),
        calls_without_result=[OpenCall(id=i, name=name) for i, name in calls.items()],
        open_interrupts=[
            OpenInterrupt(id=i.id, reason=i.reason, message=i.message)
            for i in interrupts
        ],
        errors=errors,
        warnings=warnings,
    )


async def check_agent(url: str, message: str) -> StreamCheck:
    """Post one message to a live agent and check its answer.

    The agent runs its tools and may call a paid model.

    Args:
        url: Address of the agent's AG-UI endpoint.
        message: The message of the user.

    Returns:
        What the answer holds and each rule of AG-UI it breaks.

    Raises:
        AgentError: The agent cannot be reached, or it refused the run.
        StreamError: The answer holds no event.
    """
    run_input = RunAgentInput(
        thread_id=str(uuid4()),
        run_id=str(uuid4()),
        protocol_version=PROTOCOL_VERSION,
        state={},
        messages=[UserMessage(id=str(uuid4()), content=message)],
        tools=[],
        context=[],
        forwarded_props={},
    )
    return check_stream(await HttpAgent(url).fetch(run_input))


def _ending(
    event: RunFinishedEvent | RunErrorEvent | None,
) -> Literal["success", "interrupt", "cancelled", "error"] | None:
    """Name how a run ended."""
    if event is None:
        return None
    if isinstance(event, RunErrorEvent):
        return "error"
    if isinstance(event.outcome, RunFinishedInterruptOutcome):
        return "interrupt"
    if isinstance(event.outcome, RunFinishedCancelledOutcome):
        return "cancelled"
    return "success"
