"""One conversation with an agent: what is shown, what is sent and what waits for an answer."""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from collections.abc import (
    Awaitable,
    Callable,
    Coroutine,
    Iterable,
    Mapping,
    Sequence,
)
from contextlib import AbstractContextManager, nullcontext
from copy import deepcopy
from typing import Any, Literal, Protocol, TypeVar
from uuid import uuid4

import jsonpointer
from ag_ui.core import (
    ActivityDeltaEvent,
    ActivityMessage,
    ActivitySnapshotEvent,
    AssistantMessage,
    BaseEvent,
    Context,
    Interrupt,
    Message,
    MessagesSnapshotEvent,
    ReasoningEndEvent,
    ReasoningMessage,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    ResumeEntry,
    RunAgentInput,
    RunErrorEvent,
    RunFinishedCancelledOutcome,
    RunFinishedEvent,
    RunFinishedSuccessOutcome,
    RunStartedEvent,
    StateDeltaEvent,
    StateSnapshotEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    ToolCall,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
    ToolMessage,
    UserMessage,
)

from ag_ui_kit.client.agent import Agent, HttpAgent
from ag_ui_kit.client.errors import AgentError, ChatBusyError, StreamError
from ag_ui_kit.client.interrupts import (
    APPROVE,
    CANCEL,
    DENY,
    SUBMIT,
    approval_card,
    approval_controls,
    is_expired,
    resume_entry,
)
from ag_ui_kit.client.items import (
    ActivityItem,
    ApprovalItem,
    Interaction,
    Item,
    MessageItem,
    NoticeItem,
    ReasoningItem,
    StateItem,
    ToolGroup,
    ToolItem,
)
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.run_state import RunState
from ag_ui_kit.client.tools import FrontendTool, as_text, parse_arguments, parse_result
from ag_ui_kit.config import DEFAULT_TITLE, MAX_TOOL_ROUNDS, PROTOCOL_VERSION
from ag_ui_kit.models import Button, Card, Fields, Header

_log = logging.getLogger("ag_ui_kit.client")

Status = Literal["idle", "running", "waiting"]
"""`idle` takes a message, `running` has a run going, `waiting` has an open approval."""

Suggestions = Sequence[str] | Callable[["ChatSession"], Any]
"""Messages to offer, or a function of the session that returns them after each run."""

ActionHandler = Callable[[Interaction, "ChatSession"], Any]
"""Runs when the user clicks a button. It may be async."""

MessageHandler = Callable[[MessageItem, "ChatSession"], Any]
"""Takes an answer that the user rated or chose an action for. It may be async."""

ErrorHandler = Callable[[Exception], Any]
"""Takes an error of a run, a front-end tool or a card. It may be async."""

_ANSWERS: dict[str, Literal["approved", "denied", "answered", "cancelled"]] = {
    APPROVE: "approved",
    DENY: "denied",
    SUBMIT: "answered",
    CANCEL: "cancelled",
}
_MISSING = object()
_REASONING_EVENTS = (
    ReasoningStartEvent,
    ReasoningMessageStartEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningEndEvent,
)

ItemT = TypeVar("ItemT", bound=Item)


class SessionListener(Protocol):
    """Hears of every change of a session, one at a time and in order."""

    async def item_added(self, item: Item) -> None:
        """Take an item that was added at the end.

        Args:
            item: The new item.
        """

    async def item_changed(self, item: Item) -> None:
        """Take an item that changed in place.

        Args:
            item: The item as it is now.
        """

    async def text_added(self, item: MessageItem | ReasoningItem, delta: str) -> None:
        """Take a piece of text that was added to a message or to reasoning.

        Args:
            item: The message or the reasoning, with the new text.
            delta: The piece that was added.
        """

    async def item_removed(self, item: Item) -> None:
        """Take an item that the agent removed.

        Args:
            item: The item, as it was last.
        """

    async def status_changed(self, status: Status, suggestions: list[str]) -> None:
        """Take a new status, with the messages to offer when it is idle.

        Args:
            status: What the session does now.
            suggestions: The messages to offer.
        """


class ChatSession:
    """One conversation with an agent.

    It posts the runs, keeps the messages and the state, runs front-end tools and asks for
    approvals. `items` is what a channel shows.

    Example:
        ```python
        session = ChatSession("http://127.0.0.1:8000/")
        await session.send("Which orders are late?")
        for item in session.items:
            print(item)
        ```
    """

    def __init__(
        self,
        agent: str | Agent,
        *,
        title: str | None = None,
        cards: ComponentRegistry | None = None,
        components: ComponentRegistry | None = None,
        tools: Iterable[FrontendTool] = (),
        suggestions: Suggestions = (),
        context: Mapping[str, Any] | None = None,
        actions: Mapping[str, ActionHandler] | None = None,
        state: Any = None,
        headers: Mapping[str, str] | None = None,
        labels: Labels | None = None,
        message_actions: Mapping[str, MessageHandler] | None = None,
        on_rating: MessageHandler | None = None,
        on_error: ErrorHandler | None = None,
    ) -> None:
        """Prepare a conversation. Nothing is sent before the first message.

        Args:
            agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`.
            title: Title of the chat. Without it, the name the agent's capabilities give.
            cards: Functions that turn a result, a state or an activity into a card.
            components: Functions that draw with the toolkit of one channel instead.
            tools: Front-end tools the agent may call.
            suggestions: Messages to offer, or a function of the session that returns them
                after each run.
            context: What the agent should know, as a description and a value, or a function
                that returns the value at each run.
            actions: Functions of an interaction and the session, by the id of the button
                that starts them. A click without one sends the value or label of the button
                as the user's message.
            state: The shared state the conversation starts from.
            headers: Headers for every request to an address, such as an authorization.
            labels: The texts of the interface, for another language.
            message_actions: Functions of an answer and the session, by the label of the
                button that each answer shows for them.
            on_rating: Takes an answer that the user rated good or bad, with the session.
                Without it, no rating is asked for.
            on_error: Takes each error of a run, a front-end tool or a card, for example to
                report it.

        Raises:
            ValueError: `headers` is given with an agent that is not an address, or two tools
                have the same name.
        """
        if isinstance(agent, str):
            agent = HttpAgent(agent, headers=headers)
        elif headers:
            raise ValueError(
                "`headers` needs the agent as an address. Give them to the agent"
            )
        self.agent: Agent = agent
        self.title = title or DEFAULT_TITLE
        self._has_title = title is not None
        self.cards = cards or ComponentRegistry()
        self.components = components or ComponentRegistry()
        self._tools: dict[str, FrontendTool] = {}
        for tool in tools:
            if tool.name in self._tools:
                raise ValueError(f"two front-end tools are named {tool.name!r}")
            self._tools[tool.name] = tool
        self._suggest = suggestions
        self._context = dict(context or {})
        self._actions = dict(actions or {})
        self.labels = labels or Labels()
        """The texts of the interface."""
        self.message_actions = dict(message_actions or {})
        """The functions of the application for an answer, by label."""
        self.on_rating = on_rating
        """Takes a rated answer. None hides the rating."""
        self._on_error = on_error
        # A copy, because an application gives the same value to the chat of each user
        self._run_state = RunState(state=deepcopy(state))

        self.thread_id = str(uuid4())
        """The AG-UI thread, one for each session."""
        self.items: list[Item] = []
        """What the chat shows, from top to bottom."""
        self.status: Status = "idle"
        self.suggestions: list[str] = []
        """The messages to offer now, empty while a run goes."""
        self._listeners: list[SessionListener] = []
        self._task: asyncio.Task[None] | None = None
        self._inside: Callable[[], AbstractContextManager[Any]] = nullcontext
        """What the functions of the application run in. A page sets it, so that a front-end
        tool or `on_error` can use its toolkit."""
        self._started = False
        self._starting = asyncio.Lock()
        # Grows with each status, so that late suggestions find out that they are late
        self._status_count = 0
        # What each open or answered question came from, with the values of its form
        self._interrupts: dict[str, Interrupt] = {}
        self._calls: dict[str, tuple[ToolCall, ApprovalItem]] = {}
        self._answers: dict[str, ResumeEntry] = {}
        # The answers that no run took yet
        self._unsent: list[ResumeEntry] = []
        # The answers that the last run took, which a retry of it sends again
        self._resume: list[ResumeEntry] = []
        self._sent = 0
        # The reasoning that each span and message belongs to, and when it started
        self._thoughts: dict[str, ReasoningItem] = {}
        # Calls that only ask about another call, which the chat does not show
        self._hidden_calls: set[str] = set()
        self._thought_since: dict[str, float] = {}
        self._open_spans: set[str] = set()

    @property
    def state(self) -> Any:
        """The shared state as the last event left it."""
        return self._run_state.state

    @property
    def messages(self) -> list[Message]:
        """The messages of the conversation, as AG-UI holds them."""
        return self._run_state.messages

    def add_listener(self, listener: SessionListener) -> None:
        """Tell a listener about every change from now on.

        Args:
            listener: The listener. Its methods are awaited one after the other.
        """
        self._listeners.append(listener)

    def remove_listener(self, listener: SessionListener) -> None:
        """Stop telling a listener.

        Args:
            listener: The listener. One that was never added is ignored.
        """
        if listener in self._listeners:
            self._listeners.remove(listener)

    async def start(self) -> None:
        """Ask the agent for its capabilities and work out the first suggestions.

        `send` does this when it was not done before.
        """
        async with self._starting:
            if self._started:
                return
            await self._show_state()
            await self._take_capabilities()
        if self.status == "idle":
            await self._set_status("idle")

    async def _take_capabilities(self) -> None:
        """Ask the agent what it is called and what it supports, once."""
        self._started = True
        try:
            capabilities = await self.agent.get_capabilities()
        except asyncio.CancelledError:
            self._started = False
            raise
        if capabilities is not None:
            identity = capabilities.identity
            if not self._has_title and identity and identity.name:
                self.title = identity.name
            tools = capabilities.tools
            if self._tools and tools and tools.client_provided is False:
                _log.warning(
                    "the agent takes no front-end tools, so %s are not sent",
                    ", ".join(self._tools),
                )
                self._tools = {}

    async def send(self, text: str) -> None:
        """Send a message of the user and follow the run until it ends or asks something.

        Args:
            text: The message. An empty one is not sent.

        Raises:
            ChatBusyError: A run is going or an approval is open.
        """
        if not text.strip():
            return
        self._check_idle()
        await self._work(self._say(text))

    def can_act_on(self, item: Item) -> bool:
        """Tell whether an item is an answer that the user can copy, rate or ask for again.

        Args:
            item: An item of the chat.

        Returns:
            True for a complete answer while no run goes on.
        """
        return (
            isinstance(item, MessageItem)
            and item.role == "assistant"
            and item.done
            and self.status == "idle"
        )

    def tool_groups(self) -> list[ToolGroup]:
        """List the tool calls that a channel shows as one line.

        A group is two or more calls in a row. A call with a card or a component of the
        application, and one that waits for the user or was denied, stands on its own.

        Returns:
            The groups, from top to bottom.
        """
        groups: list[list[ToolItem]] = [[]]
        for item in self.items:
            if (
                isinstance(item, ToolItem)
                and item.status not in ("waiting", "denied")
                and self.cards.find("tool", item.name) is None
                and self.components.find("tool", item.name) is None
            ):
                groups[-1].append(item)
            else:
                groups.append([])
        return [ToolGroup(items=group) for group in groups if len(group) > 1]

    async def regenerate(self, message_id: str | None = None) -> None:
        """Ask for an answer again. The old one and all that followed it are taken away.

        The shared state stays as it is, and what a tool did is not undone.

        Args:
            message_id: The answer. Without it, the last one.

        Raises:
            ChatBusyError: A run is going or an approval is open.
            ValueError: No message of the user stands before the answer.
        """
        self._check_idle()
        end = len(self.messages)
        if message_id is not None:
            end = self._place_of(message_id)
        asked = [m for m in self.messages[:end] if isinstance(m, UserMessage)]
        if not asked:
            raise ValueError("there is no message of the user to answer again")
        await self._work(self._answer_again(asked[-1].id))

    async def retry(self) -> None:
        """Start the run again that ended with an error.

        What the run did before the error stays, so a tool that has its result is not called
        a second time.

        Raises:
            ChatBusyError: A run is going or an approval is open.
            ValueError: The last run did not end with an error.
        """
        self._check_idle()
        broken = [i for i in self.items if isinstance(i, NoticeItem) and i.retry]
        if not broken:
            raise ValueError("the last run did not end with an error")
        await self._work(self._try_again(broken))

    async def rate(self, message_id: str, rating: Literal["up", "down"] | None) -> None:
        """Keep what the user thinks of an answer, and tell the application.

        Args:
            message_id: The answer.
            rating: `up` for a good one, `down` for a bad one, None to take it back.

        Raises:
            ValueError: No answer has this id.
        """
        item = self._answer_of(message_id)
        item.rating = rating
        await self._change(item)
        if self.on_rating is not None:
            await _call(self.on_rating, item, self)

    async def run_message_action(self, label: str, message_id: str) -> None:
        """Run a function of the application for an answer.

        Args:
            label: The label of the button, as in `message_actions`.
            message_id: The answer.

        Raises:
            ValueError: No answer has this id, or no action has this label.
        """
        action = self.message_actions.get(label)
        if action is None:
            raise ValueError(f"no action for an answer has the label {label!r}")
        await _call(action, self._answer_of(message_id), self)

    async def stop(self) -> None:
        """Stop the run that is going, or cancel the approvals that are open.

        AG-UI wants an answer to every interrupt, so cancelled approvals go to the agent,
        which may then say something about them.
        """
        if self._task is not None and not self._task.done():
            self._task.cancel()
            await asyncio.wait({self._task})
        elif self.status == "waiting":
            for item in self._open_approvals():
                await self._answer(item, "cancelled", {})
            await self._continue()

    async def interact(self, interaction: Interaction) -> None:
        """Take what the user did with a widget.

        Args:
            interaction: The item, the widget and the values of its card.

        Raises:
            ChatBusyError: A run is going, or an approval is open and this is not its answer.
        """
        item = next((i for i in self.items if i.id == interaction.item_id), None)
        answer = _ANSWERS.get(interaction.widget_id)
        if isinstance(item, ApprovalItem) and answer is not None:
            # A second click on a button that a slow channel still shows
            if item.status == "open" and self.status == "waiting":
                await self._answer(item, answer, interaction.values)
                if not self._open_approvals():
                    await self._continue()
            return
        self._check_idle()
        handler = self._actions.get(interaction.widget_id)
        if handler is not None:
            await _call(handler, interaction, self)
            return
        text = interaction.value
        if text is None:
            text = _label_of(item, interaction.widget_id)
        if text is not None:
            await self.send(as_text(text))

    async def set_state(self, state: Any) -> None:
        """Replace the shared state, which the agent receives with the next run.

        Args:
            state: The new state, any JSON value.
        """
        self._run_state.state = state
        await self._show_state()

    async def close(self) -> None:
        """Stop the run that is going, without telling the agent or the listeners."""
        self._listeners.clear()
        if self._task is not None and not self._task.done():
            self._task.cancel()
            await asyncio.wait({self._task})

    # Runs

    def _check_idle(self) -> None:
        """Raise an error when the session cannot take a message."""
        if self.status == "running":
            raise ChatBusyError(self.labels.busy_running)
        if self.status == "waiting":
            raise ChatBusyError(self.labels.busy_waiting)

    async def _work(self, steps: Coroutine[Any, Any, None]) -> None:
        """Take the steps in a task of their own, which `stop` can cancel."""

        async def inside() -> None:
            with self._inside():
                await steps

        self.status = "running"
        self._task = task = asyncio.create_task(inside())
        try:
            await asyncio.wait({task})
        except asyncio.CancelledError:
            # The application gave up waiting, for example after a time limit of its own
            task.cancel()
            await asyncio.wait({task})
            await self._end_work(task)
            raise
        await self._end_work(task)

    async def _end_work(self, task: asyncio.Task[None]) -> None:
        """Close what the steps left open, and take the next message or an answer."""
        try:
            if task.cancelled():
                await self._cancel_questions()
                await self._end_open_items()
                await self._notify("info", self.labels.stopped)
            elif error := task.exception():
                try:
                    await self._end_open_items()
                except Exception:  # noqa: BLE001
                    # The channel that cannot draw an item fails here again
                    _log.exception("the items of a broken run could not be closed")
                raise error
        except Exception:
            await self._set_status("idle")
            raise
        await self._set_status("waiting" if self._open_approvals() else "idle")

    async def _say(self, text: str) -> None:
        """Add a message of the user, and let the agent answer it."""
        await self._show_state()
        message = UserMessage(id=str(uuid4()), content=text)
        self.messages.append(message)
        await self._add(MessageItem(id=message.id, role="user", text=text))
        await self._set_status("running")
        await self.start()
        await self._end_retries()
        await self._close_calls("The user went on before this call had a result.")
        await self._follow()

    async def _answer_again(self, message_id: str) -> None:
        """Take away what followed a message of the user, and let the agent answer it."""
        await self._set_status("running")
        await self._cut_after(message_id)
        await self._follow()

    async def _try_again(self, broken: list[NoticeItem]) -> None:
        """Go on from where the last run broke."""
        await self._set_status("running")
        for notice in broken:
            await self._remove(notice)
        # A model takes an answer at the end for its own, and would not answer again
        while self.messages and _is_answer(self.messages[-1]):
            message_id = self.messages.pop().id
            shown: Item | None = self._thoughts.pop(message_id, None)
            shown = shown or self._find(MessageItem, message_id)
            if shown is not None and shown in self.items:
                await self._remove(shown)
        # The agent took the answers when it went on, and must not get them twice
        if len(self.messages) <= self._sent:
            self._unsent = self._resume
        if not self._unsent:
            await self._close_calls(self.labels.run_ended)
        await self._follow()

    async def _follow(self) -> None:
        """Start runs until the agent neither calls a front-end tool nor asks something."""
        for _ in range(MAX_TOOL_ROUNDS):
            try:
                pending = await self._run()
            except (AgentError, StreamError) as error:
                await self._end_open_items()
                await self._fail(error)
                return
            if pending is None:
                return
            answered = await self._take_calls(pending)
            if self._open_approvals() or not answered:
                return
        await self._notify(
            "error",
            f"stopped after {MAX_TOOL_ROUNDS} runs in a row, because the agent keeps "
            "calling front-end tools",
        )

    async def _run(self) -> list[str] | None:
        """Post one run and take its events.

        Returns:
            The calls the agent left to the interface, or None when the run did not succeed.
        """
        context = [
            Context(
                description=description,
                value=as_text(await _call(value) if callable(value) else value),
            )
            for description, value in self._context.items()
        ]
        run_input = RunAgentInput(
            thread_id=self.thread_id,
            run_id=str(uuid4()),
            protocol_version=PROTOCOL_VERSION,
            state=self.state,
            # The agent made the activities, and models have no message for them
            messages=[m for m in self.messages if not isinstance(m, ActivityMessage)],
            tools=[tool.definition() for tool in self._tools.values()],
            context=context,
            forwarded_props={},
            resume=self._unsent or None,
        ).model_copy(deep=True)
        self._sent = len(self.messages)
        self._resume, self._unsent = self._unsent, []
        self._run_state.interrupts = []
        pending: list[str] | None = []
        async for event in self.agent.run(run_input):
            self._run_state.apply(event, _log.warning)
            await self._show(event)
            if isinstance(event, RunStartedEvent):
                pending = []
            elif isinstance(event, RunErrorEvent):
                pending = None
            elif isinstance(event, RunFinishedEvent):
                if isinstance(event.outcome, RunFinishedCancelledOutcome):
                    pending = None
                elif isinstance(event.outcome, RunFinishedSuccessOutcome):
                    pending = list(event.outcome.pending_tool_call_ids or [])
        return pending

    # Front-end tools and approvals

    async def _take_calls(self, pending: list[str]) -> bool:
        """Answer the calls of front-end tools, then ask the user what is left to ask.

        A question comes last, because the user can answer it only once nothing runs.

        Returns:
            Whether the agent needs another run to read the answers.
        """
        interrupts = self._run_state.interrupts
        # A call that the user is asked about must not run before the answer
        asked = {interrupt.tool_call_id for interrupt in interrupts}
        asked |= {_call_asked_about(interrupt) for interrupt in interrupts}
        questions: list[tuple[FrontendTool, ToolCall]] = []
        answered = False
        for call in self._run_state.unanswered_calls():
            if call.id in asked:
                continue
            tool = self._tools.get(call.function.name)
            if tool is None:
                if call.id in pending:
                    await self._refuse(
                        call, f"no front-end tool is named {call.function.name}"
                    )
                    answered = True
            elif tool.approval:
                questions.append((tool, call))
            else:
                await self._execute(tool, call)
                answered = True
        for interrupt in interrupts:
            await self._ask(interrupt)
        for tool, call in questions:
            item = ApprovalItem(
                id=self._free_id(f"approval-{call.id}"),
                name=tool.name,
                message=tool.description,
                arguments=_arguments_or_empty(call),
            )
            self._calls[call.id] = (call, item)
            await self._add_approval(item, call.id)
        return answered

    async def _execute(self, tool: FrontendTool, call: ToolCall) -> None:
        """Run a front-end tool and keep its result for the agent."""
        try:
            result = await tool.run(parse_arguments(call.function.arguments))
            text = as_text(result)
        except Exception as error:  # noqa: BLE001
            # The agent can correct its arguments when it learns what was wrong
            _log.warning("the front-end tool %s failed", tool.name, exc_info=True)
            await self._refuse(call, f"{type(error).__name__}: {error}")
            await self._report(error)
            return
        answer = ToolMessage(id=str(uuid4()), tool_call_id=call.id, content=text)
        self._run_state.add_tool_message(answer)
        await self._show_result(call.id, text)

    async def _refuse(
        self,
        call: ToolCall,
        reason: str,
        status: Literal["denied", "failed"] = "failed",
    ) -> None:
        """Answer a call without a result, because a model needs an answer to each call."""
        self._run_state.add_tool_message(
            ToolMessage(
                id=str(uuid4()), tool_call_id=call.id, content=reason, error=reason
            )
        )
        item = self._find(ToolItem, call.id)
        if item is not None:
            item.status, item.text = status, reason
            await self._change(item)

    async def _ask(self, interrupt: Interrupt) -> None:
        """Show an interrupt of the agent as a question."""
        call_id = _call_asked_about(interrupt)
        call = self._run_state.find_call(call_id) if call_id else None
        if call_id != interrupt.tool_call_id:
            await self._hide_question_call(interrupt.tool_call_id, call_id)
        item = ApprovalItem(
            id=self._free_id(interrupt.id),
            name=call.function.name if call else "",
            message=interrupt.message or interrupt.reason,
            arguments=_arguments_or_empty(call) if call else {},
        )
        self._interrupts[item.id] = interrupt
        await self._add_approval(item, call_id)

    async def _hide_question_call(self, asking: str | None, asked: str | None) -> None:
        """Take away the call that only asks, and what the call it is about has answered."""
        if asking:
            self._hidden_calls.add(asking)
        question = self._find(ToolItem, asking) if asking else None
        if question is not None:
            await self._remove(question)
        item = self._find(ToolItem, asked) if asked else None
        if item is not None:
            item.data, item.text, item.card = None, "", None

    async def _add_approval(self, item: ApprovalItem, call_id: str | None) -> None:
        """Add a question, and mark the call it is about as waiting."""
        await self._set_call_status(call_id, "waiting")
        await self._build_approval(item)
        await self._add(item)

    async def _build_approval(self, item: ApprovalItem) -> None:
        """Build the card of a question from its status."""
        item.controls = approval_controls(
            item, self._interrupts.get(item.id), self.labels
        )
        try:
            item.card = approval_card(item, self._draw(item), self.labels)
        except Exception as error:  # noqa: BLE001
            await self._card_failed(item, error)
            item.card = approval_card(item, None, self.labels)

    async def _answer(
        self,
        item: ApprovalItem,
        status: Literal["approved", "denied", "answered", "cancelled"],
        values: dict[str, Any],
    ) -> None:
        """Take the user's answer to one question."""
        interrupt = self._interrupts.get(item.id)
        item.status = "expired" if is_expired(interrupt) else status
        if interrupt is not None:
            try:
                self._answers[item.id] = resume_entry(
                    item, interrupt, values, self.labels
                )
            except ValueError as error:
                item.status = "open"
                await self._notify("error", str(error))
                return
            going_on = item.status in ("approved", "answered")
            await self._set_call_status(
                _call_asked_about(interrupt), "running" if going_on else "denied"
            )
        await self._build_approval(item)
        await self._change(item)

    async def _continue(self) -> None:
        """Send the answers once every question has one."""
        # Two answers at the same time both find that no question is open
        if self.status != "waiting":
            return
        calls, self._unsent = list(self._calls.values()), list(self._answers.values())
        self._forget_questions()
        await self._work(self._go_on(calls))

    async def _go_on(self, calls: list[tuple[ToolCall, ApprovalItem]]) -> None:
        """Run the front-end tools that the user approved, and tell the agent."""
        await self._set_status("running")
        for call, item in calls:
            if item.status == "approved":
                await self._set_call_status(call.id, "running")
                await self._execute(self._tools[call.function.name], call)
            else:
                await self._refuse(call, "The user denied this call.", "denied")
        await self._follow()

    def _forget_questions(self) -> None:
        """Forget what the questions came from, once each has its answer."""
        self._calls.clear()
        self._answers.clear()
        self._interrupts.clear()

    async def _cancel_questions(self) -> None:
        """Cancel what the agent asked in a run that was stopped.

        AG-UI wants an answer to every interrupt, so the next run carries them.
        """
        self._unsent = [
            ResumeEntry(interrupt_id=interrupt.id, status="cancelled")
            for interrupt in self._run_state.interrupts
        ]
        self._forget_questions()
        for item in self._open_approvals():
            item.status = "cancelled"
            await self._build_approval(item)
            await self._change(item)

    def _open_approvals(self) -> list[ApprovalItem]:
        """List the questions without an answer."""
        return [
            i for i in self.items if isinstance(i, ApprovalItem) and i.status == "open"
        ]

    async def _close_calls(self, reason: str) -> None:
        """Answer the calls that a stopped run left open."""
        for call in self._run_state.unanswered_calls():
            item = self._find(ToolItem, call.id)
            if item is not None and item.status == "denied":
                # Its agent said nothing about the call, and it still did not fail
                await self._refuse(call, "The user denied this call.", "denied")
            else:
                await self._refuse(call, reason)

    # What the chat shows

    async def _show(self, event: BaseEvent) -> None:
        """Show what one event changed."""
        if isinstance(event, _REASONING_EVENTS):
            await self._show_reasoning(event)
        elif isinstance(event, TextMessageContentEvent):
            await self._add_text(event.message_id, event.delta)
        elif isinstance(event, TextMessageEndEvent):
            message = self._find(MessageItem, event.message_id)
            if message is not None and not message.done:
                message.done = True
                await self._change(message)
        elif (
            isinstance(
                event, ToolCallStartEvent | ToolCallEndEvent | ToolCallResultEvent
            )
            and event.tool_call_id in self._run_state.repeated_calls
        ):
            if isinstance(event, ToolCallStartEvent):
                await self._notify(
                    "error",
                    f"the call of {event.tool_call_name} is not shown or run, because "
                    "the agent gave it the id of an earlier call",
                )
        elif isinstance(event, ToolCallStartEvent):
            if self._find(ToolItem, event.tool_call_id) is None:
                await self._add(
                    ToolItem(id=event.tool_call_id, name=event.tool_call_name)
                )
        elif isinstance(event, ToolCallEndEvent):
            call = self._run_state.find_call(event.tool_call_id)
            tool = self._find(ToolItem, event.tool_call_id)
            if call is not None and tool is not None:
                tool.arguments = _arguments_or_empty(call)
                await self._change(tool)
        elif isinstance(event, ToolCallResultEvent):
            await self._show_result(event.tool_call_id, event.content)
        elif isinstance(event, StateSnapshotEvent | StateDeltaEvent):
            await self._show_state()
        elif isinstance(event, ActivitySnapshotEvent | ActivityDeltaEvent):
            await self._show_activity(event.message_id)
        elif (
            isinstance(event, MessagesSnapshotEvent)
            or isinstance(event, RunStartedEvent)
            and event.input is not None
        ):
            await self._show_messages()
        elif isinstance(event, RunErrorEvent):
            await self._end_open_items()
            await self._fail(AgentError(event.message))
        elif isinstance(event, RunFinishedEvent) and isinstance(
            event.outcome, RunFinishedCancelledOutcome
        ):
            await self._end_open_items()
            await self._notify("info", self.labels.agent_stopped)

    async def _add_text(self, message_id: str, delta: str) -> None:
        """Add a piece of text to a message, which appears with its first text."""
        if not delta:
            return
        item = self._find(MessageItem, message_id)
        if item is None:
            message = self._run_state.find(message_id)
            if not isinstance(message, UserMessage | AssistantMessage):
                return
            role = "user" if isinstance(message, UserMessage) else "assistant"
            await self._add(
                MessageItem(id=message_id, role=role, text=delta, done=False)
            )
            return
        item.text += delta
        item.done = False
        for listener in self._listeners:
            await listener.text_added(item, delta)

    async def _show_reasoning(self, event: BaseEvent) -> None:
        """Show that the agent thinks, what it thinks, and how long it did."""
        if isinstance(event, ReasoningStartEvent):
            item = await self._think(event.message_id)
            self._open_spans.add(item.id)
        elif isinstance(event, ReasoningMessageStartEvent):
            # One span can hold several messages, and a message can come without a span
            span = next((i for i in self._thoughts.values() if not i.done), None)
            if span is None:
                await self._think(event.message_id)
                return
            self._thoughts[event.message_id] = span
            if span.text:
                await self._add_thought(span, "\n\n")
        elif isinstance(event, ReasoningMessageContentEvent):
            await self._add_thought(self._thoughts[event.message_id], event.delta)
        elif isinstance(event, ReasoningMessageEndEvent | ReasoningEndEvent):
            item = self._thoughts[event.message_id]
            # The end of a message inside a span leaves the span open
            if isinstance(event, ReasoningEndEvent) or item.id not in self._open_spans:
                await self._end_thought(item)

    async def _think(self, message_id: str) -> ReasoningItem:
        """Add reasoning that starts now."""
        item = ReasoningItem(id=self._free_id(f"reasoning-{message_id}"))
        self._thoughts[message_id] = item
        self._thought_since[item.id] = time.monotonic()
        await self._add(item)
        return item

    async def _add_thought(self, item: ReasoningItem, delta: str) -> None:
        """Add a piece of text to reasoning."""
        item.text += delta
        for listener in self._listeners:
            await listener.text_added(item, delta)

    async def _end_thought(self, item: ReasoningItem) -> None:
        """Note how long the agent thought."""
        if not item.done:
            self._open_spans.discard(item.id)
            item.done = True
            item.seconds = time.monotonic() - self._thought_since.pop(item.id)
            await self._change(item)

    async def _show_result(self, call_id: str, content: Any) -> None:
        """Show the result of a call on its item."""
        item = self._find(ToolItem, call_id)
        if item is None:
            return
        item.data, item.text = parse_result(content)
        # The result of a denied call says only that it was denied
        if item.status != "denied":
            item.status = "done"
            await self._set_card(item)
        await self._change(item)

    async def _show_state(self) -> None:
        """Show each registered part of the state whose value changed.

        The card of a part that the state no longer has goes away.
        """
        paths = [*self.cards.names("state"), *self.components.names("state")]
        for path in dict.fromkeys(paths):
            value = jsonpointer.resolve_pointer(self.state, path, _MISSING)
            item = self._find(StateItem, f"state-{path}")
            if value is _MISSING:
                if item is not None:
                    await self._remove(item)
                continue
            if item is not None and item.data == value:
                continue
            # A copy, so that a change made in place is still seen as a change
            value = deepcopy(value)
            if item is not None:
                item.data = value
                await self._set_card(item)
                await self._change(item)
                continue
            item = StateItem(id=f"state-{path}", name=path, data=value)
            await self._set_card(item)
            if item.card is not None or self.components.find("state", path):
                await self._add(item)

    async def _show_activity(self, message_id: str) -> None:
        """Show an activity after a snapshot or a patch."""
        message = self._run_state.find(message_id)
        if not isinstance(message, ActivityMessage):
            return
        item = self._find(ActivityItem, message_id)
        new = item is None
        if item is None:
            item = ActivityItem(id=message_id)
        item.name, item.data = message.activity_type, message.content
        await self._set_card(item)
        if item.card is None:
            item.card = _activity_card(item)
        await (self._add(item) if new else self._change(item))

    async def _show_messages(self) -> None:
        """Bring the items in line with messages the agent restated as a whole."""
        texts = {
            m.id: ("user" if isinstance(m, UserMessage) else "assistant", _text_of(m))
            for m in self.messages
            if isinstance(m, UserMessage | AssistantMessage) and _text_of(m)
        }
        shown = [i for i in self.items if isinstance(i, MessageItem)]
        gone = [i for i in shown if i.id not in texts]
        ids = {i.id for i in shown}
        for message in list(self.messages):
            if isinstance(message, AssistantMessage):
                for call in message.tool_calls or []:
                    await self._show_call(call)
            elif isinstance(message, ToolMessage):
                await self._complete_call(message)
            if message.id not in texts:
                continue
            role, text = texts[message.id]
            if message.id in ids:
                item = self._find(MessageItem, message.id)
                if item is not None and item.text != text:
                    item.text = text
                    await self._change(item)
                continue
            # Some agents give a message another id once they have stored it
            same = next((i for i in gone if i.role == role and i.text == text), None)
            if same is not None:
                gone.remove(same)
                same.id = message.id
            else:
                await self._add(MessageItem(id=message.id, role=role, text=text))
        for item in gone:
            await self._remove(item)

    async def _show_call(self, call: ToolCall) -> None:
        """Show a call that the agent only restated and never streamed."""
        if call.id not in self._hidden_calls and self._find(ToolItem, call.id) is None:
            arguments = _arguments_or_empty(call)
            await self._add(
                ToolItem(id=call.id, name=call.function.name, arguments=arguments)
            )

    async def _complete_call(self, answer: ToolMessage) -> None:
        """Show a result that the agent only restated and never streamed."""
        item = self._find(ToolItem, answer.tool_call_id)
        if item is not None and item.status == "running":
            await self._show_result(item.id, answer.content)

    async def _end_open_items(self) -> None:
        """Mark texts and calls that a broken run left open, so nothing seems to go on."""
        for item in self.items:
            if isinstance(item, MessageItem) and not item.done:
                item.done = True
                await self._change(item)
            elif isinstance(item, ReasoningItem):
                await self._end_thought(item)
            elif isinstance(item, ToolItem) and item.status == "running":
                item.status, item.text = "failed", self.labels.run_ended
                await self._change(item)

    async def _set_card(self, item: Item) -> None:
        """Draw the card of an item, or leave it without one when its function fails."""
        try:
            item.card = self._draw(item)
        except Exception as error:  # noqa: BLE001
            item.card = None
            await self._card_failed(item, error)

    def _draw(self, item: Item) -> Card | None:
        """Call the function that is registered for an item."""
        card = self.cards.draw(item)
        if card is not None and not isinstance(card, Card):
            raise TypeError(f"it returned {type(card).__name__} and not a Card")
        return card

    async def _card_failed(self, item: Item, error: Exception) -> None:
        """Say that a function of the application failed, and log where."""
        _log.error("the card for %s %r failed", item.kind, item.name, exc_info=error)
        reason = str(error).splitlines()[0] if str(error) else type(error).__name__
        await self._notify(
            "error", f"no card for the {item.kind} {item.name}: {reason}"
        )
        await self._report(error)

    async def _set_call_status(
        self, call_id: str | None, status: Literal["running", "waiting", "denied"]
    ) -> None:
        """Change the status of a tool call that is shown."""
        item = self._find(ToolItem, call_id) if call_id else None
        if item is not None:
            item.status = status
            await self._change(item)

    def _find(self, kind: type[ItemT], item_id: str) -> ItemT | None:
        """Return the item of a kind with an id."""
        for item in reversed(self.items):
            if item.id == item_id and isinstance(item, kind):
                return item
        return None

    def _free_id(self, wanted: str) -> str:
        """Return an id that no item has. An agent may use the id of a question again."""
        taken = {item.id for item in self.items}
        free, number = wanted, 2
        while free in taken:
            free, number = f"{wanted}-{number}", number + 1
        return free

    async def _add(self, item: Item) -> None:
        """Add an item at the end and tell the listeners."""
        self.items.append(item)
        for listener in self._listeners:
            await listener.item_added(item)

    async def _remove(self, item: Item) -> None:
        """Take an item away and tell the listeners."""
        self.items.remove(item)
        for listener in self._listeners:
            await listener.item_removed(item)

    def _place_of(self, message_id: str) -> int:
        """Return the place of a message, or raise an error when there is none."""
        for place, message in enumerate(self.messages):
            if message.id == message_id:
                return place
        raise ValueError(f"no message has the id {message_id!r}")

    def _answer_of(self, message_id: str) -> MessageItem:
        """Return the item of an answer, or raise an error when there is none."""
        item = self._find(MessageItem, message_id)
        if item is None or item.role != "assistant":
            raise ValueError(f"no answer has the id {message_id!r}")
        return item

    async def _cut_after(self, message_id: str) -> None:
        """Take away all that follows a message of the user, but not the shared state."""
        place = self._place_of(message_id) + 1
        gone = {message.id for message in self.messages[place:]}
        del self.messages[place:]
        first = self._find(MessageItem, message_id)
        if first is not None:
            start = self.items.index(first) + 1
        else:
            # The agent may have restated a message that the chat never showed
            start = next(
                (n for n, item in enumerate(self.items) if item.id in gone),
                len(self.items),
            )
        for item in self.items[start:]:
            if not isinstance(item, StateItem):
                await self._remove(item)

    async def _change(self, item: Item) -> None:
        """Tell the listeners that an item changed."""
        for listener in self._listeners:
            await listener.item_changed(item)

    async def _notify(
        self, level: Literal["info", "error"], text: str, *, retry: bool = False
    ) -> None:
        """Add a line about the chat itself."""
        notice = NoticeItem(id=str(uuid4()), level=level, text=text, retry=retry)
        await self._add(notice)

    async def _fail(self, error: AgentError | StreamError) -> None:
        """Say that a run broke, offer to start it again, and tell the application."""
        await self._notify("error", str(error), retry=True)
        await self._report(error)

    async def _report(self, error: Exception) -> None:
        """Give an error to the application, whose own error must not end the run."""
        if self._on_error is None:
            return
        try:
            await _call(self._on_error, error)
        except Exception:  # noqa: BLE001
            _log.exception("the function for errors failed")

    async def _end_retries(self) -> None:
        """Offer no second try for an old run once the conversation went on."""
        for item in self.items:
            if isinstance(item, NoticeItem) and item.retry:
                item.retry = False
                await self._change(item)

    async def _set_status(self, status: Status) -> None:
        """Change the status and work out the suggestions that go with it."""
        self.status = status
        self.suggestions = []
        self._status_count += 1
        count, offered = self._status_count, []
        try:
            if status == "idle":
                suggest = self._suggest
                found = await _call(suggest, self) if callable(suggest) else suggest
                offered = list(found or [])
        finally:
            # A failing function of the application must not leave the page locked. While it
            # worked, the user may have sent the next message
            if (self.status, self._status_count) == (status, count):
                self.suggestions = offered
                for listener in self._listeners:
                    await listener.status_changed(status, offered)


async def _call(function: Callable[..., Any | Awaitable[Any]], *arguments: Any) -> Any:
    """Call a function of the application, which may be async."""
    result = function(*arguments)
    return await result if inspect.isawaitable(result) else result


def _is_answer(message: Message) -> bool:
    """Tell whether a message is text or reasoning of the agent, without a tool call."""
    if isinstance(message, AssistantMessage):
        return not message.tool_calls
    return isinstance(message, ReasoningMessage)


def _call_asked_about(interrupt: Interrupt) -> str | None:
    """Return the id of the call an interrupt is about.

    Google ADK asks with a call of its own, `adk_request_confirmation`, and its
    integration names the call that waits only in the metadata.
    """
    match interrupt.metadata:
        case {"adk": {"originalFunctionCall": {"id": str(call_id)}}}:
            return call_id
    return interrupt.tool_call_id


def _arguments_or_empty(call: ToolCall) -> dict[str, Any]:
    """Return the arguments of a call to show, empty when the agent sent no valid JSON."""
    try:
        return parse_arguments(call.function.arguments)
    except ValueError:
        return {}


def _text_of(message: UserMessage | AssistantMessage) -> str:
    """Return the text of a message."""
    if isinstance(message.content, str):
        return message.content
    parts = message.content or []
    return "\n".join(part.text for part in parts if part.type == "text")


def _label_of(item: Item | None, widget_id: str) -> str | None:
    """Return the label of a button, which a click without a value sends."""
    for widget in item.card.actions() if item and item.card else []:
        if widget.id == widget_id and isinstance(widget, Button):
            return widget.label
    return None


def _activity_card(item: ActivityItem) -> Card:
    """Build the card of an activity without a function of its own."""
    title = item.name.replace("_", " ").replace("-", " ").capitalize() or "Activity"
    simple = {
        key: value
        for key, value in item.data.items()
        if isinstance(value, str | int | float) or value is None
    }
    header = Header(text=title)
    return Card(widgets=[header, Fields.from_mapping(simple)] if simple else [header])
