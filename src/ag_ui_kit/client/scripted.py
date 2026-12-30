"""An agent with a fixed script, to test an interface without a model."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Iterable,
    MutableMapping,
    Sequence,
)
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from ag_ui.core import (
    ActivitySnapshotEvent,
    AgentCapabilities,
    BaseEvent,
    Interrupt,
    ReasoningEndEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    RunAgentInput,
    RunErrorEvent,
    RunFinishedEvent,
    RunFinishedInterruptOutcome,
    RunFinishedSuccessOutcome,
    RunStartedEvent,
    StateDeltaEvent,
    StateSnapshotEvent,
    SubagentErrorEvent,
    SubagentFinishedEvent,
    SubagentFinishedSuccessOutcome,
    SubagentFinishedSuspendedOutcome,
    SubagentStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    TokenUsage,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
)
from ag_ui.encoder import EventEncoder
from pydantic import ValidationError

from ag_ui_kit.client.agent import process_events
from ag_ui_kit.client.errors import AgentError, AgUiKitError
from ag_ui_kit.client.inspector import seen, text_of
from ag_ui_kit.client.run_state import RunState
from ag_ui_kit.client.tools import as_text
from ag_ui_kit.config import PROTOCOL_VERSION

__all__ = [
    "ScriptedAgent",
    "Step",
    "ask_approval",
    "call_frontend_tool",
    "call_tool",
    "delegate",
    "fail",
    "finish_tool",
    "patch_state",
    "report_usage",
    "say",
    "set_state",
    "show_activity",
    "think",
]


@dataclass(frozen=True)
class Step:
    """One thing a scripted agent does. The functions of this module make them."""

    make: Callable[[RunAgentInput], list[BaseEvent | Interrupt]]
    """Makes the events for a request, with new ids. An interrupt ends the run."""
    usage: TokenUsage | None = None
    """What the last event of the run says about its tokens."""


Run = Step | Sequence[Step] | Callable[[RunAgentInput], Step | Sequence[Step]]
"""What the agent does in one run, or a function of the request that returns it."""


def say(text: str) -> Step:
    """Stream a text, word by word.

    Args:
        text: The text, with Markdown formatting.

    Returns:
        The step.
    """

    def events(_: RunAgentInput) -> list[BaseEvent | Interrupt]:
        message_id = str(uuid4())
        words = re.findall(r"\s*\S+|\s+$", text)
        return [
            TextMessageStartEvent(message_id=message_id, role="assistant"),
            *[TextMessageContentEvent(message_id=message_id, delta=w) for w in words],
            TextMessageEndEvent(message_id=message_id),
        ]

    return Step(events)


def think(text: str = "") -> Step:
    """Think before the answer, word by word.

    Args:
        text: The thoughts. Without them, the agent only says that it thinks.

    Returns:
        The step.
    """

    def events(_: RunAgentInput) -> list[BaseEvent | Interrupt]:
        message_id = str(uuid4())
        message: list[BaseEvent | Interrupt] = [
            ReasoningMessageStartEvent(message_id=message_id, role="reasoning"),
            *[
                ReasoningMessageContentEvent(message_id=message_id, delta=word)
                for word in re.findall(r"\s*\S+|\s+$", text)
            ],
            ReasoningMessageEndEvent(message_id=message_id),
        ]
        return [
            ReasoningStartEvent(message_id=message_id),
            *(message if text else []),
            ReasoningEndEvent(message_id=message_id),
        ]

    return Step(events)


def call_tool(
    name: str,
    arguments: dict[str, Any] | None = None,
    *,
    result: Any,
    error: str | None = None,
) -> Step:
    """Call a tool of the agent and return its result.

    Args:
        name: Name of the tool.
        arguments: The arguments of the call.
        result: What the tool returns, any JSON value.
        error: Why the tool failed. The call then looks failed.

    Returns:
        The step.
    """

    def events(_: RunAgentInput) -> list[BaseEvent | Interrupt]:
        call_id = str(uuid4())
        answer = ToolCallResultEvent(
            message_id=str(uuid4()), tool_call_id=call_id, content=as_text(result)
        )
        if error is not None:
            # AG-UI 1.0 has no such field, and its model carries one that it does not know
            answer = ToolCallResultEvent.model_validate(
                {**answer.model_dump(), "error": error}
            )
        return [*_call(call_id, name, arguments), answer]

    return Step(events)


def call_frontend_tool(name: str, arguments: dict[str, Any] | None = None) -> Step:
    """Call a tool of the interface. The run ends, and the next one has the result.

    Args:
        name: Name of the front-end tool.
        arguments: The arguments of the call.

    Returns:
        The step.
    """
    return Step(lambda _: [*_call(str(uuid4()), name, arguments)])


def ask_approval(
    name: str, arguments: dict[str, Any] | None = None, *, message: str | None = None
) -> Step:
    """Call a tool that needs the user's approval. The run ends with an interrupt.

    Args:
        name: Name of the tool.
        arguments: The arguments of the call.
        message: What the user is asked.

    Returns:
        The step.
    """

    def events(_: RunAgentInput) -> list[BaseEvent | Interrupt]:
        call_id = str(uuid4())
        interrupt = Interrupt(
            id=f"int-{call_id}",
            reason="tool_call",
            tool_call_id=call_id,
            message=message or f"Approve {name}?",
        )
        return [*_call(call_id, name, arguments), interrupt]

    return Step(events)


def finish_tool(result: Any, *, name: str | None = None) -> Step:
    """Return the result of a call from the run before, once the user approved it.

    Args:
        result: What the tool returns, any JSON value.
        name: Name of the tool, when the run before asked for more than one approval.

    Returns:
        The step.
    """

    def events(run_input: RunAgentInput) -> list[BaseEvent | Interrupt]:
        for call in RunState(run_input.messages).unanswered_calls():
            if name in (None, call.function.name):
                return [
                    ToolCallResultEvent(
                        message_id=str(uuid4()),
                        tool_call_id=call.id,
                        content=as_text(result),
                    )
                ]
        raise AgentError(f"no call of {name or 'a tool'} waits for a result")

    return Step(events)


def set_state(state: Any) -> Step:
    """Send the whole shared state.

    Args:
        state: The state, any JSON value.

    Returns:
        The step.
    """
    return Step(lambda _: [StateSnapshotEvent(snapshot=state)])


def patch_state(operations: list[dict[str, Any]]) -> Step:
    """Change a part of the shared state.

    Args:
        operations: A JSON Patch, such as `[{"op": "remove", "path": "/orders/0"}]`.

    Returns:
        The step.
    """
    return Step(lambda _: [StateDeltaEvent.model_validate({"delta": operations})])


def show_activity(activity_type: str, content: dict[str, Any]) -> Step:
    """Report progress that is not part of the conversation.

    Args:
        activity_type: The type of the activity.
        content: What it holds.

    Returns:
        The step.
    """
    return Step(
        lambda _: [
            ActivitySnapshotEvent(
                message_id=str(uuid4()), activity_type=activity_type, content=content
            )
        ]
    )


def report_usage(
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    *,
    model: str | None = None,
    provider: str | None = None,
    **parts: int | None,
) -> Step:
    """Say at the end of the run how many tokens it took, with those of its sub-agents.

    Args:
        input_tokens: What the model read. None leaves the count out.
        output_tokens: What the model wrote.
        model: Name of the model.
        provider: Name of its provider.
        **parts: The other counts of AG-UI: `total_tokens`, `reasoning_tokens`,
            `cached_input_tokens` and `cache_write_input_tokens`.

    Returns:
        The step. A second one in a run adds the tokens of another model.
    """
    usage = TokenUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        model=model,
        provider=provider,
        **parts,
    )
    return Step(lambda _: [], usage)


def delegate(
    name: str,
    steps: Step | Sequence[Step],
    *,
    description: str = "",
    error: str = "",
    subagent_id: str = "",
) -> Step:
    """Let a sub-agent do some steps, which may hold another `delegate`.

    Args:
        name: Name of the sub-agent.
        steps: What it does. After a step that asks for an approval, it waits.
        description: What the sub-agent is for.
        error: Why it fails after its steps. Without it, it succeeds.
        subagent_id: Its id. With the id of a sub-agent that waits, that one goes on.

    Returns:
        The step.
    """

    def events(run_input: RunAgentInput) -> list[BaseEvent | Interrupt]:
        own_id = subagent_id or str(uuid4())
        made: list[BaseEvent | Interrupt] = []
        for step in [steps] if isinstance(steps, Step) else steps:
            made += [_owned_by(own_id, event) for event in step.make(run_input)]
        asked = [event.id for event in made if isinstance(event, Interrupt)]
        end: BaseEvent
        if error:
            end = SubagentErrorEvent(subagent_run_id=own_id, message=error)
        elif asked:
            outcome = SubagentFinishedSuspendedOutcome(interrupt_ids=asked)
            end = SubagentFinishedEvent(subagent_run_id=own_id, outcome=outcome)
        else:
            end = SubagentFinishedEvent(
                subagent_run_id=own_id, outcome=SubagentFinishedSuccessOutcome()
            )
        start = SubagentStartedEvent(
            subagent_run_id=own_id, name=name, description=description or None
        )
        return [start, *made, end]

    return Step(events)


def fail(message: str) -> Step:
    """End the run with an error of the agent.

    Args:
        message: What went wrong.

    Returns:
        The step.
    """
    return Step(lambda _: [RunErrorEvent(message=message)])


_Message = MutableMapping[str, Any]
_Receive = Callable[[], Awaitable[_Message]]
_Send = Callable[[_Message], Awaitable[None]]
_App = Callable[[_Message, _Receive, _Send], Awaitable[None]]


class ScriptedAgent:
    """An agent that follows a script, one entry for each run.

    A `ChatSession`, a channel and a test use it in place of an address. `app` serves the same
    script over HTTP.

    Example:
        ```python
        agent = ScriptedAgent([
            [call_tool("list_orders", result=[{"id": 1042}]), say("One order is late.")],
            say("You are welcome."),
        ])
        ```
    """

    def __init__(
        self,
        runs: Iterable[Run],
        *,
        capabilities: AgentCapabilities | None = None,
        delay: float = 0.0,
        repeat: bool = False,
    ) -> None:
        """Prepare the script.

        Args:
            runs: What to do in each run: a step, a list of steps, or a function of the
                request that returns one of these. An answered approval or front-end tool
                starts a run of its own.
            capabilities: What the agent says it supports.
            delay: Seconds to wait before each event, to watch the text arrive.
            repeat: Whether the first entry follows the last one. Without it, a run more
                than the script has is an error, so a test sees it.
        """
        self._runs = list(runs)
        self._capabilities = capabilities
        self._delay = delay
        self._repeat = repeat
        self.inputs: list[RunAgentInput] = []
        """The requests so far, to check in a test."""

    async def run(self, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
        """Play the next entry of the script.

        Args:
            run_input: The request, which is kept in `inputs`.

        Yields:
            The events of the run.

        Raises:
            AgentError: The script has no more entries.
            StreamError: The events of an entry break a rule of AG-UI.
        """

        async def values() -> AsyncIterator[Any]:
            for event in self._next_events(run_input):
                await asyncio.sleep(self._delay)
                data = text_of(event)
                seen(data)
                yield json.loads(data)

        warnings: list[str] = []
        async for event in process_events(values(), warnings.append):
            yield event

    async def get_capabilities(self) -> AgentCapabilities | None:
        """Return the capabilities given to the constructor.

        Returns:
            The capabilities, or None.
        """
        return self._capabilities

    @property
    def app(self) -> _App:
        """The script as an ASGI application, for example for `uvicorn.run(agent.app)`."""

        # Uvicorn takes a method for an application of ASGI 2, and a function for one of ASGI 3
        async def serve(scope: _Message, receive: _Receive, send: _Send) -> None:
            await self._serve(scope, receive, send)

        return serve

    async def _serve(self, scope: _Message, receive: _Receive, send: _Send) -> None:
        """Answer a request with the next run of the script."""
        if scope["type"] == "lifespan":
            await _answer_lifespan(receive, send)
            return
        if scope["type"] != "http":
            return
        body = b""
        more = True
        while more:
            part = await receive()
            body += part.get("body", b"")
            more = part.get("more_body", False)
        try:
            run_input = RunAgentInput.model_validate_json(body)
        except ValidationError as error:
            text = f"the request is not a run of AG-UI: {error.errors()[0]['msg']}"
            await _send_head(send, 422, "text/plain")
            await send({"type": "http.response.body", "body": text.encode()})
            return
        encoder = EventEncoder()
        await _send_head(send, 200, "text/event-stream")
        try:
            async for event in self.run(run_input):
                data = encoder.encode(event).encode()
                await send(
                    {"type": "http.response.body", "body": data, "more_body": True}
                )
        except AgUiKitError as error:
            failure = encoder.encode(RunErrorEvent(message=str(error))).encode()
            await send(
                {"type": "http.response.body", "body": failure, "more_body": True}
            )
        await send({"type": "http.response.body", "body": b""})

    def _next_events(self, run_input: RunAgentInput) -> list[BaseEvent]:
        """Return the events of the next entry between the start and the end of a run."""
        number = len(self.inputs)
        self.inputs.append(run_input)
        if self._repeat and self._runs:
            number %= len(self._runs)
        if number >= len(self._runs):
            raise AgentError(
                f"the script has {len(self._runs)} runs, and this is run {number + 1}"
            )
        thread_id, run_id = run_input.thread_id, run_input.run_id
        events: list[BaseEvent] = [
            RunStartedEvent(
                thread_id=thread_id, run_id=run_id, protocol_version=PROTOCOL_VERSION
            )
        ]
        interrupts: list[Interrupt] = []
        steps = _steps_of(self._runs[number], run_input)
        usage = [step.usage for step in steps if step.usage is not None] or None
        for step in steps:
            for event in step.make(run_input):
                if isinstance(event, Interrupt):
                    interrupts.append(event)
                    continue
                if isinstance(event, RunErrorEvent):
                    event = event.model_copy(update={"usage": usage})
                events.append(event)
                if isinstance(event, RunErrorEvent):
                    return events
        outcome: RunFinishedInterruptOutcome | RunFinishedSuccessOutcome
        if interrupts:
            outcome = RunFinishedInterruptOutcome(interrupts=interrupts)
        else:
            started = [
                e.tool_call_id for e in events if isinstance(e, ToolCallStartEvent)
            ]
            done = {
                e.tool_call_id for e in events if isinstance(e, ToolCallResultEvent)
            }
            pending = [call_id for call_id in started if call_id not in done]
            outcome = RunFinishedSuccessOutcome(pending_tool_call_ids=pending or None)
        end = RunFinishedEvent(
            thread_id=thread_id, run_id=run_id, outcome=outcome, usage=usage
        )
        return [*events, end]


def _steps_of(entry: Run, run_input: RunAgentInput) -> list[Step]:
    """Return the steps of one entry of a script."""
    if callable(entry):
        entry = entry(run_input)
    return [entry] if isinstance(entry, Step) else list(entry)


def _owned_by(subagent_id: str, event: BaseEvent | Interrupt) -> BaseEvent | Interrupt:
    """Say that an event comes from a sub-agent, unless it comes from one inside it."""
    field = "subagent_run_id"
    if isinstance(event, SubagentStartedEvent):
        field = "parent_subagent_run_id"
    if field not in type(event).model_fields or getattr(event, field) is not None:
        return event
    return event.model_copy(update={field: subagent_id})


def _call(call_id: str, name: str, arguments: dict[str, Any] | None) -> list[BaseEvent]:
    """Return the events that stream a tool call."""
    text = json.dumps(arguments or {})
    return [
        ToolCallStartEvent(tool_call_id=call_id, tool_call_name=name),
        ToolCallArgsEvent(tool_call_id=call_id, delta=text),
        ToolCallEndEvent(tool_call_id=call_id),
    ]


async def _send_head(send: _Send, status: int, content_type: str) -> None:
    """Send the status and the content type of an HTTP answer."""
    headers = [(b"content-type", content_type.encode())]
    await send({"type": "http.response.start", "status": status, "headers": headers})


async def _answer_lifespan(
    receive: _Receive,
    send: _Send,
) -> None:
    """Tell the server that there is nothing to start or to stop."""
    while True:
        message = await receive()
        await send({"type": f"{message['type']}.complete"})
        if message["type"] == "lifespan.shutdown":
            return
