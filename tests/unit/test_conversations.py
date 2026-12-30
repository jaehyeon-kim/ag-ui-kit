"""Tests of the conversations that a chat keeps in a file."""

import asyncio
import json
import os
import sqlite3
import stat
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import RunAgentInput, RunErrorEvent

from ag_ui_kit import (
    Card,
    ChatBusyError,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    Interaction,
    ScriptedAgent,
    StoreError,
    Text,
    frontend_tool,
)
from ag_ui_kit.client.items import ApprovalItem, NoticeItem, StateItem, ToolItem
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_frontend_tool,
    call_tool,
    fail,
    finish_tool,
    say,
    set_state,
    think,
)
from ag_ui_kit.client.store import short_title

HOSTILE = "<img src=x onerror=alert(1)>'; DROP TABLE conversation; --"


@pytest.fixture
def store(tmp_path: Path) -> ConversationStore:
    """Return an empty store."""
    return ConversationStore(tmp_path / "chats.db")


def _says(text: str) -> ScriptedAgent:
    """Return an agent that gives the same answer to everything."""
    return ScriptedAgent([say(text)], repeat=True)


def _shown(session: ChatSession) -> list[tuple[str, str]]:
    """Return the kind and the text or the status of each item."""
    return [
        (item.kind, getattr(item, "text", "") or getattr(item, "status", ""))
        for item in session.items
    ]


def _question(session: ChatSession) -> ApprovalItem:
    """Return the last question."""
    return [item for item in session.items if isinstance(item, ApprovalItem)][-1]


async def _click(session: ChatSession, button: str) -> None:
    """Answer the last question."""
    question = _question(session)
    await session.interact(Interaction(item_id=question.id, widget_id=button))


class _Listener:
    """Keeps what a channel would show."""

    def __init__(self) -> None:
        """Start with an empty screen."""
        self.items: list[Any] = []
        self.statuses: list[str] = []

    async def item_added(self, item: Any) -> None:
        """Show an item."""
        self.items.append(item)

    async def item_changed(self, item: Any) -> None:
        """Check that the item is on the screen."""
        assert item in self.items

    async def text_added(self, item: Any, delta: str) -> None:
        """Check that the item is on the screen."""
        assert item in self.items

    async def item_removed(self, item: Any) -> None:
        """Take an item away."""
        self.items.remove(item)

    async def status_changed(self, status: str, suggestions: list[str]) -> None:
        """Keep the status."""
        self.statuses.append(status)


async def test_a_conversation_goes_on_after_a_restart(store: ConversationStore) -> None:
    """Its messages, its state and its cards are there, and the agent gets its thread."""
    cards = ComponentRegistry()
    cards.state("/orders")(lambda n: Card(widgets=[Text(text=f"{n} orders")]))
    cards.tool("count")(lambda n: Card(widgets=[Text(text=f"{n} late")]))
    script: list[Any] = [
        [
            think("Hm."),
            call_tool("count", result=2),
            set_state({"orders": 7}),
            say("Two."),
        ],
        say("Both today."),
    ]
    agent = ScriptedAgent(script)
    first = ChatSession(agent, conversations=store, cards=cards)
    await first.send("How many are late?")
    shown, thread = _shown(first), first.thread_id

    again = ConversationStore(store.path)
    second = ChatSession(agent, conversations=again, cards=cards)
    screen = _Listener()
    second.add_listener(screen)
    (entry,) = await second.list_conversations()
    assert (entry.id, entry.title) == (thread, "How many are late?")
    await second.open(entry.id)
    assert _shown(second) == shown
    assert [item.card for item in second.items] == [item.card for item in first.items]
    assert second.messages == first.messages
    assert screen.items == second.items
    await second.send("Since when?")
    assert agent.inputs[1].thread_id == thread
    assert agent.inputs[1].state == {"orders": 7}
    assert [m.role for m in agent.inputs[1].messages if m.role == "user"] == [
        "user"
    ] * 2
    assert len(await second.list_conversations()) == 1


async def test_nothing_is_kept_without_a_store() -> None:
    """The list is empty, and a new conversation starts from the first state."""
    session = ChatSession(
        ScriptedAgent([set_state({"n": 2}), say("Hi.")]), state={"n": 1}
    )
    await session.send("Hello")
    before = session.thread_id
    await session.new()
    assert (session.items, session.messages, session.state) == ([], [], {"n": 1})
    assert session.thread_id != before
    assert await session.list_conversations() == []
    with pytest.raises(StoreError, match="keeps no conversations"):
        await session.open(before)


async def test_new_rename_and_delete(store: ConversationStore) -> None:
    """The list follows, the latest first, and the open conversation can be deleted."""
    session = ChatSession(_says("Yes."), conversations=store)
    screen = _Listener()
    session.add_listener(screen)
    await session.new()
    assert await session.list_conversations() == []
    await session.send("First")
    first = session.thread_id
    await session.new()
    assert (screen.items, screen.statuses[-1]) == ([], "idle")
    await session.send("Second")
    assert [c.title for c in await session.list_conversations()] == ["Second", "First"]
    assert len(await session.list_conversations(limit=1)) == 1

    await session.rename(first, "  Late\norders ")
    with pytest.raises(ValueError, match="needs a title"):
        await session.rename(first, " \n")
    await session.open(first)
    await session.send("More")
    # A save leaves the title that the user gave
    assert [c.title for c in await session.list_conversations()] == [
        "Late orders",
        "Second",
    ]
    await session.delete(first)
    assert (session.items, session.status) == ([], "idle")
    assert [c.title for c in await session.list_conversations()] == ["Second"]


async def test_users_are_kept_apart(store: ConversationStore) -> None:
    """A guessed id opens, renames, deletes and overwrites nothing of another user."""
    ann = ChatSession(_says("Yes."), conversations=store, user="ann")
    await ann.send("Secret")
    bob = ChatSession(_says("Yes."), conversations=store, user="bob")
    assert await bob.list_conversations() == []
    with pytest.raises(StoreError) as guessed:
        await bob.open(ann.thread_id)
    with pytest.raises(StoreError) as missing:
        await bob.open("no-such-id")
    # The message does not tell that the id exists
    assert str(guessed.value).replace(ann.thread_id, "no-such-id") == str(missing.value)
    with pytest.raises(StoreError):
        await bob.rename(ann.thread_id, "Mine")
    await bob.delete(ann.thread_id)
    bob.thread_id = ann.thread_id
    await bob.send("Overwritten?")
    (entry,) = await ann.list_conversations()
    assert entry.title == "Secret"
    await ann.open(entry.id)
    assert _shown(ann)[0] == ("message", "Secret")
    for user in ("", "ANN", "ann ", "a%", "' OR 1=1 --"):
        assert store.list_conversations(user) == []


async def test_a_title_is_data(store: ConversationStore) -> None:
    """Markup and SQL in a message or a title are kept as text."""
    session = ChatSession(_says("Yes."), conversations=store)
    await session.send(HOSTILE)
    assert (await session.list_conversations())[0].title == HOSTILE
    await session.rename(session.thread_id, HOSTILE[::-1])
    assert (await session.list_conversations())[0].title == HOSTILE[::-1]


def test_a_title_is_short() -> None:
    """A long message is cut, on one line, and half of a surrogate pair is replaced."""
    assert short_title("a\n\n b\t c") == "a b c"
    assert len(short_title("word " * 1000)) <= 80
    assert short_title("word " * 1000).endswith("…")
    assert short_title("x\ud800") == "x?"


async def test_a_text_that_no_file_can_hold(store: ConversationStore) -> None:
    """Half of an emoji becomes a sign that a file can hold, and the chat is saved."""
    errors: list[Exception] = []
    session = ChatSession(_says("Yes."), conversations=store, on_error=errors.append)
    await session.send("half \ud800 pair")
    assert not errors
    again = ChatSession(_says("Yes."), conversations=store)
    await again.open(session.thread_id)
    assert _shown(again)[0] == ("message", "half \ufffd pair")


@pytest.mark.parametrize(
    "content", [b"no database at all" * 100, b"SQLite format 3\x00"]
)
def test_a_damaged_file_is_refused(tmp_path: Path, content: bytes) -> None:
    """The error names the file, and the file stays as it is."""
    path = tmp_path / "chats.db"
    path.write_bytes(content)
    with pytest.raises(StoreError, match=r"chats\.db"):
        ConversationStore(path)
    assert path.read_bytes() == content


def test_a_file_that_cannot_be_opened(tmp_path: Path) -> None:
    """A folder that does not exist and a folder in place of the file are named."""
    for path in (tmp_path / "none" / "chats.db", tmp_path):
        with pytest.raises(StoreError, match="cannot open"):
            ConversationStore(path)


def test_the_file_of_another_program_is_refused(tmp_path: Path) -> None:
    """Its tables stay as they are, and so does a file of a newer version."""
    path = tmp_path / "other.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE conversation (id)")
    with pytest.raises(StoreError, match="another program"):
        ConversationStore(path)
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 99")
    with pytest.raises(StoreError, match="newer version"):
        ConversationStore(path)


@pytest.mark.skipif(os.name == "nt", reason="a file has the rights of its folder")
def test_only_the_owner_reads_the_file(store: ConversationStore) -> None:
    """Other users of the computer cannot open it."""
    assert stat.S_IMODE(store.path.stat().st_mode) == 0o600


@pytest.mark.parametrize(
    "content",
    [
        "",
        "[]",
        "null",
        '{"state": 1, "messages": 1}',
        '{"state": 1, "messages": [{"role": "king"}]}',
        '{"state": 1, "items": [{}]}',
        '{"state": 1, "items": [{"kind": "message"}]}',
        '{"state": 1, "items": 3}',
        '{"state": 1, "interrupts": []}',
        '{"state": 1, "calls": 1}',
        '{"calls": []}',
        "[" * 100_000,
    ],
)
async def test_a_damaged_conversation(store: ConversationStore, content: str) -> None:
    """It is named, and the chat that is open stays."""
    session = ChatSession(_says("Yes."), conversations=store)
    await session.send("Hi")
    assert store.save("", "broken", content, revision=0, title="Broken")
    with pytest.raises(StoreError, match="cannot be read"):
        await session.open("broken")
    assert (len(session.items), session.status) == (2, "idle")


async def test_a_locked_file(
    store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The chat goes on, says once that it is not saved, and saves all of it later."""
    monkeypatch.setattr("ag_ui_kit.client.store.STORE_TIMEOUT", 0.01)
    session = ChatSession(_says("Yes."), conversations=store)
    await session.send("One")
    other = sqlite3.connect(store.path, isolation_level=None)
    other.execute("BEGIN EXCLUSIVE")
    await session.send("Two")
    await session.send("Three")
    notices = [i.text for i in session.items if isinstance(i, NoticeItem)]
    assert len(notices) == 1
    assert "locked" in notices[0]
    with pytest.raises(StoreError, match="locked"):
        await session.list_conversations()
    other.execute("COMMIT")
    other.close()
    await session.send("Four")
    again = ChatSession(_says("Yes."), conversations=store)
    await again.open(session.thread_id)
    asked = [m.content for m in again.messages if m.role == "user"]
    assert asked == ["One", "Two", "Three", "Four"]


async def test_two_windows_take_turns(store: ConversationStore) -> None:
    """The second one reads the messages of the first before it sends."""
    agent = _says("Yes.")
    one = ChatSession(agent, conversations=store)
    await one.send("One")
    two = ChatSession(agent, conversations=store)
    await two.open(one.thread_id)
    await one.send("Two")
    await two.send("Three")
    asked = [m.content for m in two.messages if m.role == "user"]
    assert asked == ["One", "Two", "Three"]
    assert len(await one.list_conversations()) == 1


async def test_a_run_keeps_the_other_window_out(store: ConversationStore) -> None:
    """Two runs of one thread at once would confuse the agent and lose messages."""
    one = ChatSession(
        ScriptedAgent([say("Yes " * 50)], delay=0.002), conversations=store
    )
    two = ChatSession(_says("No."), conversations=store)
    run = asyncio.create_task(one.send("One"))
    async with asyncio.timeout(10):
        while not store.list_conversations():
            await asyncio.sleep(0.001)
    await two.open(one.thread_id)
    assert "another window" in _shown(two)[-1][1]
    with pytest.raises(ChatBusyError, match="another window"):
        await two.send("Two")
    # What the user typed is still there, for the message box
    with pytest.raises(ChatBusyError, match="another window"):
        await two.send_later("Two")
    assert (two.status, two.take_waiting().text) == ("idle", "Two")
    with pytest.raises(ChatBusyError, match="another window"):
        await two.delete(one.thread_id)
    for busy in (one.new(), one.open(one.thread_id), one.delete(one.thread_id)):
        with pytest.raises(ChatBusyError, match="still answering"):
            await busy
    assert two.status == "idle"
    await run
    await two.send("Two")
    assert [m.role for m in two.messages] == ["user", "assistant"] * 2


async def test_two_programs_lose_nothing(store: ConversationStore) -> None:
    """The one that saves last goes on with a copy."""
    one = ChatSession(_says("Yes."), conversations=store)
    await one.send("One")
    slow = ScriptedAgent([say("No " * 20)], delay=0.002)
    two = ChatSession(slow, conversations=ConversationStore(store.path))
    await two.open(one.thread_id)
    run = asyncio.create_task(two.send("Two"))
    async with asyncio.timeout(10):
        while not slow.inputs:
            await asyncio.sleep(0.001)
    # As a program that read the file before the other one saved
    assert store.save("", one.thread_id, "{}", revision=3)
    await run
    assert two.thread_id != one.thread_id
    assert "as a copy" in _shown(two)[-1][1]
    assert len(store.list_conversations()) == 2
    await one.open(two.thread_id)
    assert [m.content for m in one.messages if m.role == "user"] == ["One", "Two"]


async def test_a_conversation_deleted_in_another_window(
    store: ConversationStore,
) -> None:
    """The window that still shows it goes on with a copy."""
    one = ChatSession(_says("Yes."), conversations=store)
    await one.send("One")
    gone = one.thread_id
    two = ChatSession(_says("Yes."), conversations=store)
    await two.delete(gone)
    await one.rate(one.messages[-1].id, "up")
    assert store.list_conversations() == []
    await one.send("Two")
    assert one.thread_id != gone
    assert [c.title for c in store.list_conversations()] == ["One"]


async def test_a_rating_and_a_state_are_kept(store: ConversationStore) -> None:
    """Both can change between two runs."""
    session = ChatSession(_says("Yes."), conversations=store)
    await session.set_state({"n": 1})
    assert store.list_conversations() == []
    await session.send("One")
    await session.rate(session.messages[-1].id, "up")
    await session.set_state({"n": 2})
    again = ChatSession(_says("Yes."), conversations=store)
    await again.open(session.thread_id)
    assert (again.state, again.items[-1].rating) == ({"n": 2}, "up")  # type: ignore[attr-defined]


async def test_a_rating_in_an_older_window_is_kept(store: ConversationStore) -> None:
    """The window reads what the other one added before it saves the rating."""
    one = ChatSession(_says("Yes."), conversations=store)
    await one.send("One")
    rated: list[str] = []
    two = ChatSession(
        _says("Yes."),
        conversations=store,
        on_rating=lambda item, _: rated.append(item.id),
    )
    await two.open(one.thread_id)
    answer = one.messages[-1].id
    await one.send("Two")
    await two.rate(answer, "up")
    assert (two.status, rated, len(two.messages)) == ("idle", [answer], 4)
    again = ChatSession(_says("Yes."), conversations=store)
    await again.open(one.thread_id)
    ratings = [getattr(item, "rating", None) for item in again.items]
    assert ratings == [None, "up", None, None]
    # The first window is the older one now
    await one.rate(one.messages[-1].id, "down")
    await again.open(one.thread_id)
    ratings = [getattr(item, "rating", None) for item in again.items]
    assert ratings == [None, "up", None, "down"]


async def test_a_state_in_an_older_window_is_kept(store: ConversationStore) -> None:
    """The window reads what the other one added before it saves the state."""
    one = ChatSession(_says("Yes."), conversations=store)
    await one.send("One")
    two = ChatSession(_says("Yes."), conversations=store)
    await two.open(one.thread_id)
    await one.send("Two")
    await two.set_state({"n": 1})
    assert (two.status, two.state, len(two.messages)) == ("idle", {"n": 1}, 4)
    again = ChatSession(_says("Yes."), conversations=store)
    await again.open(one.thread_id)
    assert (again.state, len(again.messages)) == ({"n": 1}, 4)
    assert store.hold("", one.thread_id, one)
    with pytest.raises(ChatBusyError, match="another window"):
        await two.set_state({"n": 2})
    assert (two.status, two.state) == ("idle", {"n": 1})


async def test_a_rating_during_the_run_of_another_window(
    store: ConversationStore,
) -> None:
    """It cannot be saved, so the user hears it."""
    one = ChatSession(_says("Yes."), conversations=store)
    await one.send("One")
    two = ChatSession(_says("Yes."), conversations=store)
    await two.open(one.thread_id)
    assert store.hold("", one.thread_id, one)
    with pytest.raises(ChatBusyError, match="another window"):
        await two.rate(two.messages[-1].id, "up")
    assert (two.status, two.items[-1].rating) == ("idle", None)  # type: ignore[attr-defined]


async def test_an_open_question_is_answered_later(store: ConversationStore) -> None:
    """The agent that still waits for it gets the answer."""
    agent = ScriptedAgent(
        [ask_approval("refund", {"id": 1}), [finish_tool("ok"), say("Done.")]]
    )
    first = ChatSession(agent, conversations=store)
    await first.send("Refund it")
    second = ChatSession(agent, conversations=store)
    await second.open(first.thread_id)
    assert (second.status, _question(second).status) == ("waiting", "open")
    with pytest.raises(ChatBusyError, match="waits for an answer"):
        await second.send("Hello?")
    await _click(second, "approve")
    (entry,) = agent.inputs[1].resume or []
    assert entry.payload == {"approved": True}
    assert _shown(second)[-1] == ("message", "Done.")
    # The first window learns that the question has its answer, and sends no second one
    await _click(first, "deny")
    assert (len(agent.inputs), first.status) == (2, "idle")
    assert _shown(first) == _shown(second)


async def test_a_question_whose_time_has_passed(store: ConversationStore) -> None:
    """It is shown as expired, and the chat takes a message."""
    agent = ScriptedAgent([ask_approval("refund", {"id": 1}), say("Fine.")])
    first = ChatSession(agent, conversations=store)
    await first.send("Refund it")
    found = store.load("", first.thread_id)
    assert found is not None
    values = json.loads(found[1])
    past = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    for interrupt in values["interrupts"].values():
        interrupt["expiresAt"] = past
    assert store.save("", first.thread_id, json.dumps(values), revision=found[0])
    second = ChatSession(agent, conversations=store)
    await second.open(first.thread_id)
    assert (second.status, _question(second).status) == ("idle", "expired")
    assert "Expired" in str(_question(second).card)
    (call,) = [i for i in second.items if isinstance(i, ToolItem)]
    assert call.status == "denied"
    await second.send("Never mind")
    # AG-UI takes no answer after the time, and a model needs a result for each call
    assert agent.inputs[1].resume is None
    assert [m.role for m in agent.inputs[1].messages] == [
        "user",
        "assistant",
        "tool",
        "user",
    ]


async def test_a_question_that_the_agent_forgot(store: ConversationStore) -> None:
    """The agent refuses the answer, so the question expired. A second try asks afresh."""
    first = ChatSession(
        ScriptedAgent([ask_approval("refund", {"id": 1})]), conversations=store
    )
    await first.send("Refund it")

    class Forgetful(ScriptedAgent):
        async def run(self, run_input: RunAgentInput) -> Any:  # type: ignore[override]
            if run_input.resume:
                yield RunErrorEvent(message="no such interrupt")
                return
            async for event in super().run(run_input):
                yield event

    agent = Forgetful([say("Again.")])
    second = ChatSession(agent, conversations=store)
    await second.open(first.thread_id)
    await _click(second, "approve")
    assert (second.status, _question(second).status) == ("idle", "expired")
    await second.retry()
    assert agent.inputs[0].resume is None
    assert _shown(second)[-1] == ("message", "Again.")


async def test_the_approval_of_a_front_end_tool(store: ConversationStore) -> None:
    """The interface runs the tool, so the question can always be answered."""
    ran: list[str] = []

    @frontend_tool(approval=True)
    def save_note(text: str) -> str:
        """Save a note."""
        ran.append(text)
        return "saved"

    agent = ScriptedAgent(
        [call_frontend_tool("save_note", {"text": "a"}), say("Saved.")]
    )
    first = ChatSession(agent, conversations=store, tools=[save_note])
    await first.send("Note a")
    assert first.status == "waiting"
    second = ChatSession(agent, conversations=store, tools=[save_note])
    await second.open(first.thread_id)
    await _click(second, "approve")
    assert (ran, _shown(second)[-1]) == (["a"], ("message", "Saved."))

    # The application has no such tool any more
    await first.new()
    agent = ScriptedAgent(
        [call_frontend_tool("save_note", {"text": "b"}), say("Fine.")]
    )
    first.agent = agent
    await first.send("Note b")
    third = ChatSession(agent, conversations=store)
    await third.open(first.thread_id)
    assert (third.status, _question(third).status) == ("idle", "expired")
    await third.send("Go on")
    assert _shown(third)[-1] == ("message", "Fine.")


async def test_leaving_an_open_question(store: ConversationStore) -> None:
    """Another conversation can be opened, and the question waits in the first one."""
    agent = ScriptedAgent([ask_approval("refund", {"id": 1}), say("Hi.")])
    session = ChatSession(agent, conversations=store)
    await session.send("Refund it")
    asked = session.thread_id
    await session.new()
    assert session.status == "idle"
    await session.send("Hello")
    await session.open(asked)
    assert session.status == "waiting"


async def test_a_run_without_an_end(store: ConversationStore) -> None:
    """After a crash the question of the user is there and can be asked again."""
    first = ChatSession(_says("Yes."), conversations=store)
    await first.send("One")
    found = store.load("", first.thread_id)
    assert found is not None
    values = json.loads(found[1])
    values["is_running"] = True
    values["messages"].pop()
    values["items"].pop()
    values["items"].append(
        {"kind": "tool", "id": "t", "name": "x", "status": "running"}
    )
    # What a later version may add is left out
    values["items"].append({"kind": "hologram", "id": "h"})
    values["later"] = 1
    assert store.save("", first.thread_id, json.dumps(values), revision=found[0])
    second = ChatSession(_says("Now."), conversations=store)
    await second.open(first.thread_id)
    assert _shown(second)[1:] == [
        ("tool", "The run ended before the result."),
        ("notice", "The run ended before the result."),
    ]
    await second.retry()
    assert _shown(second)[-1] == ("message", "Now.")


async def test_a_failed_run_is_tried_again_later(store: ConversationStore) -> None:
    """The offer to try again is kept with the conversation."""
    first = ChatSession(ScriptedAgent([fail("down")]), conversations=store)
    await first.send("One")
    second = ChatSession(_says("Up."), conversations=store)
    await second.open(first.thread_id)
    await second.retry()
    assert _shown(second) == [("message", "One"), ("message", "Up.")]


async def test_a_card_that_fails_on_a_visit(store: ConversationStore) -> None:
    """The item stays without its card, and no visit adds a line."""
    agent = ScriptedAgent([set_state({"n": 1}), say("Yes.")])
    cards = ComponentRegistry()
    cards.state("/n")(lambda n: Card(widgets=[Text(text=str(n))]))
    first = ChatSession(agent, conversations=store, cards=cards)
    await first.send("One")
    broken = ComponentRegistry()

    @broken.state("/n")
    def draw(n: int) -> Card:
        raise RuntimeError("broken")

    second = ChatSession(agent, conversations=store, cards=broken)
    await second.open(first.thread_id)
    await second.open(first.thread_id)
    assert [i.kind for i in second.items] == [i.kind for i in first.items]
    (state,) = [i for i in second.items if isinstance(i, StateItem)]
    assert state.card is None


async def test_a_file_of_the_first_version(tmp_path: Path) -> None:
    """The file that 0.2.0 writes opens in every later version."""
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        script = Path(__file__).with_name("conversations_v1.sql")
        connection.executescript(script.read_text(encoding="utf-8"))
    session = ChatSession(
        _says("Yes."), conversations=ConversationStore(path), user="ann"
    )
    (entry,) = await session.list_conversations()
    assert entry.title == "Refund order 1042"
    await session.open(entry.id)
    assert session.status == "waiting"
    assert session.state == {"orders": 7}
    await _click(session, "deny")
    assert _shown(session)[-1] == ("message", "Yes.")


async def test_a_deleted_conversation_leaves_the_file(store: ConversationStore) -> None:
    """Its text is not in the free pages either."""
    session = ChatSession(_says("Yes."), conversations=store)
    await session.send("My secret order " * 500)
    assert b"secret order" in store.path.read_bytes()
    await session.delete(session.thread_id)
    assert b"secret order" not in store.path.read_bytes()


async def test_a_chat_that_closes_as_the_answer_ends_is_saved(
    store: ConversationStore,
) -> None:
    """The run is over then, and its last save has not begun."""
    session = ChatSession(_says("Hello."), conversations=store)
    sending = asyncio.create_task(session.send("Hi"))
    async with asyncio.timeout(10):
        while session._task is None or not session._task.done():
            await asyncio.sleep(0)
    await session.close()
    found = store.load("", session.thread_id)
    assert found is not None
    assert "Hello." in found[1]
    await sending


class _SlowStore(ConversationStore):
    """Writes a conversation with an open question only once `gate` is set."""

    def __init__(self, path: Path) -> None:
        """Start with the gate closed."""
        super().__init__(path)
        self.gate = threading.Event()
        self.is_saving = False

    def save(self, user: str, conversation_id: str, content: str, **more: Any) -> bool:
        """Write the conversation, late when the agent asked something."""
        items = json.loads(content)["items"]
        if any(i["kind"] == "approval" and i["status"] == "open" for i in items):
            self.is_saving = True
            assert self.gate.wait(10)
        return super().save(user, conversation_id, content, **more)


async def _asking(
    tmp_path: Path, step: Any
) -> tuple[ScriptedAgent, ChatSession, _SlowStore, asyncio.Task[None]]:
    """Return a chat whose question is on the screen while its run is still saved."""
    agent = ScriptedAgent([step, say("Done."), say("More.")])
    store = _SlowStore(tmp_path / "slow.db")
    session = ChatSession(agent, conversations=store)
    sending = asyncio.create_task(session.send("Refund it"))
    async with asyncio.timeout(10):
        while not store.is_saving:
            await asyncio.sleep(0.001)
    assert (session.status, _question(session).status) == ("running", "open")
    return agent, session, store, sending


async def _turns() -> None:
    """Let the other tasks go on."""
    for _ in range(20):
        await asyncio.sleep(0)


async def test_an_early_answer_is_taken_when_the_run_has_ended(tmp_path: Path) -> None:
    """The button is on the screen before the run is saved. A second click does nothing."""
    agent, session, store, sending = await _asking(tmp_path, ask_approval("refund"))
    clicks = [asyncio.create_task(_click(session, b)) for b in ("approve", "deny")]
    await _turns()
    assert (len(agent.inputs), _question(session).status) == (1, "open")
    store.gate.set()
    await asyncio.wait_for(asyncio.gather(sending, *clicks), 10)
    assert (session.status, _question(session).status) == ("idle", "approved")
    (entry,) = agent.inputs[1].resume or []
    assert entry.payload == {"approved": True}
    assert len(agent.inputs) == 2


async def test_two_early_answers_go_out_together(tmp_path: Path) -> None:
    """The agent hears of both in one run."""
    step = [ask_approval("a"), ask_approval("b")]
    agent, session, store, sending = await _asking(tmp_path, step)
    clicks = [
        asyncio.create_task(
            session.interact(Interaction(item_id=item.id, widget_id="approve"))
        )
        for item in session.items
        if isinstance(item, ApprovalItem)
    ]
    await _turns()
    store.gate.set()
    await asyncio.wait_for(asyncio.gather(sending, *clicks), 10)
    assert len(agent.inputs) == 2
    assert [e.payload for e in agent.inputs[1].resume or []] == [{"approved": True}] * 2
    assert len({e.interrupt_id for e in agent.inputs[1].resume or []}) == 2


async def test_a_stop_discards_every_answer_that_waits(tmp_path: Path) -> None:
    """The second answer waits for the first, and does not begin after the stop."""
    step = [ask_approval("a"), ask_approval("b")]
    agent, session, store, sending = await _asking(tmp_path, step)
    clicks = [
        asyncio.create_task(
            session.interact(Interaction(item_id=item.id, widget_id="approve"))
        )
        for item in session.items
        if isinstance(item, ApprovalItem)
    ]
    await _turns()
    stop = asyncio.create_task(session.stop())
    await _turns()
    store.gate.set()
    await asyncio.wait_for(asyncio.gather(sending, stop, *clicks), 10)
    answers = [e.status for e in agent.inputs[1].resume or []]
    assert answers == ["cancelled", "cancelled"]


async def test_an_answer_stays_in_its_conversation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user presses Approve while another conversation with a question opens.

    An agent can give its questions the same id in each conversation.
    """
    monkeypatch.setattr("ag_ui_kit.client.scripted.uuid4", lambda: "1")
    path = tmp_path / "a.db"
    other = ChatSession(
        ScriptedAgent([ask_approval("refund")]), conversations=ConversationStore(path)
    )
    await other.send("Refund it")
    agent = ScriptedAgent([ask_approval("refund"), say("Done.")])
    session = ChatSession(agent, conversations=ConversationStore(path))
    await session.send("Refund it")
    first = _question(session)
    assert first.id == _question(other).id
    opening = asyncio.create_task(session.open(other.thread_id))
    async with asyncio.timeout(10):
        while session.status != "running":
            await asyncio.sleep(0)
    click = asyncio.create_task(
        session.interact(Interaction(item_id=first.id, widget_id="approve"))
    )
    await asyncio.wait_for(asyncio.gather(opening, click), 10)
    assert session.thread_id == other.thread_id
    assert (session.status, _question(session).status) == ("waiting", "open")
    assert len(agent.inputs) == 1


async def test_the_next_run_is_cancelled_while_a_listener_hears_of_the_last() -> None:
    """The end of one run says nothing about the run that an answer started."""
    agent = ScriptedAgent([ask_approval("refund"), say("Done. " * 500)], delay=0.01)
    session = ChatSession(agent)
    told, go_on = asyncio.Event(), asyncio.Event()

    class Slow(_Listener):
        async def item_added(self, item: Any) -> None:
            """Take any item."""

        async def item_changed(self, item: Any) -> None:
            """Take any change."""

        async def status_changed(self, status: Any, suggestions: list[str]) -> None:
            """Hold the end of the first run."""
            if status == "waiting" and not go_on.is_set():
                told.set()
                await go_on.wait()

    session.add_listener(Slow())
    sending = asyncio.create_task(session.send("Refund it"))
    await asyncio.wait_for(told.wait(), 10)
    click = asyncio.create_task(_click(session, "approve"))
    async with asyncio.timeout(10):
        while len(agent.inputs) < 2:
            await asyncio.sleep(0.001)
    click.cancel()
    await asyncio.wait_for(asyncio.wait({click}), 10)
    assert session.status == "idle"
    go_on.set()
    await asyncio.wait_for(sending, 10)


@pytest.mark.parametrize("is_clicked", [True, False])
async def test_a_stop_while_the_question_is_saved(
    tmp_path: Path, is_clicked: bool
) -> None:
    """It cancels the question, and an answer that waited for the end is not taken."""
    agent, session, store, sending = await _asking(tmp_path, ask_approval("refund"))
    clicks = [asyncio.create_task(_click(session, "approve"))] if is_clicked else []
    await _turns()
    stop = asyncio.create_task(session.stop())
    await _turns()
    store.gate.set()
    await asyncio.wait_for(asyncio.gather(sending, stop, *clicks), 10)
    assert (session.status, _question(session).status) == ("idle", "cancelled")
    assert [e.status for e in agent.inputs[1].resume or []] == ["cancelled"]


async def test_an_early_answer_to_a_run_that_is_stopped(tmp_path: Path) -> None:
    """The run is stopped before it ends, so its question is cancelled."""
    agent = ScriptedAgent([ask_approval("refund"), say("Done.")])
    session = ChatSession(agent, conversations=ConversationStore(tmp_path / "a.db"))
    clicks: list[asyncio.Task[None]] = []

    class Stops(_Listener):
        async def item_added(self, item: Any) -> None:
            """Press Approve and then Stop, while the run shows its question."""
            if isinstance(item, ApprovalItem):
                clicks.append(asyncio.create_task(_click(session, "approve")))
                await _turns()
                clicks.append(asyncio.create_task(session.stop()))
                await _turns()

        async def item_changed(self, item: Any) -> None:
            """Take any change."""

    session.add_listener(Stops())
    await asyncio.wait_for(session.send("Refund it"), 10)
    await asyncio.wait_for(asyncio.gather(*clicks), 10)
    assert (session.status, _question(session).status) == ("idle", "cancelled")
    assert len(agent.inputs) == 1


async def test_a_stop_after_an_answer_stops_the_run_that_it_started(
    tmp_path: Path,
) -> None:
    """The user presses Approve and then Stop, while the answer is taken."""
    gate = threading.Event()

    class SlowToRead(ConversationStore):
        def load(self, *args: Any, **more: Any) -> Any:
            """Read the conversation once `gate` is set."""
            assert gate.wait(10)
            return super().load(*args, **more)

    store = SlowToRead(tmp_path / "a.db")
    agent = ScriptedAgent([ask_approval("refund"), say("Done. " * 50)], delay=0.01)
    session = ChatSession(agent, conversations=store)
    await session.send("Refund it")
    click = asyncio.create_task(_click(session, "approve"))
    await _turns()
    assert session._answering.locked()
    stop = asyncio.create_task(session.stop())
    await _turns()
    gate.set()
    await asyncio.wait_for(asyncio.gather(stop, click), 10)
    assert session.status == "idle"
    assert _shown(session)[-1] == ("notice", session.labels.stopped)


async def test_an_early_answer_when_the_window_closes(tmp_path: Path) -> None:
    """The click gives up, and the saved question is still open."""
    agent, session, store, sending = await _asking(tmp_path, ask_approval("refund"))
    click = asyncio.create_task(_click(session, "approve"))
    await _turns()
    closing = asyncio.create_task(session.close())
    await asyncio.wait_for(click, 10)
    store.gate.set()
    await asyncio.wait_for(asyncio.gather(sending, closing), 10)
    assert len(agent.inputs) == 1
    again = ChatSession(agent, conversations=store)
    await again.open(session.thread_id)
    assert (again.status, _question(again).status) == ("waiting", "open")


async def test_an_early_answer_when_the_run_fails() -> None:
    """A channel that breaks after the question ends the run, and the click ends too."""
    agent = ScriptedAgent([[ask_approval("a"), ask_approval("b")], say("Done.")])
    session = ChatSession(agent)
    clicks: list[asyncio.Task[None]] = []

    class Breaks(_Listener):
        async def item_added(self, item: Any) -> None:
            """Fail at the second question, after a click on the first."""
            if clicks:
                raise RuntimeError("the screen is gone")
            await super().item_added(item)
            if isinstance(item, ApprovalItem):
                clicks.append(asyncio.create_task(_click(session, "approve")))
                await _turns()

    session.add_listener(Breaks())
    with pytest.raises(RuntimeError, match="screen is gone"):
        await asyncio.wait_for(session.send("Refund it"), 10)
    await asyncio.wait_for(asyncio.gather(*clicks), 10)
    assert (session.status, len(agent.inputs)) == ("idle", 1)


async def test_an_answer_from_inside_the_run_is_refused() -> None:
    """The run waits for its listeners, so an answer that waits for the run would hang."""
    session = ChatSession(ScriptedAgent([ask_approval("a"), say("Done.")]))
    refused: list[str] = []

    class Answers(_Listener):
        async def item_added(self, item: Any) -> None:
            """Answer at once."""
            await super().item_added(item)
            if isinstance(item, ApprovalItem):
                try:
                    await _click(session, "approve")
                except ChatBusyError as error:
                    refused.append(str(error))

    session.add_listener(Answers())
    await asyncio.wait_for(session.send("Go"), 10)
    assert refused == [session.labels.busy_running]
    assert session.status == "waiting"


@pytest.mark.parametrize(
    ("name", "value"), [("id", [None]), ("text", 5), ("time", "soon")]
)
async def test_an_item_with_a_wrong_value_is_a_damaged_file(
    store: ConversationStore,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    value: Any,
) -> None:
    session = ChatSession(_says("Yes."), conversations=store)
    await session.send("Go")
    found = store.load("", session.thread_id)
    assert found is not None
    content = json.loads(found[1])
    content["items"][0][name] = value
    monkeypatch.setattr(store, "load", lambda *_: (found[0], json.dumps(content)))
    with pytest.raises(StoreError, match="cannot be read"):
        await ChatSession(_says("Yes."), conversations=store).open(session.thread_id)
