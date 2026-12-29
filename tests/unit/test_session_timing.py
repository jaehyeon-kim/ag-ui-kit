"""Tests of a session where the user and the agent act at the same time."""

import asyncio
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from ag_ui.core import (
    AssistantMessage,
    FunctionCall,
    Interrupt,
    Message,
    MessagesSnapshotEvent,
    ReasoningEncryptedValueEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCall,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
    ToolMessage,
    UserMessage,
)

from ag_ui_kit import (
    Card,
    ChatSession,
    ComponentRegistry,
    HttpAgent,
    Interaction,
    ScriptedAgent,
    Text,
    frontend_tool,
)
from ag_ui_kit.client.items import ApprovalItem, Item, MessageItem, ToolItem
from ag_ui_kit.client.scripted import (
    Step,
    ask_approval,
    call_frontend_tool,
    call_tool,
    say,
)


class _Listener:
    """Notes each status, and can wait at one, as a slow channel does."""

    def __init__(self) -> None:
        self.heard: list[str] = []
        self.offered: list[list[str]] = []
        self.pause: Callable[[], Any] | None = None

    async def item_added(self, item: Item) -> None: ...
    async def text_added(self, item: Item, delta: str) -> None: ...
    async def item_removed(self, item: Item) -> None: ...

    async def item_changed(self, item: Item) -> None:
        if self.pause is not None:
            await self.pause()

    async def status_changed(self, status: str, suggestions: list[str]) -> None:
        self.heard.append(status)
        self.offered.append(suggestions)


class _Gate:
    """A function that waits until it is let go."""

    def __init__(self) -> None:
        self.reached = asyncio.Event()
        self.go = asyncio.Event()

    async def __call__(self) -> str:
        self.reached.set()
        await self.go.wait()
        return "done"


def _open(session: ChatSession) -> list[ApprovalItem]:
    """List the open questions."""
    return [
        i for i in session.items if isinstance(i, ApprovalItem) and i.status == "open"
    ]


def _press(item: Item, button: str = "approve") -> Interaction:
    """Return a click on a button of a question."""
    return Interaction(item_id=item.id, widget_id=button)


async def _within(work: Any) -> Any:
    """Fail a test that would wait for ever."""
    return await asyncio.wait_for(work, 5)


@pytest.mark.parametrize("end", ["stop", "close"])
async def test_an_approved_tool_that_works_can_be_ended(end: str) -> None:
    """The tool is cancelled, and the agent gets no run for a page that is gone."""
    gate = _Gate()
    tool = frontend_tool(gate.__call__, name="print", approval=True)
    agent = ScriptedAgent([call_frontend_tool("print"), say("Printed.")])
    session = ChatSession(agent, tools=[tool])
    await session.send("Print")
    listener = _Listener()
    session.add_listener(listener)
    click = asyncio.create_task(session.interact(_press(_open(session)[0])))
    await _within(gate.reached.wait())
    assert listener.heard == ["running"]
    await _within(getattr(session, end)())
    await _within(click)
    assert (session.status, len(agent.inputs)) == ("idle", 1)
    tools = [i.status for i in session.items if isinstance(i, ToolItem)]
    assert tools == ["failed"]


@pytest.mark.parametrize("end", ["stop", "close"])
async def test_a_message_can_be_ended_before_its_run(end: str) -> None:
    """An agent that is slow to name its capabilities does not hold the user."""
    gate = _Gate()

    class Slow(ScriptedAgent):
        async def get_capabilities(self) -> None:  # type: ignore[override]
            await gate()

    agent = Slow([say("Hello.")])
    session = ChatSession(agent)
    listener = _Listener()
    session.add_listener(listener)
    sending = asyncio.create_task(session.send("Hi"))
    await _within(gate.reached.wait())
    # The page shows the message and the button that stops
    assert [getattr(i, "text", "") for i in session.items] == ["Hi"]
    assert listener.heard == ["running"]
    await _within(getattr(session, end)())
    await _within(sending)
    assert (session.status, agent.inputs) == ("idle", [])
    gate.go.set()
    await _within(session.send("Again"))
    assert len(agent.inputs) == 1


async def test_a_message_waits_for_the_capabilities() -> None:
    """A message that comes while the page still asks for them does not run ahead."""
    gate = _Gate()

    class Slow(ScriptedAgent):
        async def get_capabilities(self) -> None:  # type: ignore[override]
            await gate()

    agent = Slow([say("Hello.")])
    session = ChatSession(agent)
    starting = asyncio.create_task(session.start())
    await _within(gate.reached.wait())
    sending = asyncio.create_task(session.send("Hi"))
    await asyncio.sleep(0.01)
    assert agent.inputs == []
    gate.go.set()
    await _within(asyncio.gather(starting, sending))
    assert (len(agent.inputs), session.status) == (1, "idle")


@pytest.mark.parametrize("wait_for", ["capabilities", "run"])
async def test_a_time_limit_around_a_message_leaves_a_session_that_works(
    wait_for: str,
) -> None:
    """The application may give up on a message, and send the next one."""
    gate = _Gate()

    class Slow(ScriptedAgent):
        async def get_capabilities(self) -> None:  # type: ignore[override]
            if wait_for == "capabilities":
                await gate()

    agent = Slow([say("a " * 40), say("Hello.")], delay=0.01)
    session = ChatSession(agent)
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(session.send("Hi"), 0.1)
    assert session.status == "idle"
    assert all(getattr(item, "done", True) for item in session.items)
    gate.go.set()
    count = len(agent.inputs)
    await _within(session.send("Again"))
    assert len(agent.inputs) == count + 1


async def test_late_suggestions_do_not_free_a_chat_that_works() -> None:
    """A function that needs time for its suggestions is too late for the next message."""
    gates = [_Gate(), _Gate()]
    gates[1].go.set()
    asked = 0

    async def suggest(session: ChatSession) -> list[str]:
        nonlocal asked
        asked += 1
        gate = gates[asked - 1]
        await gate()
        return [f"Suggestion {asked}"]

    answer = _Gate()
    tool = frontend_tool(answer.__call__, name="wait")
    agent = ScriptedAgent([say("One."), call_frontend_tool("wait"), say("Two.")])
    session = ChatSession(agent, suggestions=suggest, tools=[tool])
    listener = _Listener()
    session.add_listener(listener)
    session._started = True
    first = asyncio.create_task(session.send("1"))
    await _within(gates[0].reached.wait())
    second = asyncio.create_task(session.send("2"))
    await _within(answer.reached.wait())
    gates[0].go.set()
    await _within(first)
    assert (session.status, session.suggestions) == ("running", [])
    assert listener.heard == ["running", "running"]
    answer.go.set()
    await _within(second)
    assert listener.heard == ["running", "running", "idle"]
    assert session.suggestions == ["Suggestion 2"]


@pytest.mark.parametrize("other", ["approve", "stop"])
async def test_two_answers_at_once_give_one_run(other: str) -> None:
    """While a slow channel draws the first answer, the second one arrives."""
    agent = ScriptedAgent([[ask_approval("a"), ask_approval("b")], say("Done.")])
    session = ChatSession(agent)
    await session.send("Go")
    listener = _Listener()
    listener.pause = lambda: asyncio.sleep(0.01)
    session.add_listener(listener)
    first, second = _open(session)
    last = session.stop() if other == "stop" else session.interact(_press(second))
    await _within(asyncio.gather(session.interact(_press(first)), last))
    assert len(agent.inputs) == 2
    assert {e.interrupt_id for e in agent.inputs[1].resume or []} == {
        first.id,
        second.id,
    }
    assert session.status == "idle"


async def test_a_question_comes_after_the_tools_that_still_work() -> None:
    """A question on the page can be answered at once, so no click is lost."""
    gate = _Gate()
    seen: list[int] = []
    slow = frontend_tool(gate.__call__, name="slow")
    risky = frontend_tool(lambda: "ok", name="risky", approval=True)
    script = [call_frontend_tool("risky"), call_frontend_tool("slow")]
    agent = ScriptedAgent([script, say("Done.")])
    session = ChatSession(agent, tools=[slow, risky])
    sending = asyncio.create_task(session.send("Go"))
    await _within(gate.reached.wait())
    seen.append(len(_open(session)))
    gate.go.set()
    await _within(sending)
    assert seen == [0]
    assert (session.status, len(_open(session))) == ("waiting", 1)
    await session.interact(_press(_open(session)[0]))
    results = [m for m in agent.inputs[1].messages if isinstance(m, ToolMessage)]
    assert {m.content for m in results} == {"done", "ok"}


async def test_a_stop_before_the_question_still_answers_the_agent() -> None:
    """AG-UI wants an answer to every interrupt, also to one the user never saw."""
    gate = _Gate()
    tool = frontend_tool(gate.__call__, name="slow")
    question = Step(lambda _: [Interrupt(id="int-1", reason="input")])
    agent = ScriptedAgent([[call_frontend_tool("slow"), question], say("Hm."), say("")])
    session = ChatSession(agent, tools=[tool])
    sending = asyncio.create_task(session.send("Go"))
    await _within(gate.reached.wait())
    await session.stop()
    await _within(sending)
    assert (session.status, _open(session)) == ("idle", [])
    await session.send("Something else")
    entries = agent.inputs[1].resume or []
    assert [(e.interrupt_id, e.status) for e in entries] == [("int-1", "cancelled")]
    await session.send("And more")
    assert not agent.inputs[2].resume


async def test_the_first_state_belongs_to_one_session() -> None:
    """The sessions of two users do not share what they change."""
    state = {"orders": [1]}
    one, two = (ChatSession(ScriptedAgent([]), state=state) for _ in range(2))
    one.state["orders"].append(2)
    assert (two.state, state) == ({"orders": [1]}, {"orders": [1]})


async def test_restated_calls_are_shown_with_their_results() -> None:
    """An agent that sends its messages only as a whole has cards too."""
    call = ToolCall(
        id="c1", function=FunctionCall(name="list_orders", arguments='{"late": true}')
    )
    messages: list[Message] = [
        UserMessage(id="u", content="Which?"),
        AssistantMessage(id="a", content="", tool_calls=[call]),
        ToolMessage(id="t", tool_call_id="c1", content="[1042]"),
        AssistantMessage(id="b", content="Order 1042."),
    ]
    snapshot = Step(lambda _: [MessagesSnapshotEvent(messages=messages)])
    cards = ComponentRegistry()
    cards.tool("list_orders")(
        lambda result, arguments: Card(widgets=[Text(text=f"{result} {arguments}")])
    )
    session = ChatSession(ScriptedAgent([snapshot, snapshot]), cards=cards)
    await session.send("Which?")
    await session.send("Which?")
    assert [item.kind for item in session.items] == ["message", "tool", "message"]
    tool = session.items[1]
    assert isinstance(tool, ToolItem) and tool.card is not None
    assert (tool.status, tool.arguments) == ("done", {"late": True})
    assert "[1042] {'late': True}" in str(tool.card)


async def test_a_restated_result_completes_a_streamed_call() -> None:
    """The call does not seem to run for ever when only the snapshot has its result."""

    def restate(run_input: Any) -> list[Any]:
        call = ToolCall(id="c1", function=FunctionCall(name="count", arguments="{}"))
        return [
            MessagesSnapshotEvent(
                messages=[
                    *run_input.messages,
                    AssistantMessage(id="a", tool_calls=[call]),
                    ToolMessage(id="t", tool_call_id="c1", content="7"),
                ]
            )
        ]

    start = Step(
        lambda _: [
            ToolCallStartEvent(tool_call_id="c1", tool_call_name="count"),
            ToolCallEndEvent(tool_call_id="c1"),
        ]
    )
    session = ChatSession(ScriptedAgent([[start, Step(restate)]]))
    await session.send("Go")
    (tool,) = [i for i in session.items if isinstance(i, ToolItem)]
    assert (tool.status, tool.result) == ("done", 7)


async def test_the_agent_gets_the_name_of_its_message_back() -> None:
    """An agent that speaks for several names each message."""
    named = Step(
        lambda _: [
            TextMessageStartEvent(message_id="a", name="stock"),
            TextMessageContentEvent(message_id="a", delta="Two are left."),
            TextMessageEndEvent(message_id="a"),
        ]
    )
    agent = ScriptedAgent([[named, say("More?")], say("Bye.")])
    session = ChatSession(agent)
    await session.send("How many?")
    await session.send("Thanks")
    names = [getattr(m, "name", None) for m in agent.inputs[1].messages]
    assert names == [None, "stock", None, None]


async def test_the_agent_gets_the_values_of_its_provider_back() -> None:
    """A signature of a call goes to the call, and one of a message to the message."""
    signed = Step(
        lambda _: [
            TextMessageStartEvent(message_id="m"),
            TextMessageContentEvent(message_id="m", delta="I look."),
            TextMessageEndEvent(message_id="m"),
            ToolCallStartEvent(
                tool_call_id="c", tool_call_name="look", parent_message_id="m"
            ),
            ToolCallEndEvent(tool_call_id="c"),
            ReasoningEncryptedValueEvent(
                subtype="tool-call", entity_id="c", encrypted_value="of the call"
            ),
            ReasoningEncryptedValueEvent(
                subtype="message", entity_id="m", encrypted_value="of the message"
            ),
            ToolCallResultEvent(message_id="r", tool_call_id="c", content="1"),
        ]
    )
    agent = ScriptedAgent([signed, say("Bye.")])
    session = ChatSession(agent)
    await session.send("Look")
    await session.send("Thanks")
    answer = next(m for m in agent.inputs[1].messages if m.id == "m")
    assert isinstance(answer, AssistantMessage)
    assert answer.encrypted_value == "of the message"
    (call,) = answer.tool_calls or []
    assert call.encrypted_value == "of the call"


async def test_a_restated_message_with_another_text_is_corrected() -> None:
    """The snapshot of the agent is right, and the message keeps its place."""

    def restate(run_input: Any) -> list[Any]:
        (user,) = run_input.messages
        answer = AssistantMessage(id="a", content="Order 1042.")
        return [MessagesSnapshotEvent(messages=[user, answer])]

    first = Step(
        lambda _: [
            TextMessageStartEvent(message_id="a"),
            TextMessageContentEvent(message_id="a", delta="Order 1041."),
            TextMessageEndEvent(message_id="a"),
        ]
    )
    session = ChatSession(ScriptedAgent([[first, Step(restate)]]))
    await session.send("Which?")
    texts = [item.text for item in session.items if isinstance(item, MessageItem)]
    assert texts == ["Which?", "Order 1042."]


async def test_capabilities_that_time_out_do_not_end_the_chat() -> None:
    """An error of the connection without a text is still named."""

    def late(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("", request=request)

    warnings: list[str] = []
    agent = HttpAgent(
        "http://agent.test/",
        capabilities_url="http://agent.test/capabilities",
        transport=httpx.MockTransport(late),
        warn=warnings.append,
    )
    assert await agent.get_capabilities() is None
    assert "ReadTimeout" in warnings[0]


async def test_a_card_function_may_have_options_of_its_own() -> None:
    """Only a second parameter without a default takes the arguments of the call."""
    seen: list[Any] = []
    cards = ComponentRegistry()

    @cards.tool("list_orders")
    def orders(result: Any, limit: int = 5) -> Card:
        seen.append(limit)
        return Card(widgets=[Text(text="x")])

    @cards.tool("count")
    def count(result: Any, arguments: Any = None) -> Card:
        seen.append(arguments)
        return Card(widgets=[Text(text="x")])

    script = [
        call_tool("list_orders", {"a": 1}, result=1),
        call_tool("count", {"a": 1}, result=1),
    ]
    await ChatSession(ScriptedAgent([script]), cards=cards).send("Go")
    assert seen == [5, {"a": 1}]


@pytest.mark.parametrize("text", ["nan", "inf", "-Infinity"])
async def test_a_number_that_json_does_not_have_is_refused(text: str) -> None:
    """The user reads it at the form, and the agent gets no `null`."""
    schema = {"properties": {"n": {"type": "number"}}}
    step = Step(lambda _: [Interrupt(id="i", reason="x", response_schema=schema)])
    agent = ScriptedAgent([step, say("Done.")])
    session = ChatSession(agent)
    await session.send("Go")
    await session.interact(
        Interaction(item_id="i", widget_id="submit", values={"n": text})
    )
    assert (session.status, len(agent.inputs)) == ("waiting", 1)
