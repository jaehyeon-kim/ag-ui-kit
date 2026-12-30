"""Tests of what a user does with kept conversations: search, pins, export and copies."""

import asyncio
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from ag_ui_kit import (
    Attachments,
    ChatBusyError,
    ChatSession,
    Conversation,
    ConversationStore,
    ScriptedAgent,
    Store,
    StoreError,
)
from ag_ui_kit.client import store as holds
from ag_ui_kit.client.export import export_chat
from ag_ui_kit.client.items import Attachment, MessageItem, ToolItem
from ag_ui_kit.client.scripted import ask_approval, call_tool, say, think
from ag_ui_kit.client.window import Rooms, Window

HOSTILE = "<img src=x onerror=alert(1)>'; DROP TABLE conversation; --"


@pytest.fixture
def store(tmp_path: Path) -> ConversationStore:
    """Return an empty store."""
    return ConversationStore(tmp_path / "chats.db")


def _says(text: str) -> ScriptedAgent:
    """Return an agent that gives the same answer to everything."""
    return ScriptedAgent([say(text)], repeat=True)


async def _said(
    store: Store, text: str, answer: str = "Yes.", user: str = "", **options: Any
) -> ChatSession:
    """Return a session after one question."""
    session = ChatSession(_says(answer), conversations=store, user=user, **options)
    await session.send(text)
    return session


async def _titles(session: ChatSession, search: str = "") -> list[str]:
    """Return the titles in the list."""
    return [entry.title for entry in await session.list_conversations(search=search)]


def _make_old(store: ConversationStore, title: str, days: float) -> None:
    """Move the last change of a conversation into the past."""
    then = (datetime.now(UTC) - timedelta(days=days)).isoformat()
    with sqlite3.connect(store.path) as connection:
        connection.execute(
            "UPDATE conversation SET updated_at = ? WHERE title = ?", (then, title)
        )


# The file


async def test_a_file_of_0_4_0_is_brought_up_to_date(tmp_path: Path) -> None:
    """Its conversations open, are found by their words and show who waits."""
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        script = Path(__file__).with_name("conversations_0_4_0.sql")
        connection.executescript(script.read_text(encoding="utf-8"))
    store = ConversationStore(path)
    session = ChatSession(_says("Yes."), conversations=store, user="ann")
    entries = {entry.title: entry for entry in await session.list_conversations()}
    assert {title: entry.status for title, entry in entries.items()} == {
        "Where is order 1042?": "idle",
        "Refund 100% of it": "waiting",
    }
    assert not any(entry.pinned for entry in entries.values())
    assert await _titles(session, "ärmel") == ["Where is order 1042?"]
    await session.open(entries["Where is order 1042?"].id)
    answer = session.items[-1]
    assert isinstance(answer, MessageItem)
    assert (answer.rating, answer.comment, answer.time, answer.run_id) == (
        "up",
        "",
        None,
        "",
    )
    await session.send("And now?")
    assert store.users() == ["ann", "bob"]
    # A second start finds nothing more to do
    assert len(ConversationStore(path).list_conversations("ann")) == 2


async def test_a_damaged_conversation_of_0_4_0_leaves_the_others(
    tmp_path: Path,
) -> None:
    """The file opens, and only that conversation does not."""
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as connection:
        script = Path(__file__).with_name("conversations_0_4_0.sql")
        connection.executescript(script.read_text(encoding="utf-8"))
        for number, content in enumerate(("{", "[]", '{"items": [1]}', '{"items": 1}')):
            connection.execute(
                "INSERT INTO conversation VALUES ('cy', ?, '', 'T', ?, ?, 1, ?)",
                (str(number), *["2026-01-01T00:00:00+00:00"] * 2, content),
            )
    store = ConversationStore(path)
    assert len(store.list_conversations("cy")) == 4
    assert len(store.list_conversations("ann", search="order")) == 1


# Search and pins


async def test_a_search_finds_words_of_the_title_and_the_text(
    store: ConversationStore,
) -> None:
    """In any order, in capitals or not, and only of this user."""
    session = await _said(store, "Where is my PARCEL?", "In Köln since Monday.")
    await _said(store, "Which coats are 100% wool?", "The_blue one.")
    await _said(store, "My parcel is late", user="bob")
    assert await _titles(session) == [
        "Which coats are 100% wool?",
        "Where is my PARCEL?",
    ]
    for words in ("parcel", "monday parcel", "KÖLN", "Ko\u0308ln", "  arce  "):
        assert await _titles(session, words) == ["Where is my PARCEL?"], words
    # A sign that SQL reads in a pattern is only a sign
    for words in ("100%", "%", "the_blue", "_"):
        assert await _titles(session, words) == ["Which coats are 100% wool?"], words
    for words in ("parcel wool", HOSTILE, "x\udc00"):
        assert await _titles(session, words) == [], words
    assert await _titles(session, "word " * 5000) == []


async def test_a_search_follows_what_changes(store: ConversationStore) -> None:
    """A new title and a new answer are found, and what is gone is not."""
    session = await _said(store, "Hello", "First.")
    await session.rename(session.thread_id, "Greetings")
    assert await _titles(session, "greetings") == ["Greetings"]
    assert await _titles(session, "hello") == ["Greetings"]
    session.agent = _says("Second.")
    await session.regenerate()
    assert await _titles(session, "second") == ["Greetings"]
    assert await _titles(session, "first") == []


async def test_a_pinned_conversation_stays_at_the_top(store: ConversationStore) -> None:
    """Also when others change later, and until the user lets go of it."""
    session = await _said(store, "One")
    first = session.thread_id
    await session.pin(first)
    await _said(store, "Two")
    assert await _titles(session) == ["One", "Two"]
    assert [e.pinned for e in await session.list_conversations()] == [True, False]
    await session.send("More")
    assert (await session.list_conversations())[0].pinned
    await session.pin(first, False)
    await _said(store, "Three")
    assert await _titles(session) == ["Three", "One", "Two"]


async def test_nobody_pins_for_another_user(store: ConversationStore) -> None:
    """An id of another user is as unknown as one that never was."""
    ann = await _said(store, "One", user="ann")
    bob = ChatSession(_says("Yes."), conversations=store, user="bob")
    for act in (bob.pin, bob.export):
        with pytest.raises(StoreError, match="there is no conversation"):
            await act(ann.thread_id)
    assert not (await ann.list_conversations())[0].pinned


# Deletion


async def test_delete_all_and_the_older_ones(store: ConversationStore) -> None:
    """By age, a pinned one stays. All means all, but only of this user."""
    for title in ("Old", "Old and pinned", "New"):
        session = await _said(store, title)
        if title == "Old and pinned":
            await session.pin(session.thread_id)
    other = await _said(store, "Of Bob", user="bob")
    for title in ("Old", "Old and pinned", "Of Bob"):
        _make_old(store, title, 31)
    assert await session.delete_all(older_than=timedelta(days=30)) == 1
    assert await _titles(session) == ["Old and pinned", "New"]
    before = session.thread_id
    assert await session.delete_all() == 2
    assert await _titles(session) == []
    # The open one is gone, so the next message starts another
    assert session.thread_id != before
    assert session.items == []
    assert await _titles(other) == ["Of Bob"]


async def test_a_running_conversation_is_not_deleted(store: ConversationStore) -> None:
    """Its run would save it again."""
    session = await _said(store, "One")
    running = await _said(store, "Two")
    holds.hold(store, "", running.thread_id, running)
    assert await session.delete_all() == 1
    assert await _titles(session) == ["Two"]
    holds.release(running)
    assert await session.delete_all() == 1


async def test_a_window_deletes_all(store: ConversationStore) -> None:
    """The window goes on with a new conversation, and another one of the user too."""
    rooms = Rooms()

    def make() -> ChatSession:
        return ChatSession(_says("Yes."), conversations=store)

    first, second = (Window(make, rooms=rooms) for _ in range(2))
    for page in (first, second):
        page.arrive(object())
    await first.send("One")
    await second.open(first.thread_id)
    old = first.thread_id
    assert await first.delete_all() == 1
    assert old not in (first.thread_id, second.thread_id)
    assert (first.items, second.items) == ([], [])


class Slow(ConversationStore):
    """Calls a function before each deletion, and can fail at one of them."""

    fails_at = 0
    count = 0

    def delete(self, user: str, conversation_id: str) -> None:
        """Delete, unless it is the turn to fail."""
        self.count += 1
        if self.count == self.fails_at:
            raise StoreError("disk full")
        super().delete(user, conversation_id)


@pytest.mark.parametrize("is_window", [False, True])
async def test_delete_all_that_fails_midway_forgets_what_is_gone(
    tmp_path: Path, is_window: bool
) -> None:
    store = Slow(tmp_path / "chats.db")
    for title in ("One", "Two"):
        await _said(store, title)
    session: ChatSession = ChatSession(_says("Yes."), conversations=store)
    if is_window:
        make = lambda: ChatSession(_says("Yes."), conversations=store)
        session = Window(make, rooms=Rooms())
        session.arrive(object())
    await session.send("Three")
    old = session.thread_id
    store.fails_at = 2
    with pytest.raises(StoreError, match="disk full"):
        await session.delete_all()
    # The newest one went first, and it is the open one
    assert await _titles(session) == ["Two", "One"]
    assert session.thread_id != old
    assert session.items == []


async def test_no_run_starts_in_a_conversation_that_is_being_deleted(
    store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The run would lose its conversation."""
    session = await _said(store, "One")
    working = await _said(store, "Two")
    delete = store.delete

    def held(user: str, conversation_id: str) -> None:
        assert holds.is_held(store, user, conversation_id)
        delete(user, conversation_id)

    monkeypatch.setattr(store, "delete", held)
    job = asyncio.create_task(session.delete_all())
    while not holds.is_held(store, "", working.thread_id):
        await asyncio.sleep(0)
    with pytest.raises(ChatBusyError):
        await working.send("More")
    assert await job == 2


async def test_old_ones_that_cannot_be_deleted_stop_nothing(tmp_path: Path) -> None:
    """Another program may write to the file for long."""
    store = ConversationStore(tmp_path / "chats.db", keep_days=7)
    session = await _said(store, "One")

    def locked() -> None:
        raise StoreError("database is locked")

    store._delete_old = locked  # type: ignore[method-assign]
    assert await _titles(session) == ["One"]
    await session.send("Two")
    assert not any(getattr(item, "level", "") == "error" for item in session.items)


async def test_a_store_keeps_conversations_for_some_days(tmp_path: Path) -> None:
    """It deletes the older ones of every user when it opens, and later once an hour."""
    path = tmp_path / "chats.db"
    store = ConversationStore(path)
    for user in ("ann", "bob"):
        for title in ("Old", "New"):
            session = await _said(store, title, user=user)
            await session.pin(session.thread_id)
    _make_old(store, "Old", 8)
    assert len(ConversationStore(path, keep_days=9).list_conversations("ann")) == 2
    store = ConversationStore(path, keep_days=7)
    for user in ("ann", "bob"):
        assert [e.title for e in store.list_conversations(user)] == ["New"]
    _make_old(store, "New", 8)
    assert len(store.list_conversations("ann")) == 1
    store._cleaned_at -= 3601
    assert store.list_conversations("ann") == []
    # So long ago that no date is before it
    assert ConversationStore(path, keep_days=1e9).users() == []
    for days in (0, -1, float("nan")):
        with pytest.raises(ValueError, match="keep_days"):
            ConversationStore(path, keep_days=days)


# Export


async def test_an_export_as_markdown(store: ConversationStore) -> None:
    """Each message has a heading, and the tools show what they took and gave."""
    agent = ScriptedAgent(
        [
            [
                think("Look it up."),
                call_tool("find_order", {"id": 1042}, result={"status": "late"}),
                say("It is **late**.\n\n```html\n<b>bold</b>\n```"),
            ]
        ]
    )
    session = ChatSession(agent, conversations=store, attachments=Attachments())
    file = Attachment(name="note.txt", media_type="text/plain", data=b"x" * 2048)
    await session.send("Where is order 1042?", [file])
    await session.rate(session.items[-1].id, "down", comment="Too\nshort")
    export = await session.export(session.thread_id)
    day = f"{datetime.now(UTC):%Y-%m-%d}"
    assert export.name.startswith(f"{day}-where-is-order-1042-")
    assert export.name.endswith(".md")
    parts = export.text.split("\n\n")
    assert parts[0] == "# Where is order 1042?"
    assert "Where is order 1042?" in parts
    assert any(part.startswith("## User, ") and part.endswith(" UTC") for part in parts)
    assert "- note.txt (2 KB)" in parts
    assert '```json\n{\n  "id": 1042\n}\n```' in parts
    assert '```json\n{\n  "status": "late"\n}\n```' in parts
    assert "```html\n<b>bold</b>\n```" in parts
    assert "Look it up." in parts
    assert parts[-1].rstrip().endswith("Too short")


async def test_an_export_as_json(store: ConversationStore) -> None:
    """It has the messages of AG-UI, and nothing of the inside of a session."""
    session = await _said(store, "Hello")
    export = await session.export(session.thread_id, "json")
    values = json.loads(export.text)
    assert list(values) == [
        "id",
        "title",
        "agent",
        "created_at",
        "updated_at",
        "messages",
        "state",
        "items",
    ]
    assert [m["content"] for m in values["messages"]] == ["Hello", "Yes."]
    assert export.name.endswith(".json")
    with pytest.raises(ValueError, match="use markdown or json|Use markdown or json"):
        await session.export(session.thread_id, "pdf")  # type: ignore[arg-type]


async def test_an_export_holds_no_html_of_the_agent(store: ConversationStore) -> None:
    """A viewer of Markdown would run it."""
    agent = ScriptedAgent(
        [
            [
                call_tool(HOSTILE, {"a": "```\n<script>"}, result="````\n<script>"),
                say(f"{HOSTILE}\n`<b>` <https://example.com>\n```\n<i>"),
            ]
        ]
    )
    session = ChatSession(agent, conversations=store)
    await session.send(HOSTILE)
    text = (await session.export(session.thread_id)).text
    outside, fence = [], ""
    for line in text.split("\n"):
        if fence:
            fence = "" if line == fence else fence
        elif line.startswith("```"):
            fence = line.rstrip("json")
        else:
            outside.append(line)
    assert not fence
    shown = "\n".join(outside)
    assert "<img" not in shown.replace("\\<img", "")
    assert "<script" not in shown
    assert "`<b>` <https://example.com>" in shown


def test_the_name_of_an_export_is_no_path() -> None:
    """A title is a text of the user, and an id one of whoever wrote the file."""
    now = datetime.now(UTC)
    entry = Conversation(
        id="../../x",
        title="../../etc/passwd: " + "é" * 90,
        created_at=now,
        updated_at=now,
    )
    content = '{"messages": [], "state": null, "items": []}'
    name = export_chat(entry, content, "json").name
    assert name.startswith(f"{now:%Y-%m-%d}-etc-passwd-é")
    assert name.endswith("-x.json")
    assert len(name) < 70
    assert "/" not in name


# Copies


async def test_a_branch_from_an_answer(store: ConversationStore) -> None:
    """The new conversation has all up to it, and the old one keeps the rest."""
    agent = ScriptedAgent(
        [
            [say("Look."), call_tool("find", {"id": 1}, result="late"), say("Late.")],
            say("Again."),
            say("Other."),
        ]
    )
    session = ChatSession(agent, conversations=store)
    await session.send("One")
    late = session.items[-1]
    await session.send("Two")
    old = session.thread_id
    message = await session.branch(late.id)
    assert (message.text, message.attachments) == ("", ())
    assert session.thread_id != old
    assert [getattr(i, "text", "") for i in session.items] == [
        "One",
        "Look.",
        "late",
        "Late.",
    ]
    assert await _titles(session) == ["One (continued)", "One"]
    await session.send("Three")
    sent = [m.role for m in agent.inputs[-1].messages]
    assert sent == ["user", "assistant", "assistant", "tool", "assistant", "user"]
    await session.open(old)
    assert [i.text for i in session.items if isinstance(i, MessageItem)][-2:] == [
        "Two",
        "Again.",
    ]


async def test_a_branch_from_before_a_tool_call(store: ConversationStore) -> None:
    """The model must not get a call without its result."""
    agent = ScriptedAgent(
        [[say("Look."), call_tool("find", result="late"), say("Late.")], say("Fine.")]
    )
    session = ChatSession(agent, conversations=store)
    await session.send("One")
    await session.branch(session.items[1].id)
    assert not [i for i in session.items if isinstance(i, ToolItem)]
    await session.send("Two")
    calls = [getattr(m, "tool_calls", None) for m in agent.inputs[-1].messages]
    assert not any(calls)


async def test_a_branch_from_a_message_of_the_user(store: ConversationStore) -> None:
    """It comes back with its files, to be changed, and is not sent."""
    session = await _said(store, "One", attachments=Attachments())
    file = Attachment(name="a.txt", media_type="text/plain", data=b"x")
    await session.send("Two", [file])
    asked = [
        i for i in session.items if isinstance(i, MessageItem) and i.role == "user"
    ]
    message = await session.branch(asked[1].id)
    assert message.text == "Two"
    assert [f.name for f in message.attachments] == ["a.txt"]
    assert [getattr(i, "text", "") for i in session.items] == ["One", "Yes."]
    # Before the first message there is nothing to keep until the user writes
    first = await session.branch(session.items[0].id)
    assert (first.text, session.items) == ("One", [])
    assert await _titles(session) == ["One (continued)", "One"]
    await session.send("Else")
    assert (await _titles(session))[0].startswith("One (continued)")


async def test_a_branch_that_cannot_be(store: ConversationStore) -> None:
    """Without a store, during a question, and from an id that is not there."""
    alone = ChatSession(_says("Yes."))
    await alone.send("One")
    assert not alone.can_branch(alone.items[-1])
    with pytest.raises(StoreError):
        await alone.branch(alone.items[-1].id)
    session = await _said(store, "One")
    with pytest.raises(ValueError, match="no conversation goes on"):
        await session.branch("x")
    asking = ChatSession(ScriptedAgent([[ask_approval("Sure?")]]), conversations=store)
    await asking.send("Two")
    with pytest.raises(ChatBusyError):
        await asking.branch(asking.items[0].id)


async def test_a_window_branches(store: ConversationStore) -> None:
    """Another window that shows the old conversation stays there."""
    rooms = Rooms()

    def make() -> ChatSession:
        return ChatSession(_says("Yes."), conversations=store)

    first, second = (Window(make, rooms=rooms) for _ in range(2))
    for page in (first, second):
        page.arrive(object())
    await first.send("One")
    await second.open(first.thread_id)
    old = first.thread_id
    message = await first.branch(first.items[0].id)
    assert message.text == "One"
    assert first.thread_id != old == second.thread_id
    assert len(second.items) == 2
    await first.send("Other")
    assert len(second.items) == 2


# A store of the application


class _Memory(Store):
    """Keeps conversations in a dictionary, with only what the protocol names."""

    def __init__(self) -> None:
        """Start empty."""
        self.kept: dict[tuple[str, str], dict[str, Any]] = {}

    def _of(self, user: str, conversation_id: str) -> dict[str, Any]:
        found = self.kept.get((user, conversation_id))
        if found is None:
            raise StoreError("not there")
        return found

    def list_conversations(
        self, user: str = "", *, limit: int | None = None, search: str = ""
    ) -> list[Conversation]:
        """List by pin and time."""
        found = [
            self.find(*key)
            for key, value in self.kept.items()
            if key[0] == user and search in value["text"]
        ]
        found.sort(key=lambda e: (e.pinned, e.updated_at), reverse=True)
        return found[:limit]

    def find(self, user: str, conversation_id: str) -> Conversation:
        """Return an entry."""
        value = self._of(user, conversation_id)
        names = ("title", "agent", "created_at", "updated_at", "status", "pinned")
        return Conversation(id=conversation_id, **{n: value[n] for n in names})

    def load(
        self, user: str, conversation_id: str, *, after: int = 0
    ) -> tuple[int, str] | None:
        """Return the content."""
        value = self._of(user, conversation_id)
        if value["revision"] <= after:
            return None
        return value["revision"], value["content"]

    def save(
        self,
        user: str,
        conversation_id: str,
        content: str,
        *,
        revision: int,
        title: str = "",
        agent: str = "",
        text: str = "",
        status: Any = "idle",
    ) -> bool:
        """Write the content."""
        key, now = (user, conversation_id), datetime.now(UTC)
        if revision == 0 and key not in self.kept:
            self.kept[key] = {
                "title": title,
                "agent": agent,
                "created_at": now,
                "pinned": False,
                "revision": 0,
            }
        value = self.kept.get(key)
        if value is None or value["revision"] != revision:
            return False
        value.update(
            content=content,
            text=text,
            status=status,
            updated_at=now,
            revision=revision + 1,
        )
        return True

    def rename(self, user: str, conversation_id: str, title: str) -> None:
        """Change the title."""
        self._of(user, conversation_id)["title"] = title

    def pin(self, user: str, conversation_id: str, pinned: bool = True) -> None:
        """Change the pin."""
        self._of(user, conversation_id)["pinned"] = pinned

    def delete(self, user: str, conversation_id: str) -> None:
        """Forget it."""
        self.kept.pop((user, conversation_id), None)


async def test_an_application_brings_its_own_store() -> None:
    """Everything that a session and a window do works with the methods of the protocol."""
    store, rooms = _Memory(), Rooms()

    def make() -> ChatSession:
        return ChatSession(_says("Yes."), conversations=store, user="ann")

    window = Window(make, rooms=rooms)
    window.arrive(object())
    await window.send("One")
    first = window.thread_id
    await window.pin(first)
    await window.rename(first, "Uno")
    await window.branch(window.items[-1].id)
    assert await _titles(window) == ["Uno", "Uno (continued)"]
    assert "Uno" in (await window.export(first)).text
    later = Window(make, rooms=Rooms())
    later.arrive(object())
    await later.open(first)
    await later.send("Two")
    assert len(later.items) == 4
    await window.delete(first)
    assert await _titles(window) == ["Uno (continued)"]
    assert await window.delete_all() == 1
    assert store.kept == {}
