"""Tests of a tool result that the agent marks as failed."""

import json
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import (
    AssistantMessage,
    CustomEvent,
    FunctionCall,
    MessagesSnapshotEvent,
    ReasoningEncryptedValueEvent,
    ToolCall,
    ToolCallResultEvent,
    ToolMessage,
)
from nicegui import ElementFilter
from nicegui.testing import user_simulation

from ag_ui_kit import (
    Card,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    Interaction,
    ScriptedAgent,
    Text,
    web,
)
from ag_ui_kit.client.check import check_stream
from ag_ui_kit.client.enforce import parse_event
from ag_ui_kit.client.errors import StreamError
from ag_ui_kit.client.items import NoticeItem, ToolItem
from ag_ui_kit.client.run_state import RunState, error_of
from ag_ui_kit.client.scripted import (
    Step,
    ask_approval,
    call_frontend_tool,
    call_tool,
    finish_tool,
    say,
)
from ag_ui_kit.client.tools import frontend_tool

HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }}"


def _restate(error: str | None, content: str | None = None) -> Step:
    """Send all messages again, with an error on each result."""

    def events(run: Any) -> list[Any]:
        messages = [
            message.model_copy(
                update={"error": error}
                | ({} if content is None else {"content": content})
            )
            if isinstance(message, ToolMessage)
            else message
            for message in run.messages
        ]
        return [MessagesSnapshotEvent(messages=messages)]

    return Step(events)


def _never_streamed(error: str | None, content: str = "") -> Step:
    """Send a call and its result only as messages."""

    def events(run: Any) -> list[Any]:
        call = ToolCall(id="c1", function=FunctionCall(name="count", arguments="{}"))
        return [
            MessagesSnapshotEvent(
                messages=[
                    *run.messages,
                    AssistantMessage(id="a1", tool_calls=[call]),
                    ToolMessage(
                        id="t1", tool_call_id="c1", content=content, error=error
                    ),
                ]
            )
        ]

    return Step(events)


def _tool(session: ChatSession) -> ToolItem:
    """Return the only tool call."""
    (item,) = [item for item in session.items if isinstance(item, ToolItem)]
    return item


def _cards() -> ComponentRegistry:
    """Return a card for the result."""
    cards = ComponentRegistry()
    cards.tool("count")(lambda n: Card(widgets=[Text(text=f"{n} late")]))
    return cards


@pytest.mark.parametrize("content", ["", "no database"])
async def test_a_result_with_an_error_looks_failed(content: str) -> None:
    """The reason takes the place of the result, and no card is drawn from it."""
    agent = ScriptedAgent([_never_streamed("no database", content)])
    session = ChatSession(agent, cards=_cards())
    await session.send("Go")
    item = _tool(session)
    assert (item.status, item.text, item.data, item.card) == (
        "failed",
        "no database",
        None,
        None,
    )


async def test_a_result_that_was_shown_becomes_a_failed_one() -> None:
    """The stream has no field for the error, so the agent corrects the call later."""
    agent = ScriptedAgent([call_tool("count", result=3), _restate("only a part")])
    session = ChatSession(agent, cards=_cards())
    await session.send("Go")
    item = _tool(session)
    assert item.status == "done" and item.card is not None
    await session.send("Go")
    assert (item.status, item.text, item.data) == ("failed", "only a part", 3)
    assert item.card is None


async def test_a_result_without_an_error_is_done() -> None:
    """An empty reason is none."""
    agent = ScriptedAgent([_never_streamed("", "3")])
    session = ChatSession(agent, cards=_cards())
    await session.send("Go")
    assert (_tool(session).status, _tool(session).data) == ("done", 3)


async def test_a_denied_call_stays_denied() -> None:
    """The answer to a denied call has an error too, and it did not fail."""
    agent = ScriptedAgent([ask_approval("wipe"), say("Kept."), _restate("denied")])
    session = ChatSession(agent)
    await session.send("Go")
    question = session.items[-1]
    await session.interact(Interaction(item_id=question.id, widget_id="deny"))
    await session.send("Go")
    assert _tool(session).status == "denied"


async def test_an_approved_call_can_fail() -> None:
    """The run after the approval restates the call with its error."""
    agent = ScriptedAgent(
        [ask_approval("wipe"), [finish_tool("ok")], _restate("disk is gone")]
    )
    session = ChatSession(agent)
    await session.send("Go")
    question = session.items[-1]
    await session.interact(Interaction(item_id=question.id, widget_id="approve"))
    await session.send("Go")
    assert (_tool(session).status, _tool(session).text) == ("failed", "disk is gone")


async def test_it_stays_failed_when_the_conversation_is_opened_again(
    tmp_path: Path,
) -> None:
    """Also after the agent restates the messages without the error."""
    store = ConversationStore(tmp_path / "chats.db")
    agent = ScriptedAgent([_never_streamed("no database", "3")])
    session = ChatSession(agent, conversations=store, cards=_cards())
    await session.send("Go")
    other = ChatSession(
        ScriptedAgent([_restate(None)]), conversations=store, cards=_cards()
    )
    await other.open(session.thread_id)
    for _ in range(2):
        item = _tool(other)
        assert (item.status, item.text, item.data) == ("failed", "no database", 3)
        assert item.card is None
        await other.send("Go")


async def test_the_page_shows_the_reason_and_what_came_back() -> None:
    """Both are plain text, and the line says that the call failed."""
    chats: list[ChatSession] = []
    agent = ScriptedAgent([_never_streamed(HOSTILE, json.dumps({"rows": 2}))])
    async with user_simulation(lambda: chats.append(web.chat(agent))) as user:
        await user.open("/")
        await chats[0].send("Go")
        await user.should_see(content="failed")
        with user:
            shown = [
                getattr(element, "text", "")
                for element in ElementFilter()
                if "agk-detail" in element.classes
            ]
        assert f'{HOSTILE}\n\n{{\n  "rows": 2\n}}' in shown


# A failure that the agent streams


def _result(**values: Any) -> dict[str, Any]:
    """Return the JSON of a result."""
    return {
        "type": "TOOL_CALL_RESULT",
        "messageId": "t1",
        "toolCallId": "c1",
        "content": "3",
        **values,
    }


def test_the_error_of_a_result_is_kept_without_a_warning() -> None:
    """The draft of AG-UI 1.1 describes it, and the tool message takes it."""
    warnings: list[str] = []
    event = parse_event(_result(error=HOSTILE), warnings.append)
    assert isinstance(event, ToolCallResultEvent)
    assert (error_of(event), warnings) == (HOSTILE, [])
    state = RunState()
    state.apply(event, warnings.append)
    (message,) = state.messages
    assert isinstance(message, ToolMessage) and message.error == HOSTILE


def test_an_empty_error_is_a_failure_and_a_warning() -> None:
    """The draft forbids an agent to send it, and tells a client to read a failure."""
    warnings: list[str] = []
    event = parse_event(_result(error=""), warnings.append)
    assert isinstance(event, ToolCallResultEvent) and error_of(event) == ""
    assert "empty error" in warnings[0]


@pytest.mark.parametrize("error", [None, 3, {"message": "no"}, ["no"], True])
def test_an_error_that_is_no_text_is_removed(error: Any) -> None:
    """AG-UI 1.0 has no such field, so a wrong value does not end the run."""
    warnings: list[str] = []
    event = parse_event(_result(error=error), warnings.append)
    assert isinstance(event, ToolCallResultEvent) and error_of(event) is None
    assert "/error" in warnings[0]


def test_only_a_result_keeps_the_field() -> None:
    """Another event loses it as every unknown field."""
    warnings: list[str] = []
    event = parse_event(
        {"type": "CUSTOM", "name": "x", "value": 1, "error": "no"}, warnings.append
    )
    assert not hasattr(event, "error")
    assert "/error" in warnings[0]


def test_a_malformed_result_stays_an_error() -> None:
    """The rest of the event is checked as before."""
    with pytest.raises(StreamError, match="malformed"):
        parse_event(_result(error="no", content=3), lambda _: None)


def test_the_check_of_a_stream_accepts_the_error() -> None:
    """`ag-ui-kit check` reports nothing about it."""
    events: list[dict[str, Any]] = [
        {"type": "RUN_STARTED", "threadId": "t", "runId": "r"},
        {"type": "TOOL_CALL_START", "toolCallId": "c1", "toolCallName": "count"},
        {"type": "TOOL_CALL_END", "toolCallId": "c1"},
        _result(error="no database"),
        {"type": "RUN_FINISHED", "threadId": "t", "runId": "r"},
    ]
    text = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
    report = check_stream(text)
    assert report.valid and not report.warnings


async def test_a_streamed_failure_looks_failed_at_once() -> None:
    """The card is never drawn, and what the tool returned stays."""
    drawn: list[int] = []
    cards = ComponentRegistry()

    @cards.tool("count")
    def draw(n: int) -> Card:
        drawn.append(n)
        return Card(widgets=[])

    agent = ScriptedAgent([[call_tool("count", result=3, error="only a part")]])
    session = ChatSession(agent, cards=cards)
    await session.send("Go")
    item = _tool(session)
    assert (item.status, item.text, item.data) == ("failed", "only a part", 3)
    assert item.card is None and drawn == []
    (message,) = [m for m in session.messages if isinstance(m, ToolMessage)]
    assert message.error == "only a part"


@pytest.mark.parametrize("error", ["", "error", "Error"])
async def test_an_error_without_a_reason_shows_the_result(error: str) -> None:
    """LangGraph sends the word alone, and the reason is in the result."""
    agent = ScriptedAgent([call_tool("count", result="no database", error=error)])
    session = ChatSession(agent)
    await session.send("Go")
    item = _tool(session)
    assert (item.status, item.text, item.data) == ("failed", "no database", None)


async def test_the_text_of_a_result_is_never_a_failure() -> None:
    """A tool can return such a text when all went well."""
    for text in ("Error: no database", '{"isError": true}', '{"error": "none"}'):
        session = ChatSession(ScriptedAgent([call_tool("count", result=text)]))
        await session.send("Go")
        assert _tool(session).status == "done"


async def test_a_streamed_failure_stays_in_a_kept_conversation(tmp_path: Path) -> None:
    """Also when the agent then restates the same result without the error."""
    store = ConversationStore(tmp_path / "chats.db")
    agent = ScriptedAgent([call_tool("count", result=3, error="no database")])
    session = ChatSession(agent, conversations=store, cards=_cards())
    await session.send("Go")
    other = ChatSession(
        ScriptedAgent([_restate(None)]), conversations=store, cards=_cards()
    )
    await other.open(session.thread_id)
    for _ in range(2):
        item = _tool(other)
        assert (item.status, item.text) == ("failed", "no database")
        await other.send("Go")


@pytest.mark.parametrize("content", [None, "4"])
async def test_a_snapshot_can_correct_a_streamed_failure(content: str | None) -> None:
    """Another result without an error is a correction, and the same one is not."""
    agent = ScriptedAgent(
        [[call_tool("count", result=3, error="no")], _restate(None, content)]
    )
    session = ChatSession(agent, cards=_cards())
    await session.send("Go")
    await session.send("Go")
    item = _tool(session)
    if content is None:
        assert (item.status, item.data) == ("failed", 3)
    else:
        assert (item.status, item.data) == ("done", 4)
        assert item.card is not None


async def test_a_front_end_tool_that_failed_is_not_corrected() -> None:
    """The result is that of the interface, whatever the agent says of it later."""

    def broken() -> str:
        raise ValueError("no")

    agent = ScriptedAgent(
        [call_frontend_tool("broken"), say("Oh"), _restate(None, "fine")]
    )
    session = ChatSession(agent, tools=[frontend_tool(broken, name="broken")])
    await session.send("Go")
    await session.send("Go")
    assert _tool(session).status == "failed"


# Marks of the frameworks


def _marked(mark: Any, *, tool: str = "count", between: bool = False) -> Step:
    """Return a result, and behind it the event that a framework marks it with."""

    def events(run: Any) -> list[Any]:
        steps = call_tool(tool, result="no database").make(run)
        result = steps[-1]
        assert isinstance(result, ToolCallResultEvent)
        other = [CustomEvent(name="x", value=1)] if between else []
        return [*steps, *other, mark(result)]

    return Step(events)


def _outcome(value: str) -> Any:
    """Return the event of Pydantic AI."""
    return lambda result: ReasoningEncryptedValueEvent(
        subtype="message", entity_id=result.message_id, encrypted_value=value
    )


@pytest.mark.parametrize(
    ("value", "status"),
    [
        ('{"pydantic_ai": {"outcome": "failed"}}', "failed"),
        ('{"pydantic_ai": {"outcome": "retried", "retry": {}}}', "failed"),
        ('{"pydantic_ai": {"outcome": "interrupted"}}', "done"),
        ('{"pydantic_ai": {"outcome": ["failed"]}}', "done"),
        ('{"outcome": "failed"}', "done"),
        ('["pydantic_ai"]', "done"),
        ("not JSON", "done"),
        ("[" * 5000, "done"),
    ],
)
async def test_the_outcome_of_pydantic_ai(value: str, status: str) -> None:
    """Only its own words, in its own place, mark a failure."""
    session = ChatSession(ScriptedAgent([_marked(_outcome(value))]), cards=_cards())
    await session.send("Go")
    assert _tool(session).status == status
    if status == "failed":
        assert _tool(session).text == "no database"


def _crewai(name: str) -> Any:
    """Return the event of CrewAI for an MCP tool."""
    return lambda _: CustomEvent(
        name="mcp_tool_execution_failed", value={"tool_name": name, "error": "x"}
    )


@pytest.mark.parametrize(
    ("name", "between", "status"),
    [("count", False, "failed"), ("other", False, "done"), ("count", True, "done")],
)
async def test_the_failed_mcp_tool_of_crewai(
    name: str, between: bool, status: str
) -> None:
    """The event names no call, so it counts only right behind the result of its tool."""
    agent = ScriptedAgent([_marked(_crewai(name), between=between)])
    session = ChatSession(agent)
    await session.send("Go")
    assert _tool(session).status == status
    assert not [item for item in session.items if isinstance(item, NoticeItem)]
