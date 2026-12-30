"""Tests of ChatSession against scripted agents."""

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, ClassVar

import httpx
import pytest
from ag_ui.core import (
    AgentCapabilities,
    AssistantMessage,
    BaseEvent,
    IdentityCapabilities,
    Interrupt,
    MessagesSnapshotEvent,
    RunAgentInput,
    ToolCallArgsEvent,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
    ToolMessage,
    ToolsCapabilities,
    UserMessage,
)

from ag_ui_kit import (
    Button,
    Card,
    ChatBusyError,
    ChatSession,
    ComponentRegistry,
    HttpAgent,
    Interaction,
    ScriptedAgent,
    Table,
    Text,
    frontend_tool,
)
from ag_ui_kit.channels import Channel, ChannelCapabilities, Delivery
from ag_ui_kit.client import run_state
from ag_ui_kit.client.interrupts import is_expired
from ag_ui_kit.client.items import (
    ActivityItem,
    ApprovalItem,
    Item,
    MessageItem,
    NoticeItem,
    ReasoningItem,
    StateItem,
    ToolItem,
)
from ag_ui_kit.client.scripted import (
    Step,
    ask_approval,
    call_frontend_tool,
    call_tool,
    fail,
    finish_tool,
    patch_state,
    say,
    set_state,
    show_activity,
)
from ag_ui_kit.client.tools import parse_arguments, parse_result

ORDERS = [{"id": 1042, "status": "late"}]


def _kinds(session: ChatSession) -> list[str]:
    """Return the kind of each item."""
    return [item.kind for item in session.items]


def _last(session: ChatSession, kind: type[Any]) -> Any:
    """Return the latest item of a kind."""
    return [item for item in session.items if isinstance(item, kind)][-1]


def _click(item: Item, widget: str, **values: Any) -> Interaction:
    """Return a click on a widget of an item."""
    return Interaction(item_id=item.id, widget_id=widget, values=values)


async def test_a_message_is_answered() -> None:
    """The user's message and the streamed answer are items, and the agent gets both."""
    agent = ScriptedAgent([say("Hello, **Ann**."), say("Bye.")])
    session = ChatSession(agent, context={"Shop": "Seoul", "Open": lambda: True})
    await session.send("Hi")
    await session.send("Thanks")
    texts = [
        (i.role, i.text, i.done) for i in session.items if isinstance(i, MessageItem)
    ]
    assert texts == [
        ("user", "Hi", True),
        ("assistant", "Hello, **Ann**.", True),
        ("user", "Thanks", True),
        ("assistant", "Bye.", True),
    ]
    assert session.status == "idle"
    second = agent.inputs[1]
    assert [m.content for m in second.messages] == ["Hi", "Hello, **Ann**.", "Thanks"]
    assert [(c.description, c.value) for c in second.context or []] == [
        ("Shop", "Seoul"),
        ("Open", "true"),
    ]
    assert second.protocol_version == "1.0"
    assert second.thread_id == agent.inputs[0].thread_id
    assert second.run_id != agent.inputs[0].run_id


async def test_an_empty_message_is_not_sent() -> None:
    """Spaces alone start no run."""
    agent = ScriptedAgent([])
    session = ChatSession(agent)
    await session.send("  \n")
    assert agent.inputs == [] and session.items == []


async def test_suggestions_follow_each_run() -> None:
    """A function is asked at the start and after each run."""
    session = ChatSession(
        ScriptedAgent([say("Hello")]),
        suggestions=lambda s: ["Next"] if s.messages else ["First"],
    )
    await session.start()
    assert session.suggestions == ["First"]
    await session.send("Hi")
    assert session.suggestions == ["Next"]


async def test_listeners_hear_every_change_in_order() -> None:
    """A listener can rebuild the chat from what it hears."""
    heard: list[str] = []

    class Listener:
        async def item_added(self, item: Item) -> None:
            heard.append(f"added {item.kind}")

        async def item_changed(self, item: Item) -> None:
            heard.append(f"changed {item.kind}")

        async def text_added(
            self, item: MessageItem | ReasoningItem, delta: str
        ) -> None:
            heard.append(f"text {delta}")

        async def item_removed(self, item: Item) -> None:
            heard.append(f"removed {item.kind}")

        async def status_changed(self, status: str, suggestions: list[str]) -> None:
            heard.append(status)

    session = ChatSession(ScriptedAgent([say("One two")]))
    await session.start()
    listener = Listener()
    session.add_listener(listener)
    await session.send("Hi")
    assert heard == [
        "added message",
        "running",
        "added message",
        "text  two",
        "changed message",
        "idle",
    ]
    session.remove_listener(listener)
    await session.set_state({})
    assert len(heard) == 6


async def test_a_tool_result_becomes_a_card() -> None:
    """The function gets the parsed result and the arguments, and its card is shown."""
    cards = ComponentRegistry()

    @cards.tool("list_orders")
    def orders(result: Any, arguments: Any) -> Card:
        assert arguments == {"status": "late"}
        return Card(widgets=[Table.from_records(result)])

    agent = ScriptedAgent(
        [[call_tool("list_orders", {"status": "late"}, result=ORDERS)]]
    )
    session = ChatSession(agent, cards=cards)
    await session.send("Late orders?")
    item = _last(session, ToolItem)
    assert item.status == "done"
    assert item.result == ORDERS
    assert item.card.widgets[0].rows == [[1042, "late"]]


async def test_a_failing_card_function_does_not_end_the_run() -> None:
    """The result stays, and a notice names the function's item and the error."""
    cards = ComponentRegistry()
    cards.tool("broken")(lambda result: result["missing"])
    cards.tool("wrong")(lambda result: "text")
    script = [
        [call_tool("broken", result={}), call_tool("wrong", result=1), say("Done")]
    ]
    session = ChatSession(ScriptedAgent(script), cards=cards)
    await session.send("Go")
    notices = [i.text for i in session.items if isinstance(i, NoticeItem)]
    assert notices == [
        "no card for the tool broken: 'missing'",
        "no card for the tool wrong: it returned str and not a Card",
    ]
    assert _last(session, MessageItem).text == "Done"


async def test_state_cards_change_in_place() -> None:
    """One item follows its part of the state, and other parts do not redraw it."""
    drawn: list[Any] = []
    cards = ComponentRegistry()

    @cards.state("/orders")
    def orders(value: Any) -> Card | None:
        drawn.append(value)
        return Card(widgets=[Table.from_records(value)]) if value else None

    script = [
        [
            set_state({"orders": []}),
            set_state({"orders": ORDERS, "note": ""}),
            patch_state([{"op": "replace", "path": "/note", "value": "x"}]),
            patch_state([{"op": "replace", "path": "/orders/0/status", "value": "ok"}]),
        ]
    ]
    session = ChatSession(ScriptedAgent(script), cards=cards)
    await session.send("Go")
    items = [i for i in session.items if isinstance(i, StateItem)]
    assert len(items) == 1
    assert items[0].card is not None
    assert items[0].card.widgets[0].rows == [[1042, "ok"]]  # type: ignore[union-attr]
    assert len(drawn) == 3
    session.state["orders"][0]["status"] = "sent"
    await session.set_state(session.state)
    assert items[0].data == [{"id": 1042, "status": "sent"}]


@pytest.mark.parametrize(
    "removal",
    [patch_state([{"op": "remove", "path": "/orders"}]), set_state({"note": ""})],
    ids=["patch", "snapshot"],
)
async def test_a_state_card_goes_with_its_part_of_the_state(removal: Any) -> None:
    """Rows that the agent took back do not stay in the chat."""
    cards = ComponentRegistry()

    @cards.state("/orders")
    def orders(value: Any) -> Card:
        return Card(widgets=[Table.from_records(value)])

    show = set_state({"orders": ORDERS})
    session = ChatSession(ScriptedAgent([[show], [removal], [show]]), cards=cards)
    for expected in (1, 0, 1):
        await session.send("Go")
        assert sum(isinstance(i, StateItem) for i in session.items) == expected


async def test_an_activity_always_has_a_card() -> None:
    """An activity without a function shows its type and its simple values."""
    script = [[show_activity("web_search", {"query": "ag-ui", "hits": [1]})]]
    session = ChatSession(ScriptedAgent(script))
    await session.send("Go")
    card = _last(session, ActivityItem).card
    assert card.widgets[0].text == "Web search"
    assert [f.label for f in card.widgets[1].fields] == ["query"]


async def test_a_record_of_pydantic_ai_is_not_shown() -> None:
    """It says for example that the tools changed. An application can still draw it."""
    name = "pydantic_ai_tool_availability_delta"
    script = [[show_activity(name, {"added": ["a"]}), say("Hello")]]
    session = ChatSession(ScriptedAgent(script))
    await session.send("Go")
    assert _kinds(session) == ["message", "message"]
    cards = ComponentRegistry()
    cards.activity(name)(lambda content: Card(widgets=[Text(text="Mine")]))
    session = ChatSession(ScriptedAgent(script), cards=cards)
    await session.send("Go")
    assert _last(session, ActivityItem).card == Card(widgets=[Text(text="Mine")])


async def test_activities_are_not_sent_back() -> None:
    """The next request holds the conversation without the activity."""
    agent = ScriptedAgent([[show_activity("a", {}), say("x")], say("y")])
    session = ChatSession(agent)
    await session.send("1")
    await session.send("2")
    assert [m.role for m in agent.inputs[1].messages] == ["user", "assistant", "user"]


@pytest.mark.parametrize(
    ("button", "approved", "status"),
    [("approve", True, "approved"), ("deny", False, "denied")],
)
async def test_an_approval_resumes_the_run(
    button: str, approved: bool, status: str
) -> None:
    """A click answers the interrupt, and the next run carries the answer."""
    agent = ScriptedAgent([ask_approval("cancel_order", {"id": 1042}), say("Done.")])
    session = ChatSession(agent)
    await session.send("Cancel 1042")
    assert session.status == "waiting"
    item, tool = _last(session, ApprovalItem), _last(session, ToolItem)
    assert (item.name, item.arguments) == ("cancel_order", {"id": 1042})
    assert tool.status == "waiting"
    assert [w.id for w in item.card.actions()] == ["approve", "deny"]
    with pytest.raises(ChatBusyError, match="waits for an answer"):
        await session.send("Hello?")

    await session.interact(_click(item, button))
    assert (item.status, session.status) == (status, "idle")
    assert item.card.actions() == []
    (entry,) = agent.inputs[1].resume or []
    assert (entry.interrupt_id, entry.status) == (item.id, "resolved")
    assert entry.payload == {"approved": approved}
    # A click that a slow channel sends twice does nothing
    await session.interact(_click(item, button))
    assert len(agent.inputs) == 2


async def test_an_approved_call_gets_its_result() -> None:
    """The result of the next run lands on the call that waited for the approval."""
    script: list[Any] = [
        ask_approval("cancel_order"),
        [finish_tool("Cancelled"), say("Done.")],
    ]
    session = ChatSession(ScriptedAgent(script))
    await session.send("Go")
    await session.interact(_click(_last(session, ApprovalItem), "approve"))
    item = _last(session, ToolItem)
    assert (item.status, item.text) == ("done", "Cancelled")


async def test_all_approvals_are_answered_before_the_run_goes_on() -> None:
    """Two questions of one run give one new run with two answers."""
    agent = ScriptedAgent([[ask_approval("a"), ask_approval("b")], say("Done.")])
    session = ChatSession(agent)
    await session.send("Go")
    first, second = [i for i in session.items if isinstance(i, ApprovalItem)]
    await session.interact(_click(second, "deny"))
    assert (session.status, len(agent.inputs)) == ("waiting", 1)
    await session.interact(_click(first, "approve"))
    payloads = {e.interrupt_id: e.payload for e in agent.inputs[1].resume or []}
    assert payloads == {first.id: {"approved": True}, second.id: {"approved": False}}


async def test_stop_cancels_open_approvals() -> None:
    """The agent gets a cancelled answer, because AG-UI asks for one."""
    agent = ScriptedAgent([ask_approval("a"), say("Cancelled.")])
    session = ChatSession(agent)
    await session.send("Go")
    await session.stop()
    assert [e.status for e in agent.inputs[1].resume or []] == ["cancelled"]
    assert _last(session, ApprovalItem).status == "cancelled"
    assert session.status == "idle"


def _interrupt(**values: Any) -> Step:
    """Return a step that asks something without a tool call."""
    return Step(lambda _: [Interrupt(id="int-1", reason="input", **values)])


async def test_a_question_shows_its_message_or_the_arguments_of_its_call() -> None:
    """A message beside arguments repeats the call, so only the arguments are shown."""
    steps = [
        _interrupt(message="Ship now?"),
        ask_approval("cancel_order", {"id": 1042}),
    ]
    shown = []
    for step in steps:
        session = ChatSession(ScriptedAgent([step]))
        await session.send("Go")
        item = _last(session, ApprovalItem)
        assert item.message
        shown.append([widget.type for widget in item.card.widgets])
    assert shown == [["header", "text", "actions"], ["header", "fields", "actions"]]


async def test_a_schema_becomes_a_form() -> None:
    """Each field has a widget, and the answer has the types of the schema."""
    schema = {
        "type": "object",
        "required": ["packers"],
        "properties": {
            "packers": {"type": "integer", "title": "Packers"},
            "shift": {"enum": ["day", "night"], "default": "day"},
            "urgent": {"type": "boolean", "default": False},
            "note": {"type": "string"},
        },
    }
    agent = ScriptedAgent([_interrupt(response_schema=schema), say("Done.")])
    session = ChatSession(agent)
    await session.send("Go")
    item = _last(session, ApprovalItem)
    widgets = {w.id: w for w in item.card.actions()}
    assert list(widgets) == ["packers", "shift", "urgent", "note", "submit", "cancel"]
    assert widgets["urgent"].value == "No"

    await session.interact(_click(item, "submit", packers=""))
    assert _last(session, NoticeItem).text == "Packers is missing"
    await session.interact(_click(item, "submit", packers="two"))
    # Only what is wrong with the newest answer stands in the chat
    notices = [i.text for i in session.items if isinstance(i, NoticeItem)]
    assert notices == ["Packers takes a number, not 'two'"]
    assert session.status == "waiting"
    await session.interact(
        _click(item, "submit", packers="3", shift="day", urgent="Yes")
    )
    assert not [i for i in session.items if isinstance(i, NoticeItem)]
    (entry,) = agent.inputs[1].resume or []
    assert entry.payload == {"packers": 3, "shift": "day", "urgent": True}
    assert isinstance(entry.payload["packers"], int)


async def test_lists_and_objects_of_a_form_are_json() -> None:
    """The agent gets the type that it asked for, and the user hears what is wrong."""
    fields = {
        "to": {"type": "array", "title": "To", "default": ["é"]},
        "options": {"type": "object"},
    }
    step = _interrupt(response_schema={"properties": fields})
    agent = ScriptedAgent([step, say("Done.")])
    session = ChatSession(agent)
    await session.send("Go")
    item = _last(session, ApprovalItem)
    assert item.card.actions()[0].value == '["é"]'
    for wrong in ("alice", '{"a": 1}', "[" * 5000):
        await session.interact(_click(item, "submit", to=wrong))
        assert _last(session, NoticeItem).text.startswith(
            'To takes JSON such as ["a", "b"], not '
        )
    await session.interact(_click(item, "submit", to='["alice"]', options='{"a": 1}'))
    (entry,) = agent.inputs[1].resume or []
    assert entry.payload == {"to": ["alice"], "options": {"a": 1}}


@pytest.mark.parametrize(
    ("required", "shown"),
    [
        (["approved"], ["approve", "deny"]),
        (["approved", "reason"], ["approved", "reason", "submit", "cancel"]),
    ],
)
async def test_an_approval_that_needs_more_is_a_form(
    required: list[str], shown: list[str]
) -> None:
    """The two buttons could not send the other required field."""
    fields = {"approved": {"type": "boolean"}, "reason": {"type": "string"}}
    step = _interrupt(response_schema={"properties": fields, "required": required})
    session = ChatSession(ScriptedAgent([step]))
    await session.send("Go")
    item = _last(session, ApprovalItem)
    assert [widget.id for widget in item.card.actions()] == shown


async def test_a_whole_number_may_be_longer_than_a_float() -> None:
    """JSON has no limit on it."""
    step = _interrupt(response_schema={"type": "integer"})
    agent = ScriptedAgent([step, say("Done.")])
    session = ChatSession(agent)
    await session.send("Go")
    await session.interact(
        _click(_last(session, ApprovalItem), "submit", value="1" * 400)
    )
    (entry,) = agent.inputs[1].resume or []
    assert entry.payload == int("1" * 400)


@pytest.mark.parametrize("name", ["submit", "cancel", ""])
async def test_a_field_may_have_the_name_of_a_button(name: str) -> None:
    """The field gets an id of its own, and the answer keeps its name."""
    fields = {name: {"type": "string"}, "field-submit": {"type": "string"}}
    step = _interrupt(response_schema={"properties": fields})
    agent = ScriptedAgent([step, say("Done.")])
    session = ChatSession(agent)
    await session.send("Go")
    item = _last(session, ApprovalItem)
    first, second, *buttons = [widget.id for widget in item.card.actions()]
    assert (second, buttons) == ("field-submit", ["submit", "cancel"])
    await session.interact(_click(item, "submit", **{first: "x", second: "y"}))
    (entry,) = agent.inputs[1].resume or []
    assert entry.payload == {name: "x", "field-submit": "y"}


async def test_a_schema_that_is_not_one_asks_for_approval() -> None:
    """Fields that are not an object, and a wrong `required`, do not end the chat."""
    wrong = {"properties": {"a": {"type": "string"}}, "required": 5}
    script = [
        _interrupt(response_schema={"properties": 5}),
        _interrupt(response_schema=wrong),
        say("Done."),
    ]
    agent = ScriptedAgent(script)
    session = ChatSession(agent)
    await session.send("Go")
    item = _last(session, ApprovalItem)
    assert [widget.id for widget in item.card.actions()] == ["approve", "deny"]
    await session.interact(_click(item, "submit"))
    assert _last(session, NoticeItem).text == "this question has no form to send"
    await session.interact(_click(item, "approve"))
    await session.interact(_click(_last(session, ApprovalItem), "submit"))
    (entry,) = agent.inputs[2].resume or []
    assert entry.payload == {}


async def test_a_question_may_use_an_id_again() -> None:
    """Each question can be answered, also when the agent gives all of them one id."""
    script = [_interrupt(message="A?"), _interrupt(message="B?"), say("Done.")]
    agent = ScriptedAgent(script)
    session = ChatSession(agent)
    await session.send("Go")
    await session.interact(_click(_last(session, ApprovalItem), "approve"))
    await session.interact(_click(_last(session, ApprovalItem), "deny"))
    assert session.status == "idle"
    asked = [i for i in session.items if isinstance(i, ApprovalItem)]
    assert [(i.message, i.status) for i in asked] == [
        ("A?", "approved"),
        ("B?", "denied"),
    ]
    sent = [(agent.inputs[n].resume or [])[0] for n in (1, 2)]
    assert [entry.interrupt_id for entry in sent] == ["int-1", "int-1"]


async def test_an_expired_interrupt_is_cancelled() -> None:
    """An approval that comes too late is not sent as one."""
    script = [_interrupt(expires_at="2020-01-01T00:00:00Z"), say("Too late.")]
    agent = ScriptedAgent(script)
    session = ChatSession(agent)
    await session.send("Go")
    await session.interact(_click(_last(session, ApprovalItem), "approve"))
    assert _last(session, ApprovalItem).status == "expired"
    assert [e.status for e in agent.inputs[1].resume or []] == ["cancelled"]


async def test_a_listener_that_is_removed_hears_nothing() -> None:
    """Removing it twice is no error, because a page can stop more than once."""
    heard: list[str] = []

    class Listener:
        async def item_added(self, item: Item) -> None:
            heard.append(item.kind)

        async def item_changed(self, item: Item) -> None:
            heard.append(item.kind)

        async def text_added(self, item: Item, delta: str) -> None:
            heard.append(delta)

        async def item_removed(self, item: Item) -> None:
            heard.append(item.kind)

        async def status_changed(self, status: str, suggestions: list[str]) -> None:
            heard.append(status)

    session, listener = ChatSession(ScriptedAgent([say("Hello.")] * 2)), Listener()
    session.add_listener(listener)
    await session.send("Hi")
    assert heard == ["message", "running", "message", "message", "idle"]
    heard.clear()
    session.remove_listener(listener)
    session.remove_listener(listener)
    await session.send("Hi")
    assert heard == []


def test_the_time_of_an_interrupt_may_have_any_offset() -> None:
    """A time without an offset is in UTC."""
    now = datetime.now(UTC)
    east = timezone(timedelta(hours=10))
    for hours, passed in ((-1, True), (1, False)):
        time = now + timedelta(hours=hours)
        for text in (time.replace(tzinfo=None), time.astimezone(east)):
            asked = Interrupt(id="i", reason="r", expires_at=text.isoformat())
            assert is_expired(asked) is passed, text
    assert not is_expired(Interrupt(id="i", reason="r", expires_at="soon"))


async def test_a_frontend_tool_runs_and_answers() -> None:
    """The result reaches the agent in a run of its own."""

    @frontend_tool
    async def add(a: int, b: int) -> int:
        """Add two numbers."""
        return a + b

    agent = ScriptedAgent([call_frontend_tool("add", {"a": 2, "b": 3}), say("5")])
    session = ChatSession(agent, tools=[add])
    await session.send("2 + 3?")
    (tool,) = agent.inputs[0].tools or []
    assert (tool.name, tool.description) == ("add", "Add two numbers.")
    assert set((tool.parameters or {})["properties"]) == {"a", "b"}
    answer = agent.inputs[1].messages[-1]
    assert isinstance(answer, ToolMessage)
    assert answer.content == "5"
    assert _last(session, ToolItem).result == 5


async def test_a_failing_frontend_tool_tells_the_agent() -> None:
    """Wrong arguments are an answer, so the agent can correct them."""

    @frontend_tool
    def double(a: int) -> int:
        return 2 * a

    agent = ScriptedAgent([call_frontend_tool("double", {"a": "x"}), say("Sorry")])
    session = ChatSession(agent, tools=[double])
    await session.send("Go")
    answer = agent.inputs[1].messages[-1]
    assert isinstance(answer, ToolMessage)
    assert answer.error is not None and "ValidationError" in answer.error
    assert _last(session, ToolItem).status == "failed"


@pytest.mark.parametrize("button", ["approve", "deny"])
async def test_a_frontend_tool_waits_for_approval(button: str) -> None:
    """The function runs only after the user approves."""
    ran: list[str] = []

    @frontend_tool(approval=True, name="save")
    def save_note(text: str) -> str:
        ran.append(text)
        return "saved"

    agent = ScriptedAgent([call_frontend_tool("save", {"text": "x"}), say("OK")])
    session = ChatSession(agent, tools=[save_note])
    await session.send("Save x")
    assert (session.status, ran) == ("waiting", [])
    await session.interact(_click(_last(session, ApprovalItem), button))
    answer = agent.inputs[1].messages[-1]
    if button == "approve":
        assert (ran, answer.content) == (["x"], "saved")
        assert _last(session, ToolItem).status == "done"
    else:
        assert (ran, answer.content) == ([], "The user denied this call.")
        assert _last(session, ToolItem).status == "denied"
    assert not agent.inputs[1].resume


def _wipe(ran: list[str]) -> Any:
    """Return a tool that needs approval and notes its calls."""

    @frontend_tool(approval=True, name="wipe")
    def wipe(path: str) -> str:
        ran.append(path)
        return "gone"

    return wipe


async def _answer_with(*runs: list[dict[str, Any]], tool: Any) -> ChatSession:
    """Send a message to an agent that answers with these events, run after run."""
    left = list(runs)

    def answer(request: httpx.Request) -> httpx.Response:
        events = [
            {"type": "RUN_STARTED", "threadId": "t", "runId": "r"},
            *(left.pop(0) if left else []),
        ]
        if events[-1]["type"] != "RUN_FINISHED":
            events.append({"type": "RUN_FINISHED", "threadId": "t", "runId": "r"})
        body = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
        headers = {"content-type": "text/event-stream"}
        return httpx.Response(200, headers=headers, content=body.encode())

    agent = HttpAgent("http://agent.test/", transport=httpx.MockTransport(answer))
    session = ChatSession(agent, tools=[tool])
    await session.send("Go")
    return session


def _call(path: str) -> list[dict[str, Any]]:
    """Return the events of a call of `wipe`, always with the same id."""
    return [
        {"type": "TOOL_CALL_START", "toolCallId": "c1", "toolCallName": "wipe"},
        {
            "type": "TOOL_CALL_ARGS",
            "toolCallId": "c1",
            "delta": json.dumps({"path": path}),
        },
        {"type": "TOOL_CALL_END", "toolCallId": "c1"},
    ]


async def test_a_call_with_the_id_of_an_earlier_one_is_named() -> None:
    """It neither runs nor changes the earlier call, and the chat says so."""
    ran: list[str] = []
    session = await _answer_with(_call("a"), [], _call("b"), tool=_wipe(ran))
    await session.interact(_click(_last(session, ApprovalItem), "approve"))
    await session.send("Again")
    assert (ran, session.status) == (["a"], "idle")
    assert "the id of an earlier call" in _last(session, NoticeItem).text
    assert _last(session, ToolItem).arguments == {"path": "a"}
    calls = [c for m in session.messages for c in getattr(m, "tool_calls", None) or []]
    assert [call.function.arguments for call in calls] == ['{"path": "a"}']


def test_a_call_with_the_id_of_a_message_gets_a_message_of_its_own() -> None:
    """Two messages with one id would hide the later one."""
    question = UserMessage(id="shared", content="Hi")
    state = run_state.RunState([question])
    state.apply(
        ToolCallStartEvent(tool_call_id="shared", tool_call_name="look"),
        lambda text: None,
    )
    assert state.find("shared") is question
    assert [message.id for message in state.messages] == ["shared", "shared-call"]


async def test_a_question_cannot_take_the_place_of_an_approval() -> None:
    """An interrupt with the id of the tool's question does not answer for the tool."""
    ran: list[str] = []
    asked = {
        "type": "RUN_FINISHED",
        "threadId": "t",
        "runId": "r",
        "outcome": {
            "type": "interrupt",
            "interrupts": [{"id": "approval-c1", "reason": "x", "message": "More?"}],
        },
    }
    session = await _answer_with([*_call("home"), asked], tool=_wipe(ran))
    question, approval = [i for i in session.items if isinstance(i, ApprovalItem)]
    assert question.id != approval.id
    await session.interact(_click(question, "approve"))
    assert (ran, session.status) == ([], "waiting")
    await session.interact(_click(approval, "deny"))
    assert (ran, session.status) == ([], "idle")


async def test_a_restated_call_can_be_answered_again() -> None:
    """A snapshot that leaves the result out opens a new question, which has its own id."""
    ran: list[str] = []
    function = {"name": "wipe", "arguments": '{"path": "home"}'}
    call = {"id": "c1", "type": "function", "function": function}
    message = {"id": "z", "role": "assistant", "toolCalls": [call]}
    snapshot = {"type": "MESSAGES_SNAPSHOT", "messages": [message]}
    session = await _answer_with(_call("tmp"), [snapshot], tool=_wipe(ran))
    await session.interact(_click(_last(session, ApprovalItem), "approve"))
    assert (ran, session.status) == (["tmp"], "waiting")
    await session.interact(_click(_last(session, ApprovalItem), "deny"))
    assert (ran, session.status) == (["tmp"], "idle")


async def test_deep_json_in_a_call_is_text() -> None:
    """Python fails on JSON this deep, and the chat does not."""
    deep = "[" * 200_000
    session = ChatSession(ScriptedAgent([call_tool("look", result=deep), say("Hm.")]))
    await session.send("Go")
    assert _last(session, ToolItem).result == deep
    with pytest.raises(ValueError, match="nested too deep"):
        parse_arguments('{"a":' + deep)


def test_half_a_pair_is_replaced() -> None:
    """Text that UTF-8 cannot hold gets U+FFFD, and a whole pair stays a character."""
    assert parse_arguments(r'{"\ud800": ["\udfff", "\ud83d\ude00"]}') == {
        "\ufffd": ["\ufffd", "\U0001f600"]
    }
    assert parse_result(r'"a\ud800"')[0] == "a\ufffd"


async def test_a_patch_cannot_fill_the_memory() -> None:
    """Copies of the whole state would double it with each step."""
    copies = [{"op": "copy", "from": "", "path": f"/k{n}"} for n in range(40)]
    agent = ScriptedAgent([[set_state({"a": 1}), patch_state(copies)], say("Hi")])
    session = ChatSession(agent)
    await session.send("Go")
    assert "longer than 8388608 characters" in _last(session, NoticeItem).text
    assert (session.state, session.status) == ({"a": 1}, "idle")


async def test_many_small_patches_cannot_fill_the_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The limit holds for the state, not only for one event."""
    monkeypatch.setattr(run_state, "MAX_EVENT_SIZE", 100)
    text = "x" * 30
    steps = [
        patch_state([{"op": "add", "path": f"/k{n}", "value": text}]) for n in range(4)
    ]
    session = ChatSession(ScriptedAgent([[set_state({}), *steps]]))
    await session.send("Go")
    assert "makes the state longer than 100" in _last(session, NoticeItem).text
    assert session.state == {"k0": text, "k1": text}


async def test_patches_cannot_nest_the_state_without_end() -> None:
    """The limit on nesting holds for the state, not only for one event."""
    steps = [set_state({"a": {}})]
    for depth in range(1, 200):
        path = "/a" * (depth + 1)
        steps.append(patch_state([{"op": "add", "path": path, "value": {}}]))
    session = ChatSession(ScriptedAgent([steps]))
    await session.send("Go")
    assert "deeper than 100 levels" in _last(session, NoticeItem).text


async def test_a_failing_patch_changes_nothing() -> None:
    """The steps before the one that fails are taken back."""
    patch: list[dict[str, Any]] = [
        {"op": "replace", "path": "/a", "value": 2},
        {"op": "copy", "from": "/b", "path": "/c"},
    ]
    session = ChatSession(ScriptedAgent([[set_state({"a": 1}), patch_state(patch)]]))
    await session.send("Go")
    assert session.state == {"a": 1}


async def test_an_item_that_cannot_be_drawn_does_not_lock_the_chat() -> None:
    """After an error of a channel the session takes the next message."""

    class Broken(Channel):
        capabilities = ChannelCapabilities(streams=True, edits=True)
        statuses: ClassVar[list[str]] = []

        async def start(self) -> None: ...
        async def stop(self) -> None: ...
        def render(self, card: Card) -> Any: ...
        async def update(self, ref: Any, item: Item) -> None: ...
        async def stream(
            self, ref: Any, item: MessageItem | ReasoningItem, delta: str
        ) -> None: ...
        async def delete(self, ref: Any) -> None: ...
        def decode_interaction(self, payload: Any) -> Any: ...

        async def post(self, item: Item) -> Any:
            if item.kind == "tool":
                raise RuntimeError("cannot draw this")

        async def set_status(self, status: Any, suggestions: Any) -> None:
            self.statuses.append(status)

    channel = Broken()
    session = ChatSession(ScriptedAgent([call_tool("look", result=1), say("Hi")]))
    await Delivery(session, channel).start()
    with pytest.raises(RuntimeError, match="cannot draw this"):
        await session.send("Go")
    assert (session.status, channel.statuses[-1]) == ("idle", "idle")
    await session.send("Again")
    assert _last(session, MessageItem).text == "Hi"


async def test_a_channel_without_edits_forgets_an_item_that_is_gone() -> None:
    """Python can give the number of the old item to a later one, which must arrive too."""
    sent: list[str] = []

    class Mail(Channel):
        capabilities = ChannelCapabilities(streams=False, edits=False)

        async def start(self) -> None: ...
        async def stop(self) -> None: ...
        def render(self, card: Card) -> Any: ...
        async def update(self, ref: Any, item: Item) -> None: ...
        async def stream(
            self, ref: Any, item: MessageItem | ReasoningItem, delta: str
        ) -> None: ...
        async def delete(self, ref: Any) -> None:
            raise AssertionError("a sent mail stays")

        def decode_interaction(self, payload: Any) -> Any: ...

        async def post(self, item: Item) -> Any:
            assert isinstance(item, MessageItem)
            sent.append(item.text)

    session = ChatSession(ScriptedAgent([]))
    delivery = Delivery(session, Mail())
    item = MessageItem(id="a", role="assistant", text="One")
    session.items.append(item)
    await delivery.item_added(item)
    await delivery.item_removed(item)
    item.text = "Two"
    await delivery.item_changed(item)
    await delivery.item_changed(item)
    assert sent == ["One", "Two"]


async def test_failing_suggestions_do_not_lock_the_chat() -> None:
    """The channel hears that the chat is idle, also when the function raises an error."""
    heard: list[str] = []

    class Listener:
        def __getattr__(self, name: str) -> Any:
            async def hear(*arguments: Any) -> None:
                if name == "status_changed":
                    heard.append(arguments[0])

            return hear

    def suggest(session: ChatSession) -> list[str]:
        if session.messages:
            raise RuntimeError("no suggestions")
        return []

    session = ChatSession(ScriptedAgent([say("Hi")]), suggestions=suggest)
    session.add_listener(Listener())
    await session.send("Go")
    assert (session.status, heard[-1]) == ("idle", "idle")


async def test_endless_frontend_calls_are_stopped() -> None:
    """An agent that always calls the tool again does not run for ever."""
    tool = frontend_tool(lambda: "again", name="again")
    agent = ScriptedAgent([call_frontend_tool("again")], repeat=True)
    session = ChatSession(agent, tools=[tool])
    await session.send("Go")
    assert len(agent.inputs) == 20
    assert "stopped after 20 runs" in _last(session, NoticeItem).text


async def test_capabilities_name_the_chat_and_switch_tools_off() -> None:
    """The agent's name is the title, and an agent without front-end tools gets none."""
    capabilities = AgentCapabilities(
        identity=IdentityCapabilities(name="Shop"),
        tools=ToolsCapabilities(client_provided=False),
    )
    tool = frontend_tool(lambda: 1, name="one")
    agent = ScriptedAgent([say("Hi")], capabilities=capabilities)
    session = ChatSession(agent, tools=[tool])
    await session.send("Hi")
    assert session.title == "Shop"
    assert agent.inputs[0].tools == []


async def test_a_click_sends_its_value_or_its_label() -> None:
    """A button without a handler speaks for the user."""
    cards = ComponentRegistry()
    buttons: list[Any] = [
        Button(id="a", label="Refund"),
        Button(id="b", label="Keep", value="Keep it"),
    ]
    cards.tool("t")(lambda result: Card(widgets=buttons))
    agent = ScriptedAgent([call_tool("t", result=1), say("1"), say("2")])
    session = ChatSession(agent, cards=cards)
    await session.send("Go")
    item = _last(session, ToolItem)
    await session.interact(_click(item, "a"))
    await session.interact(Interaction(item_id=item.id, widget_id="b", value="Keep it"))
    assert [m.content for m in agent.inputs[2].messages if m.role == "user"] == [
        "Go",
        "Refund",
        "Keep it",
    ]


async def test_a_click_runs_its_handler() -> None:
    """A handler gets the values of the card and the session."""
    seen: list[Any] = []

    async def refund(interaction: Interaction, session: ChatSession) -> None:
        seen.append(interaction.values)
        await session.send("Refund it")

    cards = ComponentRegistry()
    cards.tool("t")(lambda result: Card(widgets=[Button(id="refund", label="Refund")]))
    agent = ScriptedAgent([call_tool("t", result=1), say("Done")])
    session = ChatSession(agent, cards=cards, actions={"refund": refund})
    await session.send("Go")
    await session.interact(_click(_last(session, ToolItem), "refund", reason="late"))
    assert seen == [{"reason": "late"}]
    assert _last(session, MessageItem).text == "Done"


async def test_an_agent_error_is_a_notice() -> None:
    """RUN_ERROR is shown with the agent's words, and the chat goes on."""
    agent = ScriptedAgent([[say("Wait"), fail("no model")], say("Better")])
    session = ChatSession(agent)
    await session.send("Go")
    assert _last(session, NoticeItem).text == "no model"
    assert session.status == "idle"
    await session.send("Again")
    assert _last(session, MessageItem).text == "Better"


async def test_an_unreachable_agent_is_a_notice() -> None:
    """The user reads which address failed and what to check."""

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    agent = HttpAgent("http://agent.test/", transport=httpx.MockTransport(refuse))
    session = ChatSession(agent)
    await session.send("Go")
    text = _last(session, NoticeItem).text
    assert text.startswith("cannot reach the agent at http://agent.test/ (refused)")


class _SlowAgent:
    """Starts a text and a tool call, then waits until it is stopped."""

    def __init__(self) -> None:
        self.waiting = asyncio.Event()
        self.inputs: list[RunAgentInput] = []

    async def run(self, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
        """Play a run that ends only the second time."""
        self.inputs.append(run_input)
        first = len(self.inputs) == 1
        script = [call_frontend_tool("t"), say("Half a")] if first else say("Whole")
        async for event in ScriptedAgent([script]).run(run_input):
            if first and event.type == "TEXT_MESSAGE_END":
                self.waiting.set()
                await asyncio.Event().wait()
            yield event

    async def get_capabilities(self) -> None:
        """Say nothing."""


async def test_a_run_can_be_stopped() -> None:
    """Stopping closes what was open, and the next request answers the open call."""
    agent = _SlowAgent()
    session = ChatSession(agent)
    sending = asyncio.create_task(session.send("Go"))
    await agent.waiting.wait()
    with pytest.raises(ChatBusyError, match="still answering"):
        await session.send("Hello?")
    await session.stop()
    await sending
    assert session.status == "idle"
    assert _kinds(session) == ["message", "tool", "message", "notice"]
    assert _last(session, MessageItem).done
    assert _last(session, ToolItem).status == "failed"
    await session.send("Again")
    roles = [m.role for m in agent.inputs[1].messages]
    assert roles == ["user", "assistant", "tool", "assistant", "user"]


async def test_wrong_options_are_refused() -> None:
    """The message names the option and what to do."""
    tool = frontend_tool(lambda: 1, name="one")
    with pytest.raises(ValueError, match="two front-end tools are named 'one'"):
        ChatSession("http://x", tools=[tool, tool])
    with pytest.raises(ValueError, match="`headers` needs the agent as an address"):
        ChatSession(ScriptedAgent([]), headers={"a": "b"})
    registry = ComponentRegistry()
    registry.tool("a")(lambda result: Card(widgets=[Text(text="x")]))
    with pytest.raises(
        ValueError, match="two functions are registered for the tool 'a'"
    ):
        registry.tool("a")(lambda result: None)
    with pytest.raises(ValueError, match="must start with a slash: /orders"):
        registry.state("orders")


def _call_events(call_id: str, name: str, arguments: str) -> list[BaseEvent]:
    """Return the events of one tool call."""
    return [
        ToolCallStartEvent(tool_call_id=call_id, tool_call_name=name),
        ToolCallArgsEvent(tool_call_id=call_id, delta=arguments),
        ToolCallEndEvent(tool_call_id=call_id),
    ]


async def test_a_call_that_is_stated_again_after_the_approval_keeps_its_arguments() -> (
    None
):
    """LangGraph starts the approved call again, with the same id, before its result."""
    call = _call_events("call-1", "cancel_order", '{"order_id": 1042}')
    result = ToolCallResultEvent(
        message_id="m-1", tool_call_id="call-1", content="cancelled"
    )
    question = Interrupt(
        id="int-1", reason="langgraph:interrupt", tool_call_id="call-1"
    )
    agent = ScriptedAgent(
        [Step(lambda _: [*call, question]), Step(lambda _: [*call, result])]
    )
    session = ChatSession(agent)
    await session.send("Cancel order 1042")
    await session.interact(_click(_last(session, ApprovalItem), "approve"))
    tool = _last(session, ToolItem)
    assert (tool.arguments, tool.status) == ({"order_id": 1042}, "done")
    message = session.messages[1]
    assert isinstance(message, AssistantMessage) and message.tool_calls
    assert message.tool_calls[0].function.arguments == '{"order_id": 1042}'


async def test_a_front_end_tool_waits_for_the_question_of_google_adk() -> None:
    """The metadata names the call, which must not run before the user approves."""
    ran = []

    @frontend_tool
    def cancel_order(order_id: int) -> str:
        ran.append(order_id)
        return "cancelled"

    question = Interrupt(
        id="ask-1",
        reason="confirmation",
        tool_call_id="ask-1",
        metadata={"adk": {"originalFunctionCall": {"id": "call-1"}}},
    )
    events: list[BaseEvent | Interrupt] = [
        *_call_events("call-1", "cancel_order", '{"order_id": 1042}'),
        question,
    ]
    session = ChatSession(ScriptedAgent([Step(lambda _: events)]), tools=[cancel_order])
    await session.send("Cancel order 1042")
    assert (ran, session.status) == ([], "waiting")


@pytest.mark.parametrize(
    ("button", "status"), [("approve", "done"), ("deny", "denied")]
)
async def test_google_adk_asks_about_the_call_that_waits(
    button: str, status: str
) -> None:
    """Google ADK asks with a call of its own, which names the other in the metadata."""
    asked = {"id": "call-1", "name": "cancel_order", "args": {"order_id": 1042}}
    question = Interrupt(
        id="ask-1",
        reason="confirmation",
        tool_call_id="ask-1",
        metadata={"adk": {"originalFunctionCall": asked}},
    )
    waits = ToolCallResultEvent(
        message_id="m-1", tool_call_id="call-1", content='{"error": "confirm first"}'
    )
    result = ToolCallResultEvent(message_id="m-2", tool_call_id="call-1", content="ok")
    first: list[BaseEvent | Interrupt] = [
        *_call_events("call-1", "cancel_order", '{"order_id": 1042}'),
        *_call_events("ask-1", "adk_request_confirmation", "{}"),
        waits,
        question,
    ]
    # The integration restates the messages, with the call that only asked
    second = Step(lambda run: [MessagesSnapshotEvent(messages=run.messages), result])
    agent = ScriptedAgent([Step(lambda _: first), second])
    session = ChatSession(agent)
    await session.send("Cancel order 1042")
    approval, tool = _last(session, ApprovalItem), _last(session, ToolItem)
    assert (approval.name, approval.arguments) == ("cancel_order", {"order_id": 1042})
    assert (tool.name, tool.status, tool.text) == ("cancel_order", "waiting", "")
    assert _kinds(session).count("tool") == 1
    await session.interact(_click(approval, button))
    assert (tool.status, tool.text) == (status, "ok")
    assert _kinds(session).count("tool") == 1


async def test_a_denied_call_without_a_result_stays_denied() -> None:
    """An agent may say nothing about it, and the next message still finds it denied."""
    agent = ScriptedAgent([ask_approval("wipe"), say("Kept."), say("Hello.")])
    session = ChatSession(agent)
    await session.send("Go")
    item = _last(session, ApprovalItem)
    await session.interact(Interaction(item_id=item.id, widget_id="deny"))
    await session.send("Hi")
    assert _last(session, ToolItem).status == "denied"
    (answer,) = [m for m in agent.inputs[2].messages if isinstance(m, ToolMessage)]
    assert answer.content == "The user denied this call."
