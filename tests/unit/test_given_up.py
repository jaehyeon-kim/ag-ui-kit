"""Tests of calls that are given up or meet another one at a bad moment."""

import asyncio
import contextlib
import dataclasses
import logging
import threading
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from ag_ui.core import (
    AgentCapabilities,
    BaseEvent,
    MessagesSnapshotEvent,
    RunAgentInput,
    ToolMessage,
)

from ag_ui_kit import (
    A2UI,
    Catalog,
    ChatBusyError,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    HttpAgent,
    Input,
    Interaction,
    ScriptedAgent,
    StoreError,
    frontend_tool,
)
from ag_ui_kit.channels import Channel
from ag_ui_kit.channels.delivery import Delivery
from ag_ui_kit.client.apps import Apps
from ag_ui_kit.client.errors import PageError
from ag_ui_kit.client.items import NoticeItem, ToolItem
from ag_ui_kit.client.scripted import (
    Step,
    ask_approval,
    call_frontend_tool,
    call_tool,
    fail,
    finish_tool,
    say,
    show_activity,
)
from ag_ui_kit.client.window import Rooms, Window


@pytest.fixture
def store(tmp_path: Path) -> ConversationStore:
    return ConversationStore(tmp_path / "chats.db")


class _Listener:
    """Waits at the change of a question while `gate` is closed."""

    def __init__(self) -> None:
        self.gate = asyncio.Event()
        self.gate.set()
        self.reached = asyncio.Event()

    async def item_added(self, item: Any) -> None: ...

    async def item_changed(self, item: Any) -> None:
        if item.kind == "approval":
            self.reached.set()
            await self.gate.wait()

    async def text_added(self, item: Any, delta: str) -> None: ...

    async def item_removed(self, item: Any) -> None: ...

    async def status_changed(self, status: str, suggestions: list[str]) -> None: ...


class _Slow:
    """Takes a moment for one kind of change, and keeps what a page would show."""

    def __init__(self, change: str, when: Any = None) -> None:
        self.change, self.when = change, when
        self.reached = asyncio.Event()
        self.shown: list[Any] = []
        self.statuses: list[str] = []

    async def _wait(self, change: str, what: Any) -> None:
        if change == self.change and self.when in (None, what):
            self.reached.set()
            await asyncio.sleep(0.02)

    async def item_added(self, item: Any) -> None:
        self.shown.append(item)
        await self._wait("item_added", item)

    async def item_changed(self, item: Any) -> None:
        await self._wait("item_changed", item)

    async def text_added(self, item: Any, delta: str) -> None: ...

    async def item_removed(self, item: Any) -> None:
        if item in self.shown:
            self.shown.remove(item)
        await self._wait("item_removed", item)

    async def status_changed(self, status: str, suggestions: list[str]) -> None:
        self.statuses.append(status)
        await self._wait("status_changed", status)


def _last(session: ChatSession) -> Any:
    return session.items[-1]


async def _until(is_true: Any) -> None:
    async with asyncio.timeout(10):
        while not is_true():
            await asyncio.sleep(0.005)


async def _give_up(task: asyncio.Task[Any]) -> None:
    task.cancel()
    await asyncio.wait({task})
    assert task.cancelled()


async def test_an_answer_that_is_given_up_is_open_again(
    store: ConversationStore,
) -> None:
    """A later Stop must not send an approval that no run took."""
    agent = ScriptedAgent([ask_approval("delete"), [finish_tool("deleted")]])
    session = ChatSession(agent, conversations=store)
    listener = _Listener()
    session.add_listener(listener)
    await session.send("Delete it")
    question = _last(session)
    listener.gate.clear()
    listener.reached.clear()
    click = asyncio.create_task(
        session.interact(Interaction(item_id=question.id, widget_id="approve"))
    )
    await listener.reached.wait()
    click.cancel()
    listener.gate.set()
    await asyncio.wait({click})
    assert (session.status, question.status) == ("waiting", "open")
    await session.stop()
    assert question.status == "cancelled"
    assert "approved" not in str([i.resume for i in agent.inputs[1:]])


async def test_an_answer_can_be_given_again(store: ConversationStore) -> None:
    agent = ScriptedAgent([ask_approval("delete"), [finish_tool("ok"), say("Done.")]])
    session = ChatSession(agent, conversations=store)
    listener = _Listener()
    session.add_listener(listener)
    await session.send("Delete it")
    question = _last(session)
    answer = Interaction(item_id=question.id, widget_id="approve")
    listener.gate.clear()
    listener.reached.clear()
    click = asyncio.create_task(session.interact(answer))
    await listener.reached.wait()
    click.cancel()
    listener.gate.set()
    await asyncio.wait({click})
    await session.interact(answer)
    assert (session.status, question.status) == ("idle", "approved")
    assert len(agent.inputs) == 2


async def test_a_message_that_arrives_while_a_branch_is_made(
    store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The branch is refused, and the run goes on in its conversation."""
    agent = ScriptedAgent([say("One."), say("Two.")], delay=0.01)
    session = ChatSession(agent, conversations=store)
    await session.send("First")
    first, find = session.thread_id, store.find
    asked, go = threading.Event(), threading.Event()

    def slow(*args: Any) -> Any:
        asked.set()
        assert go.wait(10)
        return find(*args)

    monkeypatch.setattr(store, "find", slow)
    branching = asyncio.create_task(session.branch(session.items[-1].id))
    await _until(asked.is_set)
    sending = asyncio.create_task(session.send("Second"))
    await _until(lambda: session.status == "running")
    go.set()
    results = await asyncio.gather(branching, sending, return_exceptions=True)
    assert isinstance(results[0], ChatBusyError)
    assert results[1] is None
    assert session.thread_id == first
    assert _last(session).text == "Two."


class _Choosy(ScriptedAgent):
    """Raises an error, or waits, when it is asked what it supports."""

    error: Exception | None = None
    waits = True

    async def get_capabilities(self) -> AgentCapabilities | None:
        if self.error is not None:
            raise self.error
        if self.waits:
            await asyncio.sleep(60)
        return None


@pytest.mark.parametrize("error", [RuntimeError("no"), None])
async def test_the_next_agent_never_gets_the_messages_of_the_last(
    error: Exception | None,
) -> None:
    second = _Choosy([say("B")])
    second.error = error
    session = ChatSession({"A": ScriptedAgent([say("secret")]), "B": second})
    await session.send("For A only")
    choosing = asyncio.create_task(session.choose_agent("B"))
    if error is None:
        await _until(lambda: session.agent_name == "B")
        await _give_up(choosing)
        second.waits = False
    else:
        await choosing
    await session.send("Next")
    assert [m.content for m in second.inputs[0].messages] == ["Next"]


async def test_a_window_opens_a_conversation_after_it_gave_up(
    store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    kept = ChatSession(ScriptedAgent([say("One.")]), conversations=store)
    await kept.send("First")
    window = Window(
        lambda: ChatSession(ScriptedAgent([say("Two.")]), conversations=store),
        rooms=Rooms(),
    )
    window.arrive("page")
    asked, go, load = threading.Event(), threading.Event(), store.load

    def slow(*args: Any, **options: Any) -> Any:
        asked.set()
        assert go.wait(10)
        return load(*args, **options)

    monkeypatch.setattr(store, "load", slow)
    opening = asyncio.create_task(window.open(kept.thread_id))
    await _until(asked.is_set)
    opening.cancel()
    go.set()
    await asyncio.wait({opening})
    await window.open(kept.thread_id)
    assert [getattr(i, "text", "") for i in window.items] == ["First", "One."]
    await window.send("Second")
    assert window.thread_id == kept.thread_id


async def test_a_run_that_is_cancelled_twice_ends(store: ConversationStore) -> None:
    class Stubborn(ScriptedAgent):
        waiting = asyncio.Event()
        closing = asyncio.Event()
        may_close = asyncio.Event()

        async def run(self, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
            try:
                async for event in super().run(run_input):
                    yield event
                    self.waiting.set()
                    await asyncio.sleep(60)
            finally:
                self.closing.set()
                await self.may_close.wait()

    session = ChatSession(Stubborn([say("One")]), conversations=store)
    sending = asyncio.create_task(session.send("Go"))
    await Stubborn.waiting.wait()
    sending.cancel()
    await Stubborn.closing.wait()
    sending.cancel()
    await asyncio.sleep(0.01)
    Stubborn.may_close.set()
    await asyncio.wait({sending})
    assert session.status == "idle"
    assert not store.is_held("", session.thread_id)


async def test_a_run_of_another_program_that_broke_can_be_tried_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The chat that reads it holds the conversation itself, and must not wait for itself."""
    path = tmp_path / "chats.db"

    def window(store: ConversationStore, text: str) -> Window:
        script = [say(text)]
        made = Window(
            lambda: ChatSession(ScriptedAgent(script, delay=0.01), conversations=store),
            rooms=Rooms(),
        )
        made.arrive("page")
        return made

    here, there = window(ConversationStore(path), "One."), ConversationStore(path)
    await here.send("First")
    other = window(there, "Two. " * 40)
    await other.open(here.thread_id)
    sending = asyncio.create_task(other.send("Second"))
    await _until(lambda: getattr(other.items[-1], "text", "").startswith("Two."))

    def broken(*_: Any, **__: Any) -> bool:
        raise StoreError("gone")

    monkeypatch.setattr(there, "save", broken)
    await asyncio.wait({sending})
    await here.open(here.thread_id)
    notice = here.items[-1]
    assert isinstance(notice, NoticeItem)
    assert notice.retry


async def test_a_channel_that_stops_while_it_starts() -> None:
    session = ChatSession(ScriptedAgent([say("Hi")]))
    begun, go = asyncio.Event(), asyncio.Event()

    class Slow:
        def __getattr__(self, name: str) -> Any:
            async def nothing(*_: Any) -> None:
                if name == "start":
                    begun.set()
                    await go.wait()

            return nothing

    delivery: Any = Delivery(session, Slow())  # type: ignore[arg-type]
    starting = asyncio.create_task(delivery.start())
    await begun.wait()
    stopping = asyncio.create_task(delivery.stop())
    await asyncio.sleep(0)
    go.set()
    await asyncio.gather(starting, stopping)
    assert not session._listeners


# Texts that nobody can write as UTF-8


async def test_half_of_an_emoji_does_not_break_the_chat(
    store: ConversationStore,
) -> None:
    """From the user, from a tool in this program and from a changed message."""

    @frontend_tool
    def read() -> str:
        """Read a text."""
        return "cut \ud83d"

    script = [call_frontend_tool("read"), say("One."), say("Two."), say("Three.")]
    scripted = ScriptedAgent(script)
    agent = HttpAgent("http://x/", transport=httpx.ASGITransport(app=scripted.app))
    session = ChatSession(agent, tools=[read], conversations=store)
    await session.send("half \ud83d")
    await session.send("whole")
    question = [i for i in session.items if getattr(i, "role", "") == "user"][-1]
    await session.edit(question.id, "again \ud83d")
    assert _last(session).text == "Three."
    sent = scripted.inputs[-1].model_dump_json()
    assert "half \ufffd" in sent
    assert "cut \ufffd" in sent
    assert "again \ufffd" in sent
    assert len(store.list_conversations()) == 1


async def test_a_header_that_cannot_be_sent_is_a_notice() -> None:
    """It names the header, and never its value."""
    agent = HttpAgent(
        "http://x/",
        headers=lambda: {"X-User": "Zo\u00eb"},
        transport=httpx.ASGITransport(app=ScriptedAgent([say("Hi")]).app),
    )
    session = ChatSession(agent)
    await session.send("Hi")
    notice = session.items[-1]
    assert isinstance(notice, NoticeItem)
    assert "X-User" in notice.text
    assert "Zo" not in notice.text


async def test_a_click_that_is_given_up_after_another_program_answered(
    store: ConversationStore, tmp_path: Path
) -> None:
    session = ChatSession(ScriptedAgent([ask_approval("delete")]), conversations=store)
    await session.send("Delete it")
    other = ChatSession(
        ScriptedAgent([[finish_tool("ok"), say("Done there.")]]),
        conversations=ConversationStore(tmp_path / "chats.db"),
    )
    await other.open(session.thread_id)
    await other.interact(
        Interaction(item_id=other._open_approvals()[0].id, widget_id="deny")
    )
    slow = _Slow("item_removed")
    session.add_listener(slow)
    question = session._open_approvals()[0]
    click = asyncio.create_task(
        session.interact(Interaction(item_id=question.id, widget_id="approve"))
    )
    await slow.reached.wait()
    await _give_up(click)
    assert (session.status, session._open_approvals()) == ("idle", [])
    assert slow.statuses[-1] == "idle"


async def test_a_rating_that_is_given_up_shows_the_question_of_another_program(
    store: ConversationStore, tmp_path: Path
) -> None:
    session = ChatSession(ScriptedAgent([say("One.")]), conversations=store)
    await session.send("First")
    other = ChatSession(
        ScriptedAgent([ask_approval("delete")]),
        conversations=ConversationStore(tmp_path / "chats.db"),
    )
    await other.open(session.thread_id)
    await other.send("Delete it")
    slow = _Slow("item_removed")
    session.add_listener(slow)
    rating = asyncio.create_task(session.rate(_last(session).id, "up"))
    await slow.reached.wait()
    await _give_up(rating)
    assert (session.status, len(session._open_approvals())) == ("waiting", 1)
    assert slow.statuses[-1] == "waiting"


async def test_a_window_that_gives_up_leaves_the_conversation_to_the_next(
    store: ConversationStore,
) -> None:
    """The second window has entered it while the first one still opened it."""
    kept = ChatSession(ScriptedAgent([say("One.")]), conversations=store)
    await kept.send("First")
    gate = asyncio.Event()

    class Slow(ScriptedAgent):
        async def get_capabilities(self) -> AgentCapabilities | None:
            await gate.wait()
            return None

    rooms = Rooms()
    first, second, third = (
        Window(lambda: ChatSession(Slow([]), conversations=store), rooms=rooms)
        for _ in range(3)
    )
    for window in (first, second, third):
        window.arrive("page")
    opening = asyncio.create_task(first.open(kept.thread_id))
    await _until(lambda: rooms.find(store, "", kept.thread_id))
    following = asyncio.create_task(second.open(kept.thread_id))
    await _until(lambda: second.thread_id == kept.thread_id)
    opening.cancel()
    gate.set()
    await asyncio.wait({opening, following})
    await third.open(kept.thread_id)
    assert third.shown is second.shown
    assert [i.text for i in second.items] == ["First", "One."]  # type: ignore[attr-defined]


async def test_a_window_that_gives_up_shows_one_whole_conversation(
    store: ConversationStore,
) -> None:
    kept = ChatSession(ScriptedAgent([say("Old.")]), conversations=store)
    await kept.send("First")
    agent = ScriptedAgent([say("One."), say("Two.")])
    window = Window(lambda: ChatSession(agent, conversations=store), rooms=Rooms())
    window.arrive("page")
    await window.send("Here")
    slow = _Slow("item_removed")
    window.add_listener(slow)
    slow.shown = list(window.items)
    opening = asyncio.create_task(window.open(kept.thread_id))
    await slow.reached.wait()
    await _give_up(opening)
    assert slow.shown == window.items
    await window.send("Again")
    assert slow.shown == window.items
    assert _last(window).text == "Two."


async def test_a_deleted_conversation_leaves_the_screen_in_any_case(
    store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = ChatSession(ScriptedAgent([say("One.")]), conversations=store)
    await session.send("First")
    first, delete = session.thread_id, store.delete
    begun, go = threading.Event(), threading.Event()

    def slow(*arguments: Any) -> None:
        begun.set()
        go.wait(10)
        delete(*arguments)

    monkeypatch.setattr(store, "delete", slow)
    deleting = asyncio.create_task(session.delete(first))
    await _until(begun.is_set)
    deleting.cancel()
    await asyncio.sleep(0.01)
    assert store.is_held("", first)
    go.set()
    await asyncio.wait({deleting})
    assert deleting.cancelled()
    assert (store.list_conversations(), session.items) == ([], [])
    assert not store.is_held("", first)


async def test_each_window_forgets_a_deleted_conversation(
    store: ConversationStore,
) -> None:
    rooms = Rooms()
    windows = [
        Window(
            lambda: ChatSession(ScriptedAgent([say("One.")]), conversations=store),
            rooms=rooms,
        )
        for _ in range(3)
    ]
    for window in windows:
        window.arrive("page")
    await windows[0].send("First")
    first = windows[0].thread_id
    slow = _Slow("item_removed")
    for window in windows[1:]:
        await window.open(first)
    windows[1].add_listener(slow)
    deleting = asyncio.create_task(windows[0].delete(first))
    await slow.reached.wait()
    await _give_up(deleting)
    assert [window.items for window in windows] == [[], [], []]


async def test_an_answer_that_no_run_took_does_not_look_approved(
    store: ConversationStore,
) -> None:
    session = ChatSession(ScriptedAgent([ask_approval("delete")]), conversations=store)
    await session.send("Delete it")
    question = _last(session)
    for steps in range(200):
        click = asyncio.create_task(
            session.interact(Interaction(item_id=question.id, widget_id="approve"))
        )
        for _ in range(steps):
            await asyncio.sleep(0)
        click.cancel()
        await asyncio.wait({click})
        if session._unsent or session.status == "idle":
            break
    assert [entry.status for entry in session._unsent] == ["cancelled"]
    assert question.status == "cancelled"


async def test_no_conversation_opens_while_an_answer_is_taken(
    store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer would hold its conversation, and nobody would let go of it."""
    other = ChatSession(ScriptedAgent([say("Other.")]), conversations=store)
    await other.send("Other")
    agent = ScriptedAgent([ask_approval("delete"), [finish_tool("ok"), say("Done.")]])
    session = ChatSession(agent, conversations=store)
    await session.send("Delete it")
    mine, question = session.thread_id, _last(session)
    listener = _Listener()
    listener.gate.clear()
    session.add_listener(listener)
    load, reading, go = store.load, threading.Event(), threading.Event()

    def slow(user: str, conversation_id: str, **options: Any) -> Any:
        if conversation_id == other.thread_id:
            reading.set()
            go.wait(10)
        return load(user, conversation_id, **options)

    monkeypatch.setattr(store, "load", slow)
    opening = asyncio.create_task(session.open(other.thread_id))
    await _until(reading.is_set)
    click = asyncio.create_task(
        session.interact(Interaction(item_id=question.id, widget_id="approve"))
    )
    await listener.reached.wait()
    go.set()
    await asyncio.sleep(0.05)
    listener.gate.set()
    with pytest.raises(ChatBusyError):
        await opening
    await click
    assert (session.thread_id, session.status) == (mine, "idle")
    assert not store.is_held("", mine)


async def test_stop_does_not_answer_a_conversation_that_opens(
    store: ConversationStore,
) -> None:
    """The run before still told its end when the next conversation began."""
    asking = ChatSession(ScriptedAgent([ask_approval("delete")]), conversations=store)
    await asking.send("Delete it")
    agent = ScriptedAgent([say("One."), say("Two.")])
    session = ChatSession(agent, conversations=store)
    slow = _Slow("status_changed", when="idle")
    session.add_listener(slow)
    sending = asyncio.create_task(session.send("First"))
    await slow.reached.wait()
    await session.new()
    await sending
    late = _Slow("item_added")
    session.add_listener(late)
    opening = asyncio.create_task(session.open(asking.thread_id))
    await late.reached.wait()
    await session.stop()
    await opening
    assert session.status == "waiting"
    assert len(agent.inputs) == 1


async def test_stop_while_an_item_is_shown_leaves_it_on_every_page(
    store: ConversationStore,
) -> None:
    """The second listener has not heard of the message yet when the user presses Stop."""
    agent = ScriptedAgent([say("One.")])
    session = ChatSession(agent, conversations=store)
    first, second = _Slow("item_added"), _Slow("")
    session.add_listener(first)
    session.add_listener(second)
    sending = asyncio.create_task(session.send("First"))
    await first.reached.wait()
    await session.stop()
    await sending
    assert first.shown == second.shown == session.items
    assert session.status == "idle"
    assert agent.inputs == []


async def test_a_listener_that_hangs_does_not_stop_the_stop(
    store: ConversationStore,
) -> None:
    session = ChatSession(ScriptedAgent([ask_approval("x")]), conversations=store)
    listener = _Listener()
    listener.gate.clear()
    session.add_listener(listener)

    async def hang(item: Any) -> None:
        if not listener.reached.is_set():
            listener.reached.set()
            await listener.gate.wait()

    listener.item_added = hang  # type: ignore[method-assign]
    sending = asyncio.create_task(session.send("First"))
    await listener.reached.wait()
    # The gate stays closed, so the stop has to end without it
    async with asyncio.timeout(5):
        await session.stop()
        await sending
    assert session.status == "idle"


async def test_a_call_without_its_result_does_not_run_for_ever(
    store: ConversationStore,
) -> None:
    """The agent owes the result of the call that the user approved."""
    agent = ScriptedAgent([ask_approval("delete"), say("Done.")])
    session = ChatSession(agent, conversations=store)
    await session.send("Delete it")
    question = _last(session)
    await session.interact(Interaction(item_id=question.id, widget_id="approve"))
    shown = [(i.id, getattr(i, "status", "")) for i in session.items]
    assert "running" not in dict(shown).values()
    again = ChatSession(ScriptedAgent([]), conversations=store)
    await again.open(session.thread_id)
    assert [(i.id, getattr(i, "status", "")) for i in again.items] == shown
    # A later run can still bring it
    call = next(i for i in session.items if isinstance(i, ToolItem))
    await session._complete_call(
        ToolMessage(id="late", tool_call_id=call.id, content="deleted")
    )
    assert call.status == "done"


class _Failing(_Slow):
    """Cannot draw one kind of change."""

    async def _wait(self, change: str, what: Any) -> None:
        if change == self.change and self.when in (None, getattr(what, "kind", None)):
            raise RuntimeError("the page is gone")


async def test_a_page_that_fails_gives_no_message_to_the_next_agent(
    store: ConversationStore,
) -> None:
    agents = {
        "A": ScriptedAgent([say("Secret of A.")]),
        "B": ScriptedAgent([say("Hi.")]),
    }
    session = ChatSession(agents, conversations=store)
    await session.send("For A")
    failing = _Failing("item_removed")
    session.add_listener(failing)
    with pytest.raises(RuntimeError):
        await session.choose_agent("B")
    session.remove_listener(failing)
    await session.send("For B")
    assert [m.content for m in agents["B"].inputs[0].messages] == ["For B"]


async def test_a_stopped_run_is_saved_when_the_page_fails(
    store: ConversationStore,
) -> None:
    session = ChatSession(
        ScriptedAgent([[say("One."), ask_approval("delete")]]), conversations=store
    )
    failing, slow = _Failing("item_changed", when="approval"), _Listener()
    asked = asyncio.Event()

    async def wait(item: Any) -> None:
        if item.kind == "approval":
            asked.set()
            await asyncio.sleep(0.05)

    slow.item_added = wait  # type: ignore[method-assign]
    session.add_listener(slow)
    session.add_listener(failing)
    sending = asyncio.create_task(session.send("Delete it"))
    await asked.wait()
    await session.stop()
    await sending
    again = ChatSession(ScriptedAgent([]), conversations=store)
    await again.open(session.thread_id)
    assert [i.id for i in again.items] == [i.id for i in session.items]


async def test_a_notice_with_half_of_an_emoji_is_saved(
    store: ConversationStore, caplog: pytest.LogCaptureFixture
) -> None:
    # The workers of pytest cannot pass a log with such a text on
    caplog.set_level(logging.CRITICAL, logger="ag_ui_kit")
    cards = ComponentRegistry()

    @cards.tool("find")
    def draw(item: Any) -> Any:
        raise ValueError("no card for \ud83d")

    script = [[call_tool("find", result="r"), say("One.")]]
    session = ChatSession(ScriptedAgent(script), cards=cards, conversations=store)
    await session.send("First")
    again = ChatSession(ScriptedAgent([]), conversations=store)
    await again.open(session.thread_id)
    notices = [i.text for i in again.items if isinstance(i, NoticeItem)]
    assert len(notices) == 1
    assert "\ufffd" in notices[0]


async def test_half_of_an_emoji_of_the_application_reaches_no_agent() -> None:
    """From the first state and from a function for the context."""
    scripted = ScriptedAgent([say("One.")])
    session = ChatSession(
        HttpAgent("http://x/", transport=httpx.ASGITransport(app=scripted.app)),
        state={"name": "cut \ud83d"},
        context={"page": lambda: "half \ud83d"},
    )
    await session.send("First")
    assert _last(session).text == "One."
    sent = scripted.inputs[0].model_dump_json()
    assert "cut \ufffd" in sent
    assert "half \ufffd" in sent


async def _with_a_form(store: ConversationStore, path: Path) -> ChatSession:
    """Return a chat with a box, behind which another program wrote a message."""
    shop, place = "https://example.com/shop/v1", {"surfaceId": "s"}
    parts = [
        {"id": "root", "component": "Card", "widgets": ["n"]},
        {"id": "n", "component": "Input", "label": "Name"},
    ]
    operations = [
        {"version": "1.0", "createSurface": place | {"catalogId": shop}},
        {"version": "1.0", "updateComponents": place | {"components": parts}},
    ]
    form = show_activity("a2ui-surface", {"a2ui_operations": operations})
    a2ui = A2UI(catalog=Catalog(id=shop))
    session = ChatSession(
        ScriptedAgent([[form, say("One.")]]), a2ui=a2ui, conversations=store
    )
    await session.send("First")
    other = ChatSession(
        ScriptedAgent([say("Two.")]), conversations=ConversationStore(path), a2ui=a2ui
    )
    await other.open(session.thread_id)
    await other.send("Second")
    return session


def _typed(session: ChatSession) -> tuple[str, str, Any]:
    item = next(i for i in session.items if i.card is not None)
    assert item.card is not None
    (box,) = [w for w in item.card.widgets if isinstance(w, Input)]
    return item.id, box.id, box.value


@pytest.mark.parametrize("is_reading", [False, True])
async def test_a_typed_value_survives_a_change_of_another_program(
    store: ConversationStore, tmp_path: Path, is_reading: bool
) -> None:
    session = await _with_a_form(store, tmp_path / "chats.db")
    reading = None
    if is_reading:
        slow = _Slow("item_removed")
        session.add_listener(slow)
        reading = asyncio.create_task(session._look_again())
        await slow.reached.wait()
        slow.change = ""
    item_id, box_id, _ = _typed(session)
    await session.interact(
        Interaction(
            item_id=item_id, widget_id=box_id, value="Ada", values={box_id: "Ada"}
        )
    )
    if reading is not None:
        await reading
    assert _typed(session)[2] == "Ada"
    assert "Two." in [getattr(i, "text", "") for i in session.items]
    again = ChatSession(ScriptedAgent([]), conversations=store, a2ui=session.a2ui)
    await again.open(session.thread_id)
    assert _typed(again)[2] == "Ada"


async def test_a_rating_during_the_last_save_of_a_run_is_kept(
    store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = ChatSession(
        ScriptedAgent([say("One."), say("Two.")]), conversations=store
    )
    await session.send("First")
    answer, save = _last(session), store.save
    saves: list[int] = []
    saving, go = threading.Event(), threading.Event()

    def slow_save(*arguments: Any, **options: Any) -> Any:
        saves.append(1)
        if len(saves) == 2:
            saving.set()
            go.wait(10)
        return save(*arguments, **options)

    monkeypatch.setattr(store, "save", slow_save)
    sending = asyncio.create_task(session.send("Second"))
    await _until(saving.is_set)
    slow = _Slow("item_changed")
    session.add_listener(slow)
    rating = asyncio.create_task(session.rate(answer.id, "up"))
    await slow.reached.wait()
    go.set()
    await asyncio.gather(sending, rating)
    again = ChatSession(ScriptedAgent([]), conversations=store)
    await again.open(session.thread_id)
    assert next(i for i in again.items if i.id == answer.id).rating == "up"  # type: ignore[attr-defined]


async def test_a_silenced_page_stays_silent_in_a_copy(
    store: ConversationStore,
) -> None:
    session = ChatSession(ScriptedAgent([say("One.")]), conversations=store)
    await session.send("First")
    before = session.thread_id
    session._quiet_pages.add("page")
    session._revision = 99
    await session._save()
    assert session.thread_id != before
    assert "page" in session._quiet_pages
    again = ChatSession(ScriptedAgent([]), conversations=store)
    await again.open(session.thread_id)
    assert again._quiet_pages == {"page"}


async def test_an_approved_call_waits_for_the_other_question(
    store: ConversationStore,
) -> None:
    """Also when the conversation is opened again between the two answers."""
    asked = [ask_approval("one"), ask_approval("two")]
    session = ChatSession(ScriptedAgent([asked]), conversations=store)
    await session.send("Go")
    first = session._open_approvals()[0]
    await session.interact(Interaction(item_id=first.id, widget_id="approve"))
    calls = [i.status for i in session.items if isinstance(i, ToolItem)]
    again = ChatSession(ScriptedAgent([]), conversations=store)
    await again.open(session.thread_id)
    assert again.status == "waiting"
    assert [i.status for i in again.items if isinstance(i, ToolItem)] == calls
    assert "failed" not in calls


class _Posting(Channel):
    """Starts a new conversation with the first item that it posts."""

    def __init__(self, window: Window) -> None:
        self.window = window
        self.is_done = False

    async def start(self) -> None: ...

    async def stop(self) -> None: ...

    def render(self, card: Any) -> Any:
        return None

    async def post(self, item: Any) -> Any:
        if not self.is_done:
            self.is_done = True
            await self.window.new()
        return item

    async def update(self, ref: Any, item: Any) -> None: ...

    async def stream(self, ref: Any, item: Any, delta: str) -> None: ...

    async def delete(self, ref: Any) -> None: ...

    def decode_interaction(self, payload: Any) -> Any:
        return payload


def _window(rooms: Rooms, store: Any, *script: Any, **options: Any) -> Window:
    agent = ScriptedAgent([*script] or [say("One."), say("Two.")])
    window = Window(
        lambda: ChatSession(agent, conversations=store, **options), rooms=rooms
    )
    window.arrive("page")
    return window


async def test_a_channel_starts_a_conversation_in_its_own_turn(
    store: ConversationStore,
) -> None:
    window = _window(Rooms(), store)
    await window.send("First")
    channel = _Keeping(window, "post")
    async with asyncio.timeout(5):
        await Delivery(window, channel).start()
    assert window.items == channel.shown == []


async def test_a_listener_starts_a_conversation_with_a_state_card(
    store: ConversationStore,
) -> None:
    cards = ComponentRegistry()

    @cards.state("/n")
    def draw(item: Any) -> Any:
        return None

    window = _window(Rooms(), store, cards=cards, state={"n": 1})
    await window.send("First")
    first, listener = window.thread_id, _Listener()

    async def start(status: str, suggestions: list[str]) -> None:
        if window.thread_id == first:
            await window.new()

    listener.status_changed = start  # type: ignore[method-assign]
    window.add_listener(listener)
    async with asyncio.timeout(5):
        await window.tell_status()
    assert window.thread_id != first


async def test_a_change_of_conversation_that_waits_is_given_up(
    store: ConversationStore,
) -> None:
    window, held = _window(Rooms(), store), asyncio.Event()
    await window.send("First")
    first, listener = window.thread_id, _Listener()

    async def hold(status: str, suggestions: list[str]) -> None:
        held.set()
        await asyncio.sleep(60)

    listener.status_changed = hold  # type: ignore[method-assign]
    window.add_listener(listener)
    telling = asyncio.create_task(window.tell_status())
    await held.wait()
    going = asyncio.create_task(window.new())
    await asyncio.sleep(0.01)
    async with asyncio.timeout(5):
        await _give_up(going)
    assert window.thread_id == first
    await _give_up(telling)


async def test_a_failed_call_stays_failed_when_the_agent_says_so_again() -> None:
    """The agent sends back the text that the chat gave it, and calls it a result."""

    def restate(run_input: RunAgentInput) -> Any:
        messages = [message.model_copy(deep=True) for message in run_input.messages]
        for message in messages:
            if isinstance(message, ToolMessage):
                message.error = None
        again = MessagesSnapshotEvent(messages=messages)
        return [Step(lambda _: [again]), say("Went on.")]

    script: list[Any] = [[call_frontend_tool("look"), fail("broke")], restate]
    session = ChatSession(ScriptedAgent(script))
    await session.send("Go")
    await session.retry()
    calls = [i.status for i in session.items if isinstance(i, ToolItem)]
    assert calls == ["failed"]


@pytest.mark.parametrize("change", ["item_removed", "item_added", "status_changed"])
async def test_a_window_listens_after_a_page_failed(
    store: ConversationStore, change: str
) -> None:
    kept = ChatSession(ScriptedAgent([say("Old.")]), conversations=store)
    await kept.send("First")
    window = _window(Rooms(), store)
    await window.send("Mine")
    page, failing = _Slow(""), _Failing(change)
    window.add_listener(failing)
    window.add_listener(page)
    page.shown += window.items
    with pytest.raises(RuntimeError, match="the page is gone"):
        await window.open(kept.thread_id)
    window.remove_listener(failing)
    assert page.shown == window.items
    await window.send("Again")
    assert page.shown == window.items
    assert len(window.items) == 4


async def test_every_listener_hears_of_a_change_when_one_fails() -> None:
    session = ChatSession(ScriptedAgent([say("One.")]))
    failing, other = _Failing("item_added"), _Slow("")
    session.add_listener(failing)
    session.add_listener(other)
    with pytest.raises(RuntimeError, match="the page is gone"):
        await session.send("Go")
    assert other.shown == session.items
    assert other.statuses[-1] == session.status == "idle"


async def test_a_window_on_its_way_keeps_a_conversation(
    store: ConversationStore,
) -> None:
    """The window that read it is given up, while another one goes there too."""
    kept = ChatSession(ScriptedAgent([say("Old.")]), conversations=store)
    await kept.send("First")
    gate, leaving = asyncio.Event(), asyncio.Event()

    class Asking(ScriptedAgent):
        async def get_capabilities(self) -> AgentCapabilities | None:
            await gate.wait()
            return None

    rooms = Rooms()
    first = Window(lambda: ChatSession(Asking([]), conversations=store), rooms=rooms)
    first.arrive("page")
    second = Window(
        lambda: ChatSession(ScriptedAgent([]), conversations=store), rooms=rooms
    )

    async def leave() -> None:
        leaving.set()
        await gate.wait()

    second.arrive("page", before_leaving=leave)
    reading = asyncio.create_task(first.open(kept.thread_id))
    await _until(lambda: rooms.find(store, "", kept.thread_id))
    going = asyncio.create_task(second.open(kept.thread_id))
    await leaving.wait()
    await _give_up(reading)
    gate.set()
    await going
    assert not second.shown.is_deleted
    assert rooms.find(store, "", kept.thread_id) is second.shown


async def test_a_window_does_not_enter_a_deleted_conversation(
    store: ConversationStore,
) -> None:
    rooms = Rooms()
    first = _window(rooms, store)
    await first.send("First")
    gone = first.thread_id
    gate, leaving = asyncio.Event(), asyncio.Event()

    async def leave() -> None:
        leaving.set()
        await gate.wait()

    second = Window(
        lambda: ChatSession(ScriptedAgent([]), conversations=store), rooms=rooms
    )
    second.arrive("page", before_leaving=leave)
    going = asyncio.create_task(second.open(gone))
    await leaving.wait()
    await first.delete(gone)
    gate.set()
    await going
    assert second.thread_id != gone
    assert not second.shown.is_deleted
    assert second.items == []


async def test_nothing_is_sent_in_a_conversation_that_is_being_deleted(
    store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    agent = ScriptedAgent([say("One."), say("Two.")])
    session = ChatSession(agent, conversations=store)
    await session.send("First")
    delete, reached, go = store.delete, threading.Event(), threading.Event()

    def slow(*arguments: Any) -> None:
        reached.set()
        go.wait(10)
        delete(*arguments)

    monkeypatch.setattr(store, "delete", slow)
    deleting = asyncio.create_task(session.delete(session.thread_id))
    await _until(reached.is_set)
    sending, seen = asyncio.create_task(session.send("Second")), set()
    while not sending.done():
        await asyncio.sleep(0)
        seen.add(session.status)
    with pytest.raises(ChatBusyError):
        await sending
    # A page would show that a run goes on
    assert seen == {"idle"}
    go.set()
    await deleting
    assert store.list_conversations() == []
    assert session.items == []
    assert len(agent.inputs) == 1


async def test_a_stop_that_is_given_up_still_stops() -> None:
    session = ChatSession(ScriptedAgent([say("One.")]))
    listener, hangs = _Listener(), asyncio.Event()

    async def hang(item: Any) -> None:
        if item.kind == "message" and item.role == "assistant":
            hangs.set()
            await asyncio.sleep(60)

    listener.item_added = hang  # type: ignore[method-assign]
    session.add_listener(listener)
    sending = asyncio.create_task(session.send("Go"))
    await hangs.wait()
    stopping = asyncio.create_task(session.stop())
    await asyncio.sleep(0.05)
    async with asyncio.timeout(5):
        await _give_up(stopping)
        await sending
    assert session.status == "idle"
    assert not session._ends_after_telling


async def test_a_silenced_app_stays_silent(store: ConversationStore) -> None:
    """In a branch, and in a window that opens the conversation again."""
    page = show_activity("mcp-apps", {"resourceUri": "ui://shop/x", "serverId": "shop"})
    script: list[Any] = [[page, say("One.")], say("Two.")]
    apps = Apps(context_servers=["shop"])
    session = ChatSession(ScriptedAgent(script), conversations=store, apps=apps)
    await session.send("First")

    def shown(chat: ChatSession) -> Any:
        return next(i for i in chat.items if i.kind == "activity")

    session.stop_page_context(shown(session))
    await _until(lambda: not session._late_saves)
    again = ChatSession(ScriptedAgent([]), conversations=store, apps=apps)
    await again.open(session.thread_id)
    await session.branch(session.items[-1].id)
    for chat in (session, again):
        with pytest.raises(PageError, match="the user said no"):
            chat.set_page_context(shown(chat), {"content": []})


@pytest.mark.parametrize("by", ["session", "window", "a page that comes"])
async def test_a_status_told_during_an_answer_is_told_again(
    by: str, store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The page fails, so nothing but the end of the answer says that the chat waits."""
    chat: Any = _window(Rooms(), store, ask_approval("one"))
    if by == "session":
        chat = ChatSession(ScriptedAgent([ask_approval("one")]), conversations=store)
    await chat.send("Go")
    page = _Slow("")

    async def cannot(item: Any) -> None:
        raise RuntimeError("cannot draw")

    page.item_changed = cannot  # type: ignore[method-assign]
    chat.add_listener(page)
    load, reading, go = store.load, threading.Event(), threading.Event()

    def slow(*arguments: Any, **options: Any) -> Any:
        reading.set()
        go.wait(10)
        return load(*arguments, **options)

    monkeypatch.setattr(store, "load", slow)
    question = chat._open_approvals()[0]
    click = asyncio.create_task(
        chat.interact(Interaction(item_id=question.id, widget_id="approve"))
    )
    await _until(reading.is_set)
    heard = page.statuses
    if by == "a page that comes":
        channel = _Keeping()
        await Delivery(chat, channel).start()
        heard = channel.statuses
    else:
        await chat.rename(chat.thread_id, "Other")
    assert heard == ["running"]
    go.set()
    with pytest.raises(RuntimeError, match="cannot draw"):
        await click
    assert heard[-1] == chat.status == "waiting"


class _Keeping(_Posting):
    """Keeps what a page would show, and starts a conversation at one kind of change."""

    def __init__(self, window: Any = None, when: str = "") -> None:
        super().__init__(window)
        self.when = when
        self.shown: list[Any] = []
        self.statuses: list[str] = []

    async def _start(self, when: str) -> None:
        if when == self.when:
            self.when = ""
            await self.window.new()

    async def post(self, item: Any) -> Any:
        self.shown.append(item)
        await self._start("post")
        return item

    async def delete(self, ref: Any) -> None:
        self.shown.remove(ref)
        await self._start("delete")

    async def set_status(self, status: Any, suggestions: list[str]) -> None:
        self.statuses.append(status)


@pytest.mark.parametrize("when", ["post", "delete"])
async def test_a_channel_starts_a_conversation_while_another_one_opens(
    when: str, store: ConversationStore
) -> None:
    other = ChatSession(ScriptedAgent([ask_approval("pay")]), conversations=store)
    await other.send("First")
    window = _window(Rooms(), store)
    await window.send("Mine")
    channel = _Keeping(window)
    await Delivery(window, channel).start()
    channel.when = when
    async with asyncio.timeout(5):
        await window.open(other.thread_id)
        assert window.items == channel.shown == []
        assert channel.statuses[-1] == window.status == "idle"
        assert sum(window in room.windows for room in window._rooms._known) == 1
        await window.send("Again")
    assert channel.shown == window.items != []


async def _shown_twice(store: ConversationStore) -> tuple[Window, Window]:
    """Two windows that show one conversation, in the order in which they are told."""
    rooms = Rooms()
    first, second = _window(rooms, store), _window(rooms, store)
    await first.send("First")
    await second.open(first.thread_id)
    one, two = rooms._windows
    return one, two


async def test_a_page_that_fails_leaves_no_window_in_a_deleted_conversation(
    store: ConversationStore,
) -> None:
    first, second = await _shown_twice(store)
    listener = _Listener()

    async def cannot(item: Any) -> None:
        raise RuntimeError("cannot draw")

    listener.item_removed = cannot  # type: ignore[method-assign]
    first.add_listener(listener)
    gone = first.thread_id
    with pytest.raises(RuntimeError, match="cannot draw"):
        await second.delete(gone)
    for window in (first, second):
        assert window.thread_id != gone
        assert window.items == []


@pytest.mark.parametrize("what", ["fails", "is given up"])
async def test_a_window_whose_page_ends_early_shows_no_deleted_conversation(
    what: str, store: ConversationStore
) -> None:
    rooms = Rooms()
    first, second = _window(rooms, store), _window(rooms, store)
    await first.send("First")
    await second.send("Mine")
    gone = first.thread_id
    gate, leaving, inside = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def leave() -> None:
        leaving.set()
        await gate.wait()

    second.arrive("page", before_leaving=leave)
    listener = _Listener()

    async def end(item: Any) -> None:
        inside.set()
        if what == "fails":
            raise RuntimeError("cannot draw")
        await asyncio.sleep(0.02)

    listener.item_removed = end  # type: ignore[method-assign]
    second.add_listener(listener)
    going = asyncio.create_task(second.open(gone))
    await leaving.wait()
    await first.delete(gone)
    gate.set()
    await inside.wait()
    if what == "is given up":
        going.cancel()
    await asyncio.wait({going})
    assert second.thread_id != gone
    assert not second.shown.is_deleted
    assert second.items == []


async def test_all_that_a_stopped_run_left_open_ends_after_a_page_error() -> None:
    calls = [call_frontend_tool("a"), call_frontend_tool("b")]
    session = ChatSession(
        ScriptedAgent([[*calls, Step(lambda _: []), say("x " * 50)]], delay=0.005)
    )
    listener, heard = _Listener(), _Slow("")

    async def cannot(item: Any) -> None:
        if item.kind == "tool" and item.name == "a" and item.status == "failed":
            raise RuntimeError("cannot draw")

    listener.item_changed = cannot  # type: ignore[method-assign]
    session.add_listener(listener)
    session.add_listener(heard)
    sending = asyncio.create_task(session.send("Go"))
    await _until(lambda: len(session.items) >= 4)
    await session.stop()
    await sending
    assert [i.status for i in session.items if isinstance(i, ToolItem)] == [
        "failed"
    ] * 2
    assert isinstance(_last(session), NoticeItem)
    assert session.status == "idle"


@pytest.mark.parametrize("then", ["new", "open", "branch", "choose_agent"])
async def test_a_silenced_app_stays_silent_after_another_conversation(
    then: str, store: ConversationStore
) -> None:
    page = show_activity("mcp-apps", {"resourceUri": "ui://shop/x", "serverId": "shop"})
    apps = Apps(context_servers=["shop"])
    other = ChatSession(ScriptedAgent([say("Other.")]), conversations=store)
    await other.send("Other")
    agents = {"a": ScriptedAgent([[page, say("One.")]]), "b": ScriptedAgent([])}
    session = ChatSession(agents, conversations=store, apps=apps)
    await session.send("First")
    first = session.thread_id
    session.stop_page_context(next(i for i in session.items if i.kind == "activity"))
    match then:
        case "new":
            await session.new()
        case "open":
            await session.open(other.thread_id)
        case "branch":
            await session.branch(session.items[-1].id)
        case _:
            await session.choose_agent("b")
    assert session.thread_id != first
    again = ChatSession(agents, conversations=store, apps=apps)
    await again.open(first)
    app = next(i for i in again.items if i.kind == "activity")
    with pytest.raises(PageError, match="the user said no"):
        again.set_page_context(app, {"content": []})


@pytest.mark.parametrize("hangs", [False, True])
async def test_stop_at_the_end_of_a_broken_run_ends_every_call_on_the_page(
    hangs: bool,
) -> None:
    calls = [call_frontend_tool(name) for name in "abc"]
    session = ChatSession(ScriptedAgent([[*calls, fail("The line broke.")]]))
    listener, second = _Listener(), _Slow("")
    shown: dict[str, str] = {}
    ended: set[tuple[str, str]] = set()

    async def changed(item: Any) -> None:
        if item.kind == "tool" and item.status == "failed":
            listener.reached.set()
            await asyncio.sleep(60 if hangs else 0.05 * (not shown))
        shown[item.name] = item.status

    async def told(item: Any) -> None:
        ended.add((item.name, item.status))

    listener.item_changed = changed  # type: ignore[method-assign]
    second.item_changed = told  # type: ignore[method-assign]
    session.add_listener(listener)
    session.add_listener(second)
    sending = asyncio.create_task(session.send("Go"))
    await listener.reached.wait()
    async with asyncio.timeout(5):
        await session.stop()
        await asyncio.wait({sending})
    tools = [i for i in session.items if isinstance(i, ToolItem)]
    assert [i.status for i in tools] == ["failed"] * 3
    if not hangs:
        assert [shown[name] for name in "bc"] == ["failed"] * 2
        assert {(name, "failed") for name in "abc"} <= ended
    assert session.status == "idle"


async def test_every_window_lists_no_deleted_conversation_after_a_page_failed(
    store: ConversationStore,
) -> None:
    rooms = Rooms()
    first, second, third = (_window(rooms, store) for _ in range(3))
    await first.send("First")
    await third.send("Other")
    failing, heard = _Listener(), _Slow("")

    async def cannot(item: Any) -> None:
        raise RuntimeError("cannot draw")

    failing.item_removed = cannot  # type: ignore[method-assign]
    first.add_listener(failing)
    third.add_listener(heard)
    with pytest.raises(RuntimeError, match="cannot draw"):
        await second.delete(first.thread_id)
    await _until(lambda: heard.statuses)


async def test_a_page_that_fails_keeps_no_conversation_of_delete_all(
    store: ConversationStore,
) -> None:
    rooms = Rooms()
    windows = [_window(rooms, store) for _ in range(3)]

    async def cannot(item: Any) -> None:
        raise RuntimeError("cannot draw")

    for window in windows:
        await window.send("Go")
        listener = _Listener()
        listener.item_removed = cannot  # type: ignore[method-assign]
        window.add_listener(listener)
    with pytest.raises(RuntimeError, match="cannot draw"):
        await windows[0].delete_all()
    assert store.list_conversations() == []


@pytest.mark.parametrize("edits", [True, False])
async def test_a_channel_changes_an_item_that_it_posts(edits: bool) -> None:
    session = ChatSession(ScriptedAgent([say("One.")]))
    await session.send("Go")
    shown: list[Any] = []

    class Rating(_Posting):
        capabilities = dataclasses.replace(_Posting.capabilities, edits=edits)

        async def post(self, item: Any) -> Any:
            shown.append(None)
            if item.role == "assistant":
                await session.rate(item.id, "up")
            return len(shown) - 1

        async def update(self, ref: Any, item: Any) -> None:
            shown[ref] = item.rating

    await Delivery(session, Rating(_window(Rooms(), None))).start()
    assert shown == [None, "up" if edits else None]


@pytest.mark.parametrize("when", ["approval", "waiting"])
@pytest.mark.parametrize("by", ["window", "session"])
async def test_a_second_listener_shows_the_new_conversation_too(
    by: str, when: str, store: ConversationStore
) -> None:
    chat: Any = _window(Rooms(), store, ask_approval("pay"))
    if by == "session":
        chat = ChatSession(ScriptedAgent([ask_approval("pay")]), conversations=store)
    first, second = _Slow(""), _Slow("")

    async def start(change: str, what: Any) -> None:
        if when in (what, getattr(what, "kind", "")) and change != "item_removed":
            first._wait = second._wait  # type: ignore[method-assign]
            with contextlib.suppress(ChatBusyError):
                await chat.new()

    first._wait = start  # type: ignore[method-assign]
    chat.add_listener(first)
    chat.add_listener(second)
    async with asyncio.timeout(5):
        await chat.send("Go")
    assert second.shown == first.shown == chat.items
    assert second.statuses[-1] == first.statuses[-1] == chat.status


async def test_a_silenced_app_leaves_the_next_conversation_as_it_was(
    store: ConversationStore,
) -> None:
    page = show_activity("mcp-apps", {"resourceUri": "ui://shop/x", "serverId": "shop"})
    apps = Apps(context_servers=["shop"])
    other = ChatSession(ScriptedAgent([say("Other.")]), conversations=store)
    await other.send("Other")
    before = store.find(other.user, other.thread_id)
    agent = ScriptedAgent([[page, say("One.")]])
    session = ChatSession(agent, conversations=store, apps=apps)
    await session.send("First")
    session.add_listener(_Slow("item_changed"))
    session.stop_page_context(next(i for i in session.items if i.kind == "activity"))
    late = list(session._late_saves)
    await session.open(other.thread_id)
    await asyncio.wait(late)
    assert store.find(other.user, other.thread_id) == before


async def test_a_listener_starts_a_conversation_while_another_one_opens(
    store: ConversationStore,
) -> None:
    other = ChatSession(ScriptedAgent([ask_approval("pay")]), conversations=store)
    await other.send("First")
    window = _window(Rooms(), store)
    await window.send("Mine")
    page = _Slow("")
    page.shown = list(window.items)
    is_first = True

    async def start(change: str, what: Any) -> None:
        nonlocal is_first
        if change == "item_added" and is_first:
            is_first = False
            await window.new()

    page._wait = start  # type: ignore[method-assign]
    window.add_listener(page)
    async with asyncio.timeout(5):
        await window.open(other.thread_id)
    assert page.shown == window.items == []


async def test_a_second_listener_hears_of_no_item_that_is_gone() -> None:
    session = ChatSession(ScriptedAgent([say("One.")]))
    await session.send("Go")
    first, second = _Slow(""), _Slow("")
    heard = []

    async def start(item: Any) -> None:
        await session.new()

    async def hear(item: Any) -> None:
        heard.append(item)

    first.item_changed = start  # type: ignore[method-assign]
    second.item_changed = hear  # type: ignore[method-assign]
    session.add_listener(first)
    session.add_listener(second)
    await session.rate(session.items[-1].id, "up")
    assert (session.items, heard) == ([], [])


async def test_what_a_listener_starts_has_a_time_of_its_own() -> None:
    """The time of a Stop is over by then, and must not end the changes of another run."""
    other = ChatSession(ScriptedAgent([say("One.")]))
    slow = _Slow("item_added")
    shown: list[Any] = []

    async def added(item: Any) -> None:
        await asyncio.sleep(0.02)
        shown.append(item)

    slow.item_added = added  # type: ignore[method-assign]
    other.add_listener(slow)
    calls = [call_frontend_tool("a"), call_frontend_tool("b")]
    session = ChatSession(ScriptedAgent([[*calls, fail("The line broke.")]]))
    listener = _Listener()
    later: list[asyncio.Task[None]] = []

    async def go_on() -> None:
        await asyncio.sleep(1.2)
        await other.send("Go")

    async def changed(item: Any) -> None:
        if item.kind == "tool" and item.status == "failed":
            listener.reached.set()
            await asyncio.sleep(0.05)
            # Both calls fail, and one of them starts the other run
            if not later:
                later.append(asyncio.create_task(go_on()))

    listener.item_changed = changed  # type: ignore[method-assign]
    session.add_listener(listener)
    sending = asyncio.create_task(session.send("Go"))
    await listener.reached.wait()
    await session.stop()
    await asyncio.wait({sending})
    await later[-1]
    assert shown == other.items


@pytest.mark.parametrize(
    ("seconds", "pages", "count"), [(60, 2, 7), (0.2, 1, 7), (0.2, 7, 2)]
)
async def test_stop_waits_a_second_after_the_last_change_of_a_page(
    seconds: float, pages: int, count: int
) -> None:
    """Pages that hang get one second together, and slow pages hear of every call."""
    names = [f"tool{number}" for number in range(count)]
    calls = [call_frontend_tool(name) for name in names]
    session = ChatSession(ScriptedAgent([[*calls, fail("The line broke.")]]))
    reached, told = asyncio.Event(), []

    async def changed(item: Any) -> None:
        if item.kind == "tool" and item.status == "failed":
            reached.set()
            await asyncio.sleep(seconds)
            told.append(item.name)

    for _ in range(pages):
        listener = _Listener()
        listener.item_changed = changed  # type: ignore[method-assign]
        session.add_listener(listener)
    sending = asyncio.create_task(session.send("Go"))
    await reached.wait()
    start = asyncio.get_running_loop().time()
    await session.stop()
    await asyncio.wait({sending})
    assert session.status == "idle"
    if seconds == 60:
        assert asyncio.get_running_loop().time() - start < 3
    else:
        # Seven slow pages are not through with the first call when the run is cancelled
        assert [told.count(name) for name in names[1:]] == [pages] * (count - 1)


@pytest.mark.parametrize("by", ["window", "session"])
async def test_a_second_listener_hears_the_last_status_last(
    by: str, store: ConversationStore
) -> None:
    script: list[Any] = [ask_approval("pay"), [finish_tool("ok"), say("Done.")]]
    chat: Any = _window(Rooms(), store, *script)
    if by == "session":
        chat = ChatSession(ScriptedAgent(script), conversations=store)
    first, second = _Slow(""), _Slow("")

    async def answer(change: str, what: Any) -> None:
        if what == "waiting":
            (question,) = (item for item in chat.items if item.kind == "approval")
            await chat.interact(Interaction(item_id=question.id, widget_id="approve"))

    first._wait = answer  # type: ignore[method-assign]
    chat.add_listener(first)
    chat.add_listener(second)
    async with asyncio.timeout(5):
        await chat.send("Go")
    assert second.statuses[-1] == chat.status == "idle"


async def test_a_second_listener_keeps_no_suggestions_of_the_old_conversation() -> None:
    session = ChatSession(
        ScriptedAgent([say("One.")]),
        suggestions=lambda chat: ["More about it"] if chat.items else ["Start"],
    )
    first, second = _Slow(""), _Slow("")
    offered: list[list[str]] = []

    async def start(status: str, suggestions: list[str]) -> None:
        if status == "idle" and session.items:
            await session.new()

    async def keep(status: str, suggestions: list[str]) -> None:
        offered.append(suggestions)

    first.status_changed = start  # type: ignore[method-assign]
    second.status_changed = keep  # type: ignore[method-assign]
    session.add_listener(first)
    session.add_listener(second)
    async with asyncio.timeout(5):
        await session.send("Go")
    assert offered[-1] == session.suggestions == ["Start"]


@pytest.mark.parametrize("change", ["delete", "delete_all", "rename", "pin"])
async def test_other_windows_hear_of_the_list_when_the_own_page_fails(
    change: str, store: ConversationStore
) -> None:
    rooms = Rooms()
    own, other = _window(rooms, store), _window(rooms, store)
    kept = ChatSession(ScriptedAgent([say("Old.")]), conversations=store)
    await kept.send("Old")
    failing, heard = _Listener(), _Slow("")

    async def cannot(status: str, suggestions: list[str]) -> None:
        raise RuntimeError("cannot draw")

    failing.status_changed = cannot  # type: ignore[method-assign]
    own.add_listener(failing)
    other.add_listener(heard)
    work: Any = {
        "delete": lambda: own.delete(kept.thread_id),
        "delete_all": own.delete_all,
        "rename": lambda: own.rename(kept.thread_id, "New"),
        "pin": lambda: own.pin(kept.thread_id),
    }[change]
    with pytest.raises(RuntimeError, match="cannot draw"):
        await work()
    await _until(lambda: heard.statuses)


@pytest.mark.parametrize("change", ["changes", "goes away"])
async def test_a_channel_that_has_stopped_is_not_called(change: str) -> None:
    session = ChatSession(ScriptedAgent([say("One.")]))
    await session.send("Go")
    posting, called = asyncio.Event(), []

    class Leaving(_Posting):
        async def post(self, item: Any) -> Any:
            if item.role == "assistant":
                await (
                    session.rate(item.id, "up")
                    if change == "changes"
                    else session.new()
                )
                posting.set()
                await asyncio.sleep(0.05)
            return item.id

        async def update(self, ref: Any, item: Any) -> None:
            called.append("update")

        async def delete(self, ref: Any) -> None:
            called.append("delete")

    delivery = Delivery(session, Leaving(_window(Rooms(), None)))
    starting = asyncio.create_task(delivery.start())
    await posting.wait()
    await delivery.stop()
    called.clear()
    await starting
    assert called == []


@pytest.mark.parametrize("is_deleted", [False, True])
async def test_a_caller_that_is_given_up_hears_of_no_page_error(
    is_deleted: bool, store: ConversationStore, caplog: pytest.LogCaptureFixture
) -> None:
    rooms = Rooms()
    first, second = _window(rooms, store), _window(rooms, store)
    await first.send("First")
    await second.send("Mine")
    gone = first.thread_id
    gate, leaving, inside = asyncio.Event(), asyncio.Event(), asyncio.Event()

    async def leave() -> None:
        leaving.set()
        await gate.wait()

    second.arrive("page", before_leaving=leave)
    listener = _Listener()

    async def slow(item: Any) -> None:
        inside.set()
        await asyncio.sleep(0.02)

    async def cannot(status: str, suggestions: list[str]) -> None:
        if inside.is_set():
            raise RuntimeError("cannot draw")

    listener.item_removed = slow  # type: ignore[method-assign]
    listener.status_changed = cannot  # type: ignore[method-assign]
    second.add_listener(listener)
    going = asyncio.create_task(second.open(gone))
    await leaving.wait()
    if is_deleted:
        await first.delete(gone)
    gate.set()
    await inside.wait()
    await _give_up(going)
    assert "cannot draw" in caplog.text
    assert (second.thread_id == gone) is not is_deleted


@pytest.mark.parametrize("gives_up", [False, True], ids=["waits", "gives up"])
async def test_the_time_limit_of_a_listener_is_not_one_for_the_pages(
    gives_up: bool,
) -> None:
    """A listener ends a call of its own and goes on. The caller gives up later, or never."""

    class Page(_Slow):
        def __init__(self, seconds: float) -> None:
            super().__init__("item_changed")
            self.seconds = seconds
            self.changed: list[Any] = []

        async def item_changed(self, item: Any) -> None:
            await asyncio.sleep(self.seconds)
            self.changed.append(item.rating)

    class Mirror(_Slow):
        async def item_changed(self, item: Any) -> None:
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(0.02):
                    await copy.rate(_last(copy).id, item.rating)
            # Longer than the second that a page has once the caller is given up
            self.reached.set()
            await asyncio.sleep(1.2)

    copy, session = (ChatSession(ScriptedAgent([say("Hi")])) for _ in range(2))
    for chat in (copy, session):
        await chat.send("Go")
    copy.add_listener(Page(0.1))
    mirror, page = Mirror("item_changed"), Page(0.05)
    session.add_listener(mirror)
    session.add_listener(page)
    rating = asyncio.create_task(session.rate(_last(session).id, "up"))
    await mirror.reached.wait()
    if gives_up:
        await asyncio.sleep(1.1)
        rating.cancel()
    await asyncio.wait({rating})
    assert page.changed == ["up"]
    assert rating.cancelled() is gives_up
    assert gives_up or rating.exception() is None
