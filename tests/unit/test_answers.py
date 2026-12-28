"""Tests of what the user can do with an answer, of errors, reasoning and tool groups."""

import asyncio
import re
from typing import Any

import pytest
from ag_ui.core import (
    ReasoningEndEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    RunAgentInput,
)

from ag_ui_kit import (
    Card,
    ChatBusyError,
    ChatSession,
    ComponentRegistry,
    Interaction,
    Labels,
    ScriptedAgent,
    Text,
    frontend_tool,
)
from ag_ui_kit.client.items import (
    ApprovalItem,
    MessageItem,
    NoticeItem,
    ReasoningItem,
)
from ag_ui_kit.client.labels import fill
from ag_ui_kit.client.scripted import (
    Step,
    ask_approval,
    call_frontend_tool,
    call_tool,
    fail,
    finish_tool,
    say,
    set_state,
    think,
)


def _shown(session: ChatSession) -> list[tuple[str, str]]:
    """Return the kind and the text of each item."""
    return [(item.kind, getattr(item, "text", "")) for item in session.items]


def _roles(run_input: RunAgentInput) -> list[str]:
    """Return the role of each message that the agent received."""
    return [message.role for message in run_input.messages]


async def _approve(session: ChatSession) -> None:
    """Approve the open question."""
    question = next(i for i in session.items if isinstance(i, ApprovalItem))
    await session.interact(Interaction(item_id=question.id, widget_id="approve"))


async def test_the_last_answer_is_asked_for_again() -> None:
    """The old answer and its calls go, and the agent gets the same question."""
    agent = ScriptedAgent(
        [[call_tool("list_orders", result=[]), say("One.")], say("Two.")]
    )
    session = ChatSession(agent)
    await session.send("How many?")
    await session.regenerate()
    assert _shown(session) == [("message", "How many?"), ("message", "Two.")]
    assert _roles(agent.inputs[1]) == ["user"]


async def test_an_earlier_answer_takes_what_followed_with_it() -> None:
    """The messages after the chosen answer go too, and the shared state stays."""
    cards = ComponentRegistry()
    cards.state("/orders")(lambda orders: Card(widgets=[Text(text=str(orders))]))
    agent = ScriptedAgent(
        [[set_state({"orders": 1}), say("One.")], say("Two."), say("Again.")]
    )
    session = ChatSession(agent, cards=cards)
    await session.send("First")
    first = next(i for i in session.items if getattr(i, "text", "") == "One.")
    await session.send("Second")
    await session.regenerate(first.id)
    texts = [text for kind, text in _shown(session) if kind == "message"]
    assert texts == ["First", "Again."]
    assert [item.kind for item in session.items].count("state") == 1
    assert session.state == {"orders": 1}


async def test_an_answer_that_cannot_be_asked_for_again() -> None:
    """There must be a question, and no run may go on."""
    session = ChatSession(ScriptedAgent([ask_approval("cancel_order")]))
    with pytest.raises(ValueError, match="no message of the user"):
        await session.regenerate()
    with pytest.raises(ValueError, match="no message has the id"):
        await session.regenerate("gone")
    await session.send("Cancel")
    with pytest.raises(ChatBusyError, match="waits for an answer"):
        await session.regenerate()


async def test_a_rating_reaches_the_application() -> None:
    """The item keeps the rating, and the function gets the item and the session."""
    ratings: list[tuple[str, str | None]] = []

    async def rated(item: MessageItem, _: ChatSession) -> None:
        ratings.append((item.text, item.rating))

    session = ChatSession(ScriptedAgent([say("One.")]), on_rating=rated)
    await session.send("Hi")
    question, answer = session.items
    await session.rate(answer.id, "up")
    await session.rate(answer.id, None)
    assert ratings == [("One.", "up"), ("One.", None)]
    with pytest.raises(ValueError, match="no answer has the id"):
        await session.rate(question.id, "up")


async def test_an_action_of_the_application_gets_the_answer() -> None:
    """An action is found by its label."""
    kept: list[str] = []
    session = ChatSession(
        ScriptedAgent([say("One.")]),
        message_actions={"Keep": lambda item, _: kept.append(item.text)},
    )
    await session.send("Hi")
    question, answer = session.items
    assert session.can_act_on(answer)
    assert not session.can_act_on(question)
    await session.run_message_action("Keep", answer.id)
    assert kept == ["One."]
    with pytest.raises(ValueError, match="'Share'"):
        await session.run_message_action("Share", answer.id)


async def test_a_broken_run_starts_again_where_it_broke() -> None:
    """A tool with a result is not called twice, and half an answer goes."""
    errors: list[str] = []
    agent = ScriptedAgent(
        [
            [call_tool("list_orders", result=[1]), say("One or"), fail("no model")],
            say("One order."),
        ]
    )
    session = ChatSession(agent, on_error=lambda error: errors.append(str(error)))
    await session.send("How many?")
    notice = session.items[-1]
    assert isinstance(notice, NoticeItem)
    assert notice.retry
    await session.retry()
    assert [kind for kind, _ in _shown(session)] == ["message", "tool", "message"]
    assert _shown(session)[-1] == ("message", "One order.")
    assert _roles(agent.inputs[1]) == ["user", "assistant", "tool"]
    assert errors == ["no model"]


async def test_only_a_broken_run_starts_again() -> None:
    """A good answer is safe, and the next message ends the offer."""
    session = ChatSession(ScriptedAgent([say("One."), fail("no model"), say("Two.")]))
    await session.send("Hi")
    with pytest.raises(ValueError, match="did not end with an error"):
        await session.retry()
    await session.send("And?")
    await session.send("Go on")
    assert not any(getattr(item, "retry", False) for item in session.items)


async def test_a_retry_sends_an_approval_that_the_agent_did_not_take() -> None:
    """The user is not asked twice."""
    agent = ScriptedAgent(
        [
            ask_approval("cancel_order"),
            fail("no model"),
            [finish_tool("cancelled"), say("Done.")],
        ]
    )
    session = ChatSession(agent)
    await session.send("Cancel")
    await _approve(session)
    await session.retry()
    assert agent.inputs[2].resume == agent.inputs[1].resume
    assert _shown(session)[-1] == ("message", "Done.")


async def test_a_retry_does_not_repeat_an_approval_that_was_used() -> None:
    """The tool ran already, so its approval must not run it a second time."""
    agent = ScriptedAgent(
        [
            ask_approval("cancel_order"),
            [finish_tool("cancelled"), fail("no model")],
            say("Done."),
        ]
    )
    session = ChatSession(agent)
    await session.send("Cancel")
    await _approve(session)
    await session.retry()
    assert agent.inputs[1].resume
    assert not agent.inputs[2].resume
    assert _roles(agent.inputs[2]) == ["user", "assistant", "tool"]


async def test_errors_of_the_application_are_reported() -> None:
    """A front-end tool and a card report theirs, and a failing report ends nothing."""
    errors: list[Exception] = []

    def report(error: Exception) -> None:
        errors.append(error)
        raise RuntimeError("the report failed")

    @frontend_tool
    def open_map() -> None:
        """Open the map."""
        raise LookupError("no map")

    cards = ComponentRegistry()

    @cards.tool("list_orders")
    def orders(_: Any) -> Card:
        raise KeyError("id")

    agent = ScriptedAgent(
        [
            [call_tool("list_orders", result=[]), call_frontend_tool("open_map")],
            say("Sorry."),
        ]
    )
    session = ChatSession(agent, tools=[open_map], cards=cards, on_error=report)
    await session.send("Hi")
    assert [type(error) for error in errors] == [KeyError, LookupError]
    assert _shown(session)[-1] == ("message", "Sorry.")


async def test_reasoning_is_one_item_with_its_time() -> None:
    """The thoughts stand before the answer and go back to the agent."""
    agent = ScriptedAgent([[think("Count them."), say("Two.")], say("Bye.")])
    session = ChatSession(agent)
    await session.send("How many?")
    thought = session.items[1]
    assert isinstance(thought, ReasoningItem)
    assert (thought.text, thought.done) == ("Count them.", True)
    assert 0 <= thought.seconds < 1
    await session.send("Thanks")
    assert _roles(agent.inputs[1]) == ["user", "reasoning", "assistant", "user"]


async def test_reasoning_without_a_text() -> None:
    """An agent that hides its thoughts still says that it thinks."""
    session = ChatSession(ScriptedAgent([[think(), say("Two.")]]))
    await session.send("How many?")
    assert _shown(session)[1:] == [("reasoning", ""), ("message", "Two.")]


def _messages(*texts: str) -> list[Any]:
    """Return the events of reasoning messages, without a span around them."""
    events: list[Any] = []
    for number, text in enumerate(texts):
        message_id = f"m{number}"
        events += [
            ReasoningMessageStartEvent(message_id=message_id, role="reasoning"),
            ReasoningMessageContentEvent(message_id=message_id, delta=text),
            ReasoningMessageEndEvent(message_id=message_id),
        ]
    return events


async def test_a_span_with_two_messages_is_one_item() -> None:
    """The messages are paragraphs, and the time ends with the span."""
    span = Step(
        lambda _: [
            ReasoningStartEvent(message_id="span"),
            *_messages("First.", "Then."),
            ReasoningEndEvent(message_id="span"),
        ]
    )
    session = ChatSession(ScriptedAgent([[span, say("Two.")]]))
    await session.send("How many?")
    assert _shown(session)[1:] == [
        ("reasoning", "First.\n\nThen."),
        ("message", "Two."),
    ]


async def test_reasoning_messages_without_a_span() -> None:
    """Each one is an item, which ends with its message."""
    session = ChatSession(ScriptedAgent([Step(lambda _: _messages("One.", "Two."))]))
    await session.send("How many?")
    thoughts = [i for i in session.items if isinstance(i, ReasoningItem)]
    assert [(i.text, i.done) for i in thoughts] == [("One.", True), ("Two.", True)]


async def test_reasoning_ends_when_the_user_stops_it() -> None:
    """Nothing seems to go on after a stop."""
    session = ChatSession(ScriptedAgent([think("a " * 200)], delay=0.01))
    task = asyncio.create_task(session.send("Think"))
    async with asyncio.timeout(5):
        while not any(isinstance(i, ReasoningItem) and i.text for i in session.items):
            await asyncio.sleep(0.01)
    await session.stop()
    await task
    assert all(i.done for i in session.items if isinstance(i, ReasoningItem))


async def test_a_retry_takes_the_thoughts_of_the_broken_run_away() -> None:
    """The second run thinks for itself."""
    agent = ScriptedAgent(
        [[think("Hm."), fail("no model")], [think("Aha."), say("Two.")]]
    )
    session = ChatSession(agent)
    await session.send("How many?")
    await session.retry()
    assert _shown(session)[1:] == [("reasoning", "Aha."), ("message", "Two.")]


async def test_calls_in_a_row_are_a_group() -> None:
    """A card, an approval and a text end a group, and one call is none."""
    cards = ComponentRegistry()
    cards.tool("chart")(lambda _: Card(widgets=[Text(text="A chart")]))
    steps = [
        call_tool("a", result=1),
        call_tool("b", result=1),
        call_tool("chart", result=1),
        call_tool("c", result=1),
        say("Now more."),
        call_tool("d", result=1),
        call_tool("e", result=1),
        call_tool("f", result=1),
        ask_approval("g"),
    ]
    session = ChatSession(ScriptedAgent([steps]), cards=cards)
    await session.send("Go")
    groups = session.tool_groups()
    assert [[i.name for i in g.items] for g in groups] == [["a", "b"], ["d", "e", "f"]]
    labels, group = session.labels, groups[1]
    assert labels.tool_group(group) == "Used 3 tools"
    group.items[0].status = "failed"
    assert labels.tool_group(group) == "Used 3 tools · 1 failed"
    group.items[1].status = "running"
    assert labels.tool_group(group) == "E"


def test_the_time_of_reasoning_in_words() -> None:
    """A moment, or whole seconds."""
    labels = Labels()
    words = [
        labels.reasoning(ReasoningItem(id="1", done=done, seconds=seconds))
        for done, seconds in ((False, 0), (True, 0.4), (True, 1.6), (True, 8.2))
    ]
    assert words == [
        "Thinking",
        "Thought for a moment",
        "Thought for 2 seconds",
        "Thought for 8 seconds",
    ]


async def test_the_texts_of_the_session_can_change() -> None:
    """The texts of approvals and errors come from the labels."""
    labels = Labels(
        approve="Ja",
        deny="Nein",
        denied="Abgelehnt",
        question="{tool} ausführen?",
        busy_waiting="Zuerst antworten.",
        tools={"cancel_order": "Bestellung stornieren"},
    )
    agent = ScriptedAgent([ask_approval("cancel_order"), say("Gut.")])
    session = ChatSession(agent, labels=labels)
    await session.send("Hallo")
    question = next(i for i in session.items if isinstance(i, ApprovalItem))
    texts = str(question.card)
    for text in ("Bestellung stornieren ausführen?", "Ja", "Nein"):
        assert text in texts
    with pytest.raises(ChatBusyError, match=re.escape("Zuerst antworten.")):
        await session.send("Und?")
    await session.interact(Interaction(item_id=question.id, widget_id="deny"))
    assert "Abgelehnt" in str(question.card)


def test_a_wrong_text_is_refused() -> None:
    """The error names the text and what it may hold."""
    with pytest.raises(ValueError, match=re.escape("press_to_stop holds {taste}")):
        Labels(press_to_stop="Mit {taste} anhalten.")
    with pytest.raises(TypeError, match="send is None"):
        Labels(send=None)  # type: ignore[arg-type]
    assert fill("{a} and {b} {", a="1", b="2") == "1 and 2 {"
