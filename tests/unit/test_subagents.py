"""Tests of what a chat shows of the agents that its agent gives work to."""

import asyncio
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import (
    ActivitySnapshotEvent,
    AssistantMessage,
    BaseEvent,
    Interrupt,
    MessagesSnapshotEvent,
    ReasoningEndEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    RunAgentInput,
    SubagentFinishedEvent,
    SubagentStartedEvent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    TextMessageStartEvent,
    ToolCallEndEvent,
    ToolCallStartEvent,
    UserMessage,
)

from ag_ui_kit import (
    ChatSession,
    ConversationStore,
    Interaction,
    Labels,
    ScriptedAgent,
    frontend_tool,
)
from ag_ui_kit.client.items import (
    ActivityItem,
    ApprovalItem,
    Item,
    MessageItem,
    SubagentItem,
    ToolItem,
)
from ag_ui_kit.client.scripted import (
    Step,
    ask_approval,
    call_frontend_tool,
    call_tool,
    delegate,
    fail,
    finish_tool,
    say,
    think,
)

HOSTILE = "<img src=x onerror=alert(1)>\n# {name}"


def _events(*events: BaseEvent | Interrupt) -> Step:
    """Return a step that sends these events as they are."""
    return Step(lambda _: list(events))


def _text(message_id: str, text: str, owner: str | None = None) -> list[BaseEvent]:
    """Return the events of a message."""
    return [
        TextMessageStartEvent(
            message_id=message_id, role="assistant", subagent_run_id=owner
        ),
        TextMessageContentEvent(message_id=message_id, delta=text),
        TextMessageEndEvent(message_id=message_id),
    ]


def _tree(session: ChatSession, owner: str = "") -> list[Any]:
    """Return what the chat shows, with the items of each sub-agent below its name."""
    shown: list[Any] = []
    for item in session.items:
        if item.subagent != owner:
            continue
        if isinstance(item, SubagentItem):
            shown.append((item.name, item.status, _tree(session, item.id)))
        elif isinstance(item, ToolItem | ApprovalItem):
            shown.append(f"{item.name}: {item.status}")
        else:
            shown.append(getattr(item, "text", item.kind))
    return shown


def _all(session: ChatSession, kind: type[Item]) -> list[Any]:
    """Return the items of a kind."""
    return [item for item in session.items if isinstance(item, kind)]


async def _click(session: ChatSession, button: str) -> None:
    """Answer the last question."""
    question = _all(session, ApprovalItem)[-1]
    await session.interact(Interaction(item_id=question.id, widget_id=button))


async def test_the_work_of_a_subagent_stands_under_its_name() -> None:
    """Every kind of item says which sub-agent it comes from."""
    steps = [think("Hm."), call_tool("search", {"q": "a"}, result=[1]), say("Found.")]
    session = ChatSession(
        ScriptedAgent(
            [[delegate("Research", steps, description="Reads"), say("Done.")]]
        )
    )
    await session.send("Go")
    assert _tree(session) == [
        "Go",
        ("Research", "done", ["Hm.", "search: done", "Found."]),
        "Done.",
    ]
    assert _all(session, SubagentItem)[0].description == "Reads"


async def test_two_subagents_at_once_stay_apart() -> None:
    """Their events may alternate, also in what they think."""
    session = ChatSession(
        ScriptedAgent(
            [
                _events(
                    SubagentStartedEvent(subagent_run_id="a", name="A"),
                    SubagentStartedEvent(subagent_run_id="b", name="B"),
                    ReasoningStartEvent(message_id="ta", subagent_run_id="a"),
                    ReasoningStartEvent(message_id="tb", subagent_run_id="b"),
                    ReasoningMessageStartEvent(
                        message_id="ma", role="reasoning", subagent_run_id="a"
                    ),
                    ReasoningMessageStartEvent(
                        message_id="mb", role="reasoning", subagent_run_id="b"
                    ),
                    ReasoningMessageContentEvent(message_id="mb", delta="b thinks"),
                    ReasoningMessageContentEvent(message_id="ma", delta="a thinks"),
                    ReasoningMessageEndEvent(message_id="ma"),
                    ReasoningMessageEndEvent(message_id="mb"),
                    ReasoningEndEvent(message_id="ta"),
                    ReasoningEndEvent(message_id="tb"),
                    TextMessageStartEvent(
                        message_id="xa", role="assistant", subagent_run_id="a"
                    ),
                    TextMessageStartEvent(
                        message_id="xb", role="assistant", subagent_run_id="b"
                    ),
                    TextMessageContentEvent(message_id="xa", delta="1"),
                    TextMessageContentEvent(message_id="xb", delta="2"),
                    TextMessageContentEvent(message_id="xa", delta="3"),
                    TextMessageEndEvent(message_id="xa"),
                    TextMessageEndEvent(message_id="xb"),
                    SubagentFinishedEvent(subagent_run_id="b"),
                    SubagentFinishedEvent(subagent_run_id="a"),
                )
            ]
        )
    )
    await session.send("Go")
    assert _tree(session) == [
        "Go",
        ("A", "done", ["a thinks", "13"]),
        ("B", "done", ["b thinks", "2"]),
    ]


async def test_a_subagent_that_was_never_announced() -> None:
    """AG-UI allows it, and a name that comes later is taken."""
    session = ChatSession(
        ScriptedAgent(
            [
                _events(*_text("m", "Hello", "x")),
                _events(
                    *_text("n", "Again", "x"),
                    SubagentStartedEvent(subagent_run_id="y", name="Y"),
                    ActivitySnapshotEvent(
                        message_id="z",
                        activity_type="PLAN",
                        content={},
                        subagent_run_id="y",
                    ),
                    SubagentFinishedEvent(subagent_run_id="y"),
                ),
            ]
        )
    )
    await session.send("Go")
    assert _tree(session)[1:] == [("", "done", ["Hello"])]
    assert session.labels.subagent_line(_all(session, SubagentItem)[0]) == (
        "Sub-agent: done"
    )
    await session.send("Go on")
    assert _tree(session)[1] == ("", "done", ["Hello", "Again"])
    assert _all(session, ActivityItem)[0].subagent == "subagent-y"


async def test_a_call_has_the_owner_of_its_message() -> None:
    """A call without an owner of its own belongs to that of the message it stands in."""
    session = ChatSession(
        ScriptedAgent(
            [
                _events(
                    SubagentStartedEvent(subagent_run_id="a", name="A"),
                    *_text("m", "I look.", "a"),
                    ToolCallStartEvent(
                        tool_call_id="c", tool_call_name="look", parent_message_id="m"
                    ),
                    ToolCallEndEvent(tool_call_id="c"),
                    SubagentFinishedEvent(subagent_run_id="a"),
                )
            ]
        )
    )
    await session.send("Go")
    assert _all(session, ToolItem)[0].subagent == "subagent-a"


async def test_a_deep_chain_is_shown_four_levels_deep() -> None:
    """A deeper one stands beside the fourth, so that a window has room for it."""
    step = say("Bottom")
    for number in range(30, 0, -1):
        step = delegate(str(number), step)
    session = ChatSession(ScriptedAgent([step]))
    await session.send("Go")
    items = {item.id: item for item in session.items}
    depths = []
    for item in _all(session, SubagentItem):
        depth, owner = 1, item.subagent
        while owner:
            depth, owner = depth + 1, items[owner].subagent
        depths.append(depth)
    assert depths == [1, 2, 3] + [4] * 27
    assert _all(session, MessageItem)[-1].subagent == _all(session, SubagentItem)[-1].id


async def test_the_words_of_an_agent_are_one_short_line() -> None:
    """A name can hold anything, and must not fill the window."""
    session = ChatSession(
        ScriptedAgent(
            [delegate(HOSTILE + "x" * 500, say("Hi"), description="d\n" * 99)]
        )
    )
    await session.send("Go")
    item = _all(session, SubagentItem)[0]
    assert "\n" not in item.name + item.description
    assert len(item.name) == len(item.description) == 80
    assert session.labels.subagent_line(item) == f"{item.name}: done"


@pytest.mark.parametrize(
    ("name", "line"),
    [
        ("Research", "Research: done"),
        ("Model Reader", "Model Reader: done"),
        ("ask_expert", "Ask expert: done"),
        ("billing", "Accounts: done"),
        ("", "Sub-agent: done"),
        ("{name}", "{name}: done"),
    ],
)
def test_the_line_of_a_subagent(name: str, line: str) -> None:
    """The name of a function becomes words, as with a tool."""
    labels = Labels(tools={"billing": "Accounts"})
    assert labels.subagent_line(SubagentItem(id="a", name=name, status="done")) == line


async def test_a_subagent_that_fails() -> None:
    """Its open call fails with it, and the agent goes on."""
    steps = [
        _events(
            ToolCallStartEvent(tool_call_id="c", tool_call_name="search"),
            ToolCallEndEvent(tool_call_id="c"),
        )
    ]
    session = ChatSession(
        ScriptedAgent([[delegate("Research", steps, error="No key")], say("Sorry.")])
    )
    await session.send("Go")
    assert _tree(session)[1:] == [("Research", "failed", ["search: failed"]), "Sorry."]
    assert _all(session, SubagentItem)[0].text == "No key"


async def test_a_run_that_breaks_ends_its_subagents() -> None:
    """Nothing seems to go on, and a second try starts without the empty ones."""
    session = ChatSession(
        ScriptedAgent(
            [
                [
                    _events(SubagentStartedEvent(subagent_run_id="a", name="A")),
                    _events(SubagentStartedEvent(subagent_run_id="b", name="B")),
                    _events(*_text("m", "Half", "b")),
                    fail("Broken"),
                ],
                say("Whole"),
            ]
        )
    )
    await session.send("Go")
    assert [item.status for item in _all(session, SubagentItem)] == ["failed"] * 2
    await session.retry()
    assert _tree(session) == ["Go", "Whole"]


async def test_a_subagent_waits_for_an_approval_and_goes_on() -> None:
    """It waits with those around it, and goes on under the same name."""

    def work(*steps: Step) -> Step:
        inner = delegate("Refunds", list(steps), subagent_id="inner")
        return delegate("Orders", inner, subagent_id="outer")

    session = ChatSession(
        ScriptedAgent(
            [
                work(ask_approval("refund")),
                [work(finish_tool("Paid"), say("Refunded.")), say("Done.")],
            ]
        )
    )
    await session.send("Go")
    waiting = ["refund: waiting", "refund: open"]
    assert _tree(session)[1:] == [
        ("Orders", "waiting", [("Refunds", "waiting", waiting)])
    ]
    await _click(session, "approve")
    done = ["refund: done", "refund: approved", "Refunded."]
    assert _tree(session)[1:] == [
        ("Orders", "done", [("Refunds", "done", done)]),
        "Done.",
    ]


@pytest.mark.parametrize("button", ["approve", "deny"])
async def test_a_question_that_the_subagent_does_not_come_back_to(button: str) -> None:
    """The agent may answer itself, and nobody waits any more."""
    session = ChatSession(
        ScriptedAgent([delegate("Orders", ask_approval("refund")), say("Fine.")])
    )
    await session.send("Go")
    await _click(session, button)
    assert _all(session, SubagentItem)[0].status == "done"


async def test_a_question_with_an_owner_that_did_not_wait() -> None:
    """The interrupt alone names the sub-agent."""
    question = Interrupt(
        id="i", reason="input_required", message="Which?", subagent_run_id="x"
    )
    session = ChatSession(ScriptedAgent([_events(question), say("Fine.")]))
    await session.send("Go")
    assert _tree(session)[1:] == [("", "waiting", [": open"])]


async def test_a_front_end_tool_of_a_subagent() -> None:
    """The question about it stands in the group too."""

    @frontend_tool(approval=True)
    def print_label() -> str:
        """Print a label."""
        return "printed"

    session = ChatSession(
        ScriptedAgent([delegate("Desk", call_frontend_tool("print_label")), say("Ok")]),
        tools=[print_label],
    )
    await session.send("Go")
    assert _all(session, ApprovalItem)[0].subagent == _all(session, SubagentItem)[0].id
    assert _all(session, SubagentItem)[0].status == "waiting"
    await _click(session, "approve")
    assert _all(session, SubagentItem)[0].status == "done"


async def test_the_text_of_a_subagent_is_not_the_answer() -> None:
    """Nobody can rate it, and its task is not a message of the user."""
    task = _events(
        SubagentStartedEvent(subagent_run_id="a", name="A"),
        TextMessageStartEvent(message_id="t", role="user", subagent_run_id="a"),
        TextMessageContentEvent(message_id="t", delta="Your task"),
        TextMessageEndEvent(message_id="t"),
        *_text("m", "My part", "a"),
        SubagentFinishedEvent(subagent_run_id="a"),
    )
    session = ChatSession(ScriptedAgent([[task, say("All")], say("New")]))
    await session.send("Go")
    items = {item.text: item for item in _all(session, MessageItem)}
    assert [text for text in items if session.can_act_on(items[text])] == ["All"]
    assert [text for text in items if session.can_edit(items[text])] == ["Go"]
    with pytest.raises(ValueError, match="no message of the user"):
        await session.edit("t", "Another task")
    await session.regenerate()
    assert _tree(session) == ["Go", "New"]


async def test_calls_in_a_row_are_grouped_for_each_agent() -> None:
    """Two sub-agents that call tools in turn have a group each."""

    def call(number: str, owner: str) -> list[BaseEvent]:
        return [
            ToolCallStartEvent(
                tool_call_id=number, tool_call_name="look", subagent_run_id=owner
            ),
            ToolCallEndEvent(tool_call_id=number),
        ]

    session = ChatSession(
        ScriptedAgent(
            [
                _events(
                    *call("1", "a"), *call("2", "b"), *call("3", "a"), *call("4", "b")
                )
            ]
        )
    )
    await session.send("Go")
    groups = [[item.id for item in group.items] for group in session.tool_groups()]
    assert groups == [["1", "3"], ["2", "4"]]


async def test_messages_that_the_agent_restates() -> None:
    """A snapshot names the owners too."""
    session = ChatSession(
        ScriptedAgent(
            [
                _events(
                    MessagesSnapshotEvent(
                        messages=[
                            UserMessage(id="u", content="Go"),
                            AssistantMessage(
                                id="m", content="Part", subagent_run_id="a"
                            ),
                            AssistantMessage(id="n", content="All"),
                        ]
                    )
                )
            ]
        )
    )
    await session.send("Go")
    assert _tree(session) == ["Go", ("", "done", ["Part"]), "All"]


async def test_a_group_comes_before_its_items(tmp_path: Path) -> None:
    """A channel can put each item into a group that it has, also after a restart."""
    seen: list[str] = []

    class Listener:
        async def item_added(self, item: Item) -> None:
            assert not item.subagent or item.subagent in seen
            seen.append(item.id)

        def __getattr__(self, name: str) -> Callable[..., Any]:
            async def nothing(*_: Any) -> None:
                return

            return nothing

    store = ConversationStore(tmp_path / "chats.db")
    script = [[delegate("A", [think("Hm"), delegate("B", say("b")), say("a")])]]
    session = ChatSession(ScriptedAgent(script), conversations=store)
    session.add_listener(Listener())  # type: ignore[arg-type]
    await session.send("Go")
    again = ChatSession(ScriptedAgent([]), conversations=store)
    seen.clear()
    again.add_listener(Listener())  # type: ignore[arg-type]
    await again.open(session.thread_id)
    assert _tree(again) == _tree(session)
    assert _tree(again)[1] == ("A", "done", ["Hm", ("B", "done", ["b"]), "a"])


async def test_a_waiting_subagent_goes_on_after_a_restart(tmp_path: Path) -> None:
    """The same id leads to the same item."""
    store = ConversationStore(tmp_path / "chats.db")
    asks = delegate("Orders", ask_approval("refund"), subagent_id="o")
    first = ChatSession(ScriptedAgent([asks]), conversations=store)
    await first.send("Go")
    assert _all(first, SubagentItem)[0].status == "waiting"
    goes_on = delegate("Orders", [finish_tool("Paid"), say("Paid.")], subagent_id="o")
    second = ChatSession(ScriptedAgent([goes_on]), conversations=store)
    await second.open(first.thread_id)
    await _click(second, "approve")
    assert _tree(second)[1:] == [
        ("Orders", "done", ["refund: done", "refund: approved", "Paid."])
    ]


async def test_a_run_that_the_user_stops(tmp_path: Path) -> None:
    """A sub-agent that did not come to its end has failed."""

    class Slow(ScriptedAgent):
        async def run(self, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
            async for event in super().run(run_input):
                yield event
                if isinstance(event, TextMessageEndEvent):
                    reached.set()
                    await asyncio.sleep(60)

    reached = asyncio.Event()
    store = ConversationStore(tmp_path / "chats.db")
    session = ChatSession(
        Slow([delegate("A", say("a"))]), conversations=store, user="ann"
    )
    run = asyncio.create_task(session.send("Go"))
    await reached.wait()
    assert _tree(session)[1:] == [("A", "running", ["a"])]
    await session.stop()
    await run
    assert _tree(session)[1] == ("A", "failed", ["a"])
