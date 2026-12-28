"""Tests of a message that the user changes, and of one that waits for the end of a run."""

import asyncio
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import ImageInputContent, InputContentUrlSource, TextInputContent

from ag_ui_kit import (
    Card,
    ChatBusyError,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    Interaction,
    ScriptedAgent,
    Text,
)
from ag_ui_kit.client.items import ApprovalItem
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_tool,
    fail,
    finish_tool,
    say,
    set_state,
)


def _asked(session: ChatSession) -> list[Any]:
    """Return what the user said, as the agent gets it."""
    return [m.content for m in session.messages if m.role == "user"]


def _texts(session: ChatSession) -> list[str]:
    """Return the text of each item that has one."""
    return [item.text for item in session.items if getattr(item, "text", "")]  # type: ignore[attr-defined]


async def _started(agent: ScriptedAgent, runs: int = 1) -> None:
    """Wait until the agent has a number of runs."""
    while len(agent.inputs) < runs:
        await asyncio.sleep(0.001)


async def test_a_changed_message_runs_again() -> None:
    """What followed it is gone, and the message keeps its id. The state stays."""
    cards = ComponentRegistry()
    cards.state("/n")(lambda n: Card(widgets=[Text(text=str(n))]))
    script: list[Any] = [
        [call_tool("count", result=1), set_state({"n": 1}), say("One.")],
        say("Two."),
        say("Three."),
    ]
    agent = ScriptedAgent(script)
    session = ChatSession(agent, cards=cards)
    await session.send("First")
    await session.send("Second")
    first = session.messages[0].id
    assert [session.can_edit(item) for item in session.items].count(True) == 2
    await session.edit(first, "Changed")
    assert _asked(session) == ["Changed"]
    assert [item.kind for item in session.items] == ["state", "message", "message"]
    assert _texts(session) == ["Changed", "Three."]
    (sent,) = agent.inputs[2].messages
    assert (sent.id, sent.content) == (first, "Changed")
    assert agent.inputs[2].state == {"n": 1}


async def test_a_changed_message_keeps_its_picture() -> None:
    """Only the text is new."""
    agent = ScriptedAgent([say("A cat."), say("A dog.")])
    session = ChatSession(agent)
    await session.send("What is it?")
    picture = ImageInputContent(
        source=InputContentUrlSource(value="https://example.com/cat.png")
    )
    session.messages[0].content = [TextInputContent(text="What is it?"), picture]
    await session.edit(session.messages[0].id, "Look again")
    assert agent.inputs[1].messages[0].content == [
        TextInputContent(text="Look again"),
        picture,
    ]


async def test_what_cannot_be_changed() -> None:
    """An answer, an unknown message, and any message while a question is open."""
    agent = ScriptedAgent([say("One."), ask_approval("refund")])
    session = ChatSession(agent)
    await session.send("First")
    question, answer = session.messages
    for message_id in (answer.id, "no-such-id"):
        with pytest.raises(ValueError, match="no message of the user"):
            await session.edit(message_id, "x")
    await session.edit(question.id, "  \n")
    assert _texts(session) == ["First", "One."]
    await session.send("Refund")
    assert not any(session.can_edit(item) for item in session.items)
    with pytest.raises(ChatBusyError):
        await session.edit(question.id, "x")


async def test_messages_wait_for_the_end_of_a_run() -> None:
    """They go out one after the other, and the chat is not idle in between."""
    agent = ScriptedAgent([say("Yes " * 5)], repeat=True, delay=0.002)
    session = ChatSession(agent)
    statuses: list[str] = []

    class Listener:
        def __getattr__(self, name: str) -> Any:
            async def take(*arguments: Any) -> None:
                if name == "status_changed":
                    statuses.append(arguments[0])

            return take

    await session.start()
    session.add_listener(Listener())
    run = asyncio.create_task(session.send("One"))
    await _started(agent)
    for text in ("Two", "Three", "Four", " "):
        await session.send_later(text)
    two, three, four = session.waiting
    assert (two.text, three.text, four.text) == ("Two", "Three", "Four")
    assert (await session.take_back(two.id)).text == "Two"
    assert (await session.take_back(four.id)).text == "Four"
    with pytest.raises(ValueError, match="does not wait"):
        await session.take_back(two.id)
    await session.send_later("Two!")
    with pytest.raises(ChatBusyError):
        await session.send("Not later")
    await run
    assert _asked(session) == ["One", "Three", "Two!"]
    assert (session.waiting, session.status) == ([], "idle")
    assert set(statuses[:-1]) == {"running"}
    assert statuses[-1] == "idle"
    with pytest.raises(ValueError, match="does not wait"):
        await session.take_back(three.id)
    # Without a run it goes out at once
    await session.send_later("Five")
    assert _asked(session)[-1] == "Five"


async def test_the_last_waiting_message_is_taken_back() -> None:
    """The chat is idle after the run."""
    agent = ScriptedAgent([say("Yes " * 5)], delay=0.002)
    session = ChatSession(agent)
    run = asyncio.create_task(session.send("One"))
    await _started(agent)
    await session.send_later("Two")
    await session.take_back(session.waiting[0].id)
    await run
    assert (session.status, _asked(session)) == ("idle", ["One"])


@pytest.mark.parametrize("ends", ["fails", "is stopped"])
async def test_a_waiting_message_stays_after_a_broken_run(ends: str) -> None:
    """The user decides what becomes of it."""
    script = [say("Yes " * 5), *([fail("down")] if ends == "fails" else [])]
    agent = ScriptedAgent([script], delay=0.002)
    session = ChatSession(agent)
    run = asyncio.create_task(session.send("One"))
    await _started(agent)
    await session.send_later("Two")
    await session.send_later("Three")
    if ends == "is stopped":
        await session.stop()
    await run
    assert (session.status, _asked(session)) == ("idle", ["One"])
    assert session.take_waiting().text == "Two\n\nThree"
    assert session.waiting == []


async def test_a_waiting_message_waits_for_an_open_question() -> None:
    """It goes out after the answer to the question."""
    agent = ScriptedAgent(
        [ask_approval("refund"), [finish_tool("ok"), say("Done.")], say("Bye.")],
        delay=0.002,
    )
    session = ChatSession(agent)
    run = asyncio.create_task(session.send("Refund"))
    await _started(agent)
    await session.send_later("Thanks")
    await run
    assert (session.status, len(session.waiting)) == ("waiting", 1)
    (question,) = [i for i in session.items if isinstance(i, ApprovalItem)]
    await session.interact(Interaction(item_id=question.id, widget_id="approve"))
    assert _texts(session)[-3:] == ["Done.", "Thanks", "Bye."]


async def test_a_waiting_message_and_a_front_end_error() -> None:
    """A listener that fails to draw the message does not lose it: it is in the chat."""
    agent = ScriptedAgent([say("Yes.")], repeat=True, delay=0.002)
    session = ChatSession(agent)

    class Broken:
        def __getattr__(self, name: str) -> Any:
            async def take(*arguments: Any) -> None:
                if name == "item_added" and arguments[0].text == "Two":
                    raise RuntimeError("cannot draw it")

            return take

    session.add_listener(Broken())
    run = asyncio.create_task(session.send("One"))
    await _started(agent)
    await session.send_later("Two")
    with pytest.raises(RuntimeError, match="cannot draw it"):
        await run
    assert session.status == "idle"
    assert not session.waiting
    assert [m.content for m in session.messages] == ["One", "Yes.", "Two"]


async def test_a_changed_message_is_saved(tmp_path: Path) -> None:
    """The file holds the conversation as it is after the change."""
    store = ConversationStore(tmp_path / "chats.db")
    agent = ScriptedAgent([say("Yes.")], repeat=True)
    session = ChatSession(agent, conversations=store)
    await session.send("One")
    await session.send("Two")
    await session.edit(session.messages[0].id, "Changed")
    again = ChatSession(agent, conversations=store)
    await again.open(session.thread_id)
    assert _asked(again) == ["Changed"]
    assert len(store.list_conversations()) == 1
