"""Tests of what the user does while a small change of the conversation is being saved."""

import asyncio
import threading
from pathlib import Path
from typing import Any

import pytest

from ag_ui_kit import ChatSession, ConversationStore, Interaction, ScriptedAgent
from ag_ui_kit.client.items import ApprovalItem, MessageItem
from ag_ui_kit.client.scripted import ask_approval, finish_tool, say
from ag_ui_kit.client.session import APPROVE


class Gated(ConversationStore):
    """Saves only while the gate is open."""

    def __init__(self, path: Path) -> None:
        """Start with the gate open."""
        super().__init__(path)
        self.gate = threading.Event()
        self.gate.set()
        self.is_saving = threading.Event()

    def save(self, *args: Any, **more: Any) -> Any:
        """Wait for the gate."""
        self.is_saving.set()
        assert self.gate.wait(10)
        return super().save(*args, **more)

    async def close_in(self, task: "asyncio.Task[Any]") -> None:
        """Wait until a task saves, which it cannot finish then."""
        async with asyncio.timeout(5):
            while not self.is_saving.is_set():
                assert not task.done()
                await asyncio.sleep(0.005)


@pytest.fixture
def store(tmp_path: Path) -> Gated:
    """Return an empty store."""
    return Gated(tmp_path / "chats.db")


def _close(store: Gated) -> None:
    store.gate.clear()
    store.is_saving.clear()


def _answer(session: ChatSession) -> MessageItem:
    return next(
        i for i in session.items if isinstance(i, MessageItem) and i.role == "assistant"
    )


async def _asked(store: Gated) -> tuple[ChatSession, ApprovalItem, Interaction]:
    agent = ScriptedAgent([ask_approval("pay"), [finish_tool("paid"), say("Done")]])
    session = ChatSession(agent, conversations=store)
    await session.send("Pay")
    item = next(i for i in session.items if isinstance(i, ApprovalItem))
    return session, item, Interaction(item_id=item.id, widget_id=APPROVE, value=None)


async def test_an_answer_during_a_small_change_is_taken(store: Gated) -> None:
    session, item, click = await _asked(store)
    _close(store)
    change = asyncio.create_task(session.set_state({"a": 1}))
    await store.close_in(change)
    answer = asyncio.create_task(session.interact(click))
    await asyncio.sleep(0.02)
    assert not answer.done()
    store.gate.set()
    async with asyncio.timeout(5):
        await asyncio.gather(change, answer)
    assert item.status != "open"
    assert _answer(session).text == "Done"
    assert session.status == "idle"


async def test_stop_during_a_small_change_ends(store: Gated) -> None:
    session, item, _ = await _asked(store)
    _close(store)
    change = asyncio.create_task(session.set_state({"a": 1}))
    await store.close_in(change)
    stop = asyncio.create_task(session.stop())
    await asyncio.sleep(0.02)
    store.gate.set()
    async with asyncio.timeout(5):
        await asyncio.gather(change, stop)
    assert item.status == "cancelled"


async def test_two_small_changes_at_once_are_both_saved(store: Gated) -> None:
    session = ChatSession(
        ScriptedAgent([say("One")]), conversations=store, on_rating=lambda *_: None
    )
    await session.send("Hi")
    _close(store)
    first = asyncio.create_task(session.rate(_answer(session).id, "up"))
    await store.close_in(first)
    second = asyncio.create_task(session.set_state({"kept": True}))
    await asyncio.sleep(0.02)
    store.gate.set()
    await asyncio.gather(first, second)
    again = ChatSession(ScriptedAgent([]), conversations=store)
    await again.open(session.thread_id)
    assert _answer(again).rating == "up"
    assert again.state == {"kept": True}


async def test_a_change_while_a_run_is_saved_is_kept(store: Gated) -> None:
    session = ChatSession(
        ScriptedAgent([say("One")]), conversations=store, on_rating=lambda *_: None
    )
    run = asyncio.create_task(session.send("Hi"))
    async with asyncio.timeout(5):
        while not session._is_ending:
            _close(store)
            store.gate.set()
            await asyncio.sleep(0)
        _close(store)
    await store.close_in(run)
    change = asyncio.create_task(session.set_state({"kept": True}))
    await asyncio.sleep(0.02)
    store.gate.set()
    await asyncio.gather(run, change)
    again = ChatSession(ScriptedAgent([]), conversations=store)
    await again.open(session.thread_id)
    assert again.state == {"kept": True}


@pytest.mark.parametrize("way", ["send", "send_later", "enter"])
async def test_a_message_during_a_small_change_goes_out(store: Gated, way: str) -> None:
    agent = ScriptedAgent([say("One"), say("Two")])
    session = ChatSession(agent, conversations=store)
    await session.send("Hi")
    _close(store)
    change = asyncio.create_task(session.set_state({"a": 1}))
    await store.close_in(change)
    message = asyncio.create_task(getattr(session, way)("And?"))
    await asyncio.sleep(0.02)
    store.gate.set()
    async with asyncio.timeout(5):
        await asyncio.gather(change, message)
        while session.status != "idle" or len(agent.inputs) < 2:
            await asyncio.sleep(0.005)
    assert session.waiting == []
    assert [i.text for i in session.items if isinstance(i, MessageItem)] == [
        "Hi",
        "One",
        "And?",
        "Two",
    ]
