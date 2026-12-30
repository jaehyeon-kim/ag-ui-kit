"""Tests of the runs that go on without their page, and of several windows on one of them."""

import asyncio
import inspect
from collections.abc import AsyncIterator, Callable
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import BaseEvent, RunAgentInput

from ag_ui_kit import (
    ChatBusyError,
    ChatSession,
    ConversationStore,
    Interaction,
    ScriptedAgent,
    StoreError,
    frontend_tool,
)
from ag_ui_kit.client.agent import HttpAgent
from ag_ui_kit.client.errors import PageError
from ag_ui_kit.client.items import ApprovalItem, MessageItem
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_frontend_tool,
    fail,
    report_usage,
    say,
)
from ag_ui_kit.client.window import _FUNCTIONS, Rooms, Window
from ag_ui_kit.models import Card, Option, Select


@pytest.fixture
def store(tmp_path: Path) -> ConversationStore:
    """Return an empty store."""
    return ConversationStore(tmp_path / "chats.db")


class Gated(ScriptedAgent):
    """Says one word, and the rest once `go` is set."""

    def __init__(self, *args: Any, **options: Any) -> None:
        """Start with the gate closed."""
        super().__init__(*args, **options)
        self.go = asyncio.Event()

    async def run(self, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
        """Wait at the first piece of text."""
        async for event in super().run(run_input):
            yield event
            if event.type == "TEXT_MESSAGE_CONTENT":
                await self.go.wait()


class Page:
    """Keeps what a page would show, and complains when a change does not fit."""

    def __init__(self, window: Window) -> None:
        """Show the window."""
        self.window = window
        self.items: list[Any] = []
        self.texts: dict[str, str] = {}
        self.status = ""
        self.news: list[tuple[str, str]] = []
        self.is_broken = False

    async def open(self) -> None:
        """Follow the window, as the delivery of a channel does."""
        self.window.arrive(
            self, on_news=lambda chat, news: self.news.append((chat.thread_id, news))
        )
        self.window.add_listener(self)
        for item in self.window.items:
            await self.item_added(item)

    def close(self) -> None:
        """Go away, as a page of a browser does."""
        self.window.remove_listener(self)
        self.window.depart(self)

    def shown(self) -> list[str]:
        """Return the text of each message on the page."""
        return [self.texts[i.id] for i in self.items if isinstance(i, MessageItem)]

    async def item_added(self, item: Any) -> None:
        """Show an item."""
        if self.is_broken:
            raise RuntimeError("no page")
        assert item not in self.items
        self.items.append(item)
        self.texts[item.id] = getattr(item, "text", "")

    async def item_changed(self, item: Any) -> None:
        """Draw an item again."""
        assert item in self.items
        self.texts[item.id] = getattr(item, "text", "")

    async def text_added(self, item: Any, delta: str) -> None:
        """Add a piece of text."""
        assert item in self.items
        self.texts[item.id] += delta

    async def item_removed(self, item: Any) -> None:
        """Take an item away."""
        self.items.remove(item)

    async def status_changed(self, status: str, suggestions: list[str]) -> None:
        """Keep the status."""
        self.status = status


async def _page(agent: Any, rooms: Rooms, **options: Any) -> Page:
    """Open a page with a window of its own."""
    own = {
        name: options.pop(name)
        for name in ("keep_running", "goes_on")
        if name in options
    }
    page = Page(Window(lambda: ChatSession(agent, **options), rooms=rooms, **own))
    await page.open()
    return page


async def _until(check: Callable[[], bool]) -> None:
    """Wait until something is so."""
    async with asyncio.timeout(5):
        while not check():
            await asyncio.sleep(0.005)


async def _begin(page: Page, text: str = "Go") -> asyncio.Task[None]:
    """Send a message, and return once the first word is there."""
    run = asyncio.create_task(page.window.send(text))
    await _until(lambda: len(page.shown()) == 2 and bool(page.shown()[1]))
    return run


async def _statuses(window: Window) -> dict[str, str]:
    """Return what each conversation of the list does."""
    return {entry.title: entry.status for entry in await window.list_conversations()}


async def test_a_run_goes_on_without_its_page(store: ConversationStore) -> None:
    """The file has the whole answer, and nothing holds the conversation any more."""
    agent, rooms = Gated([say("One two.")]), Rooms()
    page = await _page(agent, rooms, conversations=store, user="ann", keep_running=60)
    run, thread = await _begin(page), page.window.thread_id
    page.close()
    assert rooms.find(store, "ann", thread) in rooms._kept
    agent.go.set()
    await run
    assert rooms._kept == set()
    later = await _page(agent, rooms, conversations=store, user="ann")
    await later.window.open(thread)
    assert later.shown() == ["Go", "One two."]


async def test_a_page_that_comes_back_sees_the_rest_arrive() -> None:
    """A reload draws what is there, and the next words come to the new page."""
    agent = Gated([say("One two.")])
    page = await _page(agent, Rooms())
    run = await _begin(page)
    page.close()
    again = Page(page.window)
    await again.open()
    assert again.shown() == ["Go", "One"]
    agent.go.set()
    await run
    assert (again.shown(), again.status) == (["Go", "One two."], "idle")


async def test_a_second_window_follows_the_same_answer(
    store: ConversationStore,
) -> None:
    """It gets each word as it arrives, and its Stop ends the run for both."""
    agent, rooms = Gated([say("One two three.")]), Rooms()
    first = await _page(agent, rooms, conversations=store)
    second = await _page(agent, rooms, conversations=store)
    run = await _begin(first)
    await second.window.open(first.window.thread_id)
    assert (second.shown(), second.status) == (["Go", "One"], "running")
    await second.window.stop()
    await run
    for page in (first, second):
        assert page.status == "idle"
        assert page.items[-1].text == "Stopped"


async def test_both_windows_can_write(store: ConversationStore) -> None:
    """There is one conversation, and no copy of it."""
    rooms = Rooms()
    agent = ScriptedAgent([say("One."), say("Two.")])
    first = await _page(agent, rooms, conversations=store)
    await first.window.send("A")
    second = await _page(agent, rooms, conversations=store)
    await second.window.open(first.window.thread_id)
    await second.window.send("B")
    assert first.shown() == second.shown() == ["A", "One.", "B", "Two."]
    assert len(await first.window.list_conversations()) == 1


async def test_two_users_never_see_the_run_of_each_other(
    store: ConversationStore,
) -> None:
    """The id of a conversation is no key to it."""
    agent, rooms = Gated([say("Secret of Ann.")]), Rooms()
    ann = await _page(agent, rooms, conversations=store, user="ann")
    bob = await _page(agent, rooms, conversations=store, user="bob")
    run = await _begin(ann)
    with pytest.raises(StoreError):
        await bob.window.open(ann.window.thread_id)
    assert await bob.window.list_conversations() == []
    agent.go.set()
    await run
    assert (bob.items, bob.news) == ([], [])


async def test_another_conversation_while_one_answers(store: ConversationStore) -> None:
    """The run goes on, the list says so, and its answer does not come to the wrong place."""
    agent, rooms = Gated([say("One two."), say("Other.")]), Rooms()
    page = await _page(agent, rooms, conversations=store)
    run, thread = await _begin(page, "First"), page.window.thread_id
    await page.window.new()
    assert (page.items, page.status) == ([], "idle")
    assert await _statuses(page.window) == {"First": "running"}
    agent.go.set()
    await run
    assert page.items == []
    assert page.news == [(thread, "done")]
    await page.window.send("Second")
    assert page.shown() == ["Second", "Other."]
    assert await _statuses(page.window) == {"First": "idle", "Second": "idle"}
    await page.window.open(thread)
    assert page.shown() == ["First", "One two."]


async def test_without_a_store_a_run_is_not_left() -> None:
    """Nothing would lead back to it."""
    agent = Gated([say("One two.")])
    page = await _page(agent, Rooms())
    run = await _begin(page)
    with pytest.raises(ChatBusyError):
        await page.window.new()
    agent.go.set()
    await run


async def test_an_approval_waits_while_no_page_is_open(
    store: ConversationStore,
) -> None:
    """A page that opens later shows the question, and takes the answer."""
    rooms = Rooms()
    agent = ScriptedAgent([ask_approval("refund"), say("Done.")])
    page = await _page(agent, rooms, conversations=store)
    sending = asyncio.create_task(page.window.send("Refund it"))
    await asyncio.sleep(0)
    thread = page.window.thread_id
    page.close()
    await sending
    later = await _page(agent, rooms, conversations=store)
    assert await _statuses(later.window) == {"Refund it": "waiting"}
    await later.window.open(thread)
    (question,) = [i for i in later.items if isinstance(i, ApprovalItem)]
    assert later.status == "waiting"
    await later.window.interact(Interaction(item_id=question.id, widget_id="approve"))
    assert later.shown() == ["Refund it", "Done."]


async def test_a_run_that_nobody_looks_at_ends(store: ConversationStore) -> None:
    """The limit counts from when the last page has gone, and the chat says why."""
    agent, rooms = Gated([say("One two.")]), Rooms()
    page = await _page(agent, rooms, conversations=store, keep_running=0.05)
    run, thread = await _begin(page), page.window.thread_id
    await asyncio.sleep(0.1)
    assert page.status == "running"
    page.close()
    await run
    later = await _page(agent, rooms, conversations=store)
    await later.window.open(thread)
    assert "nobody" in later.items[-1].text


async def test_a_page_that_comes_back_in_time_keeps_the_run() -> None:
    """Its clock starts again with the next page that goes."""
    agent = Gated([say("One two.")])
    page = await _page(agent, Rooms(), keep_running=0.1)
    run = await _begin(page)
    page.close()
    again = Page(page.window)
    await again.open()
    await asyncio.sleep(0.2)
    assert again.window.status == "running"
    agent.go.set()
    await run
    assert again.shown() == ["Go", "One two."]


async def test_a_window_that_does_not_go_on_ends_with_its_page() -> None:
    """The page of an application that names no user."""
    agent = Gated([say("One two.")])
    page = await _page(agent, Rooms(), goes_on=False)
    run = await _begin(page)
    page.close()
    async with asyncio.timeout(1):
        await run
    assert page.window._is_closed


async def test_an_error_of_a_page_that_only_looks(store: ConversationStore) -> None:
    """It does not end the run of the one who asked."""
    agent, rooms = Gated([say("One two.")], repeat=True), Rooms()
    first = await _page(agent, rooms, conversations=store)
    run = await _begin(first, "First")
    second = await _page(agent, rooms, conversations=store)
    await second.window.open(first.window.thread_id)
    second.is_broken = True
    agent.go.set()
    await run
    await first.window.regenerate(first.items[-1].id)
    assert first.shown() == ["First", "One two."]
    assert first.status == "idle"


async def test_waiting_messages_come_back_when_the_user_leaves(
    store: ConversationStore,
) -> None:
    """After a run that failed, they follow the user into the box of the next chat."""
    agent, rooms = Gated([[say("One two."), fail("no")]]), Rooms()
    page = await _page(agent, rooms, conversations=store)
    run = await _begin(page)
    await page.window.send_later("And then?")
    agent.go.set()
    await run
    await page.window.new()
    assert page.window.take_waiting().text == "And then?"
    assert page.window.take_waiting().text == ""


async def test_waiting_messages_go_to_the_one_who_acted(
    store: ConversationStore,
) -> None:
    """Two pages would otherwise put them into two boxes."""
    agent, rooms = Gated([[say("One two."), fail("no")]]), Rooms()
    first = await _page(agent, rooms, conversations=store)
    second = await _page(agent, rooms, conversations=store)
    run = await _begin(first)
    await second.window.open(first.window.thread_id)
    await first.window.send_later("And then?")
    agent.go.set()
    await run
    assert second.window.take_waiting().text == ""
    assert first.window.take_waiting().text == "And then?"


async def test_a_deleted_conversation_leaves_every_window(
    store: ConversationStore,
) -> None:
    """The other window starts a new one, and does not write the old one again."""
    rooms = Rooms()
    first = await _page(ScriptedAgent([say("One.")]), rooms, conversations=store)
    await first.window.send("A")
    second = await _page(ScriptedAgent([say("Two.")]), rooms, conversations=store)
    await second.window.open(first.window.thread_id)
    await second.window.delete(first.window.thread_id)
    assert first.items == second.items == []
    assert first.window.thread_id != second.window.thread_id
    await second.window.send("B")
    assert await _statuses(first.window) == {"B": "idle"}


async def test_a_running_conversation_is_not_deleted(store: ConversationStore) -> None:
    """Its run would write it again, also when the user looks at another one."""
    agent, rooms = Gated([say("One two.")]), Rooms()
    page = await _page(agent, rooms, conversations=store)
    run, thread = await _begin(page), page.window.thread_id
    await page.window.new()
    with pytest.raises(ChatBusyError):
        await page.window.delete(thread)
    agent.go.set()
    await run
    await page.window.delete(thread)
    assert await page.window.list_conversations() == []


async def test_a_run_uses_the_functions_of_the_page_that_acts(
    store: ConversationStore,
) -> None:
    """A tool closes over the page of its user, so the last page brings its own."""
    called: list[str] = []

    def tool_of(page: str) -> Any:
        @frontend_tool
        def tell(text: str) -> str:
            called.append(page)
            return "told"

        return tell

    call = [call_frontend_tool("tell", {"text": "x"})]
    agent = ScriptedAgent([call, say("A."), call, say("B.")])
    rooms = Rooms()
    first = await _page(agent, rooms, conversations=store, tools=[tool_of("first")])
    second = await _page(agent, rooms, conversations=store, tools=[tool_of("second")])
    await first.window.send("One")
    await second.window.open(first.window.thread_id)
    await second.window.send("Two")
    assert called == ["first", "second"]


async def test_a_run_finds_the_page_that_took_the_place_of_its_own() -> None:
    """A front-end tool then draws on a page that is there."""
    inside: list[str] = []

    class On:
        def __init__(self, name: str) -> None:
            self.name = name

        def __enter__(self) -> None:
            inside.append(self.name)

        def __exit__(self, *_: object) -> None:
            pass

    window = Window(lambda: ChatSession(ScriptedAgent([])), rooms=Rooms())
    window.arrive("old", inside=lambda: On("old"))
    window.arrive("new", inside=lambda: On("new"))
    window._act()
    window.depart("new")
    with window._room._inside():
        assert inside == ["old"]
    window.arrive("last", inside=nullcontext)
    window.depart("old")
    with window._room._inside():
        assert inside == ["old"]


async def test_an_action_opens_another_conversation(store: ConversationStore) -> None:
    """A function of the application gets the window, so its page follows."""

    async def start_over(interaction: Interaction, session: ChatSession) -> None:
        await session.new()

    agent, rooms = ScriptedAgent([say("One.")]), Rooms()
    page = await _page(agent, rooms, conversations=store, actions={"again": start_over})
    await page.window.send("A")
    await page.window.interact(Interaction(item_id="", widget_id="again"))
    assert page.items == []
    assert await _statuses(page.window) == {"A": "idle"}


async def test_another_agent_while_one_answers() -> None:
    """Without a store too, because the choice of the agent leads back."""
    slow = Gated([say("One two.")])
    page = await _page({"Slow": slow, "Other": ScriptedAgent([say("Hi.")])}, Rooms())
    run = await _begin(page)
    await page.window.choose_agent("Other")
    await page.window.send("Hello")
    assert page.shown() == ["Hello", "Hi."]
    slow.go.set()
    await run
    await page.window.choose_agent("Slow")
    assert page.shown() == ["Go", "One two."]


async def test_what_another_program_added_is_shown(store: ConversationStore) -> None:
    """Opening the conversation again reads the file, as in a chat without windows."""
    page = await _page(ScriptedAgent([say("One.")]), Rooms(), conversations=store)
    await page.window.send("A")
    other = ChatSession(
        ScriptedAgent([say("Two.")]), conversations=ConversationStore(store.path)
    )
    await other.open(page.window.thread_id)
    await other.send("B")
    await page.window.open(page.window.thread_id)
    assert page.shown() == ["A", "One.", "B", "Two."]


async def test_a_closed_window_ends_the_runs_that_it_left(
    store: ConversationStore,
) -> None:
    """A program such as the terminal ends with it, and the file keeps what has come."""
    agent, rooms = Gated([say("One two.")]), Rooms()
    page = await _page(agent, rooms, conversations=store)
    run, thread = await _begin(page), page.window.thread_id
    await page.window.new()
    async with asyncio.timeout(1):
        await page.window.close()
        await run
    later = ChatSession(agent, conversations=store)
    await later.open(thread)
    assert [i.text for i in later.items if isinstance(i, MessageItem)] == ["Go", "One"]


def test_every_option_of_a_session_is_taken_or_stays() -> None:
    """A new option has to say whether each page brings its own."""
    taken = {
        "cards": "cards",
        "components": "components",
        "tools": "_tools",
        "suggestions": "_suggest",
        "context": "_context",
        "actions": "_actions",
        "labels": "labels",
        "message_actions": "message_actions",
        "on_rating": "on_rating",
        "on_error": "_on_error",
        "attachments": "attachments",
        "commands": "_commands",
        "a2ui": "a2ui",
        "apps": "apps",
        "media": "media",
        "on_usage": "_on_usage",
        "show_usage": "show_usage",
    }
    # They belong to the conversation, or to what the user chose for it
    stays = {
        "agent",
        "title",
        "state",
        "headers",
        "conversations",
        "user",
        "inspector",
        "settings",
        "forwarded_props",
    }
    parameters = set(inspect.signature(ChatSession.__init__).parameters) - {"self"}
    assert parameters == set(taken) | stays
    assert set(_FUNCTIONS) == {*taken.values(), "_drawing"}


# What a window does with the settings, the tokens, the headers and the apps


def _models() -> Card:
    """Return a choice of the model."""
    options = [Option(label=name, value=name) for name in ("small", "large")]
    return Card(widgets=[Select(id="model", label="Model", options=options)])


async def test_a_new_conversation_keeps_the_chosen_settings(
    store: ConversationStore,
) -> None:
    """Who chose a model wants it for the next question too, and an old one has its own."""
    agent, rooms = ScriptedAgent([say("One.")], repeat=True), Rooms()
    page = await _page(
        agent, rooms, conversations=store, user="ann", settings=_models()
    )
    window = page.window
    await window.send("Go")
    first, before = window.thread_id, window.settings
    await window.new()
    await window.set_settings({"model": "large"})
    await window.send("Go")
    await window.new()
    assert window.settings == {"model": "large"}
    await window.open(first)
    assert window.settings == before != {"model": "large"}


async def test_the_apps_save_their_work_before_the_window_leaves(
    store: ConversationStore,
) -> None:
    """Each page of the window is asked while the first conversation is still open."""
    agent, rooms = ScriptedAgent([say("One.")], repeat=True), Rooms()
    page = await _page(agent, rooms, conversations=store, user="ann")
    window, asked = page.window, []

    async def save() -> None:
        await asyncio.sleep(0)
        asked.append(window.thread_id)

    window.arrive(page, before_leaving=save)
    await window.send("Go")
    first = window.thread_id
    await window.new()
    second = window.thread_id
    await window.open(first)
    await window.open(first)
    assert asked == [first, second]


async def test_the_application_gets_the_window_with_the_tokens() -> None:
    """As its other functions do, so it can send a message to the chat that the user sees."""
    heard: list[tuple[int | None, object]] = []
    agent = ScriptedAgent([[say("One."), report_usage(5, 1)]])
    page = await _page(
        agent,
        Rooms(),
        on_usage=lambda usage, chat: heard.append((usage.total_tokens, chat)),
    )
    await page.window.send("Go")
    assert heard == [(6, page.window)]


async def test_a_function_of_headers_gets_the_conversation_that_sends(
    store: ConversationStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The conversations of a window share the agent, also while two of them run."""
    asked: list[tuple[str, str]] = []
    go = asyncio.Event()

    async def run(
        self: HttpAgent, run_input: RunAgentInput
    ) -> AsyncIterator[BaseEvent]:
        for _ in range(2):
            headers: Any = self._ask_headers
            asked.append((run_input.thread_id, headers()["thread"]))
            if len(asked) == 1:
                await go.wait()
        async for event in ScriptedAgent([say("One.")]).run(run_input):
            yield event

    monkeypatch.setattr(HttpAgent, "run", run)
    page = await _page(
        "http://agent.test/",
        Rooms(),
        conversations=store,
        user="ann",
        headers=lambda chat: {"thread": chat.thread_id},
    )
    window = page.window
    one = window.thread_id
    first = asyncio.create_task(window.send("Go"))
    await _until(lambda: bool(asked))
    await window.new()
    two = window.thread_id
    await window.send("Go")
    go.set()
    await first
    assert asked == [(one, one), (two, two), (two, two), (one, one)]


async def test_a_copy_of_a_conversation_counts_only_its_own_tokens(
    store: ConversationStore,
) -> None:
    """The tokens of the first one were not used twice."""
    agent = ScriptedAgent([[say("One."), report_usage(5, 1)]], repeat=True)
    page = await _page(agent, Rooms(), conversations=store, user="ann")
    window = page.window
    await window.send("Go")
    answer = next(i for i in window.items if getattr(i, "role", "") == "assistant")
    await window.branch(answer.id)
    assert window.usage.total_tokens is None
    await window.send("Go")
    assert window.usage.total_tokens == 6


async def test_a_conversation_without_a_store_goes_when_nobody_sees_it() -> None:
    """Nothing leads back to the message that waits."""
    rooms = Rooms()
    agent = Gated([[say("One Two"), fail("broken")]])
    page = await _page(agent, rooms)
    run = await _begin(page)
    await page.window.send_later("Next")
    page.close()
    agent.go.set()
    await asyncio.wait({run})
    assert page.window.waiting
    assert not rooms._kept


async def test_waiting_messages_do_not_stay_for_ever(store: ConversationStore) -> None:
    """The limit of a run is their limit too."""
    rooms = Rooms()
    agent = Gated([[say("One Two"), fail("broken")]])
    page = await _page(agent, rooms, conversations=store, keep_running=0.05)
    run = await _begin(page)
    await page.window.send_later("Next")
    agent.go.set()
    await asyncio.wait({run})
    page.close()
    assert rooms._kept
    await _until(lambda: not rooms._kept)


async def test_an_app_of_the_agent_is_not_the_user(store: ConversationStore) -> None:
    """What an app does in one window leaves the functions of the other one in place."""
    rooms = Rooms()
    agent = Gated([say("One Two")])
    first = await _page(agent, rooms, conversations=store)
    run = await _begin(first)
    second = await _page(agent, rooms, conversations=store)
    await second.window.open(first.window.thread_id)
    room = first.window.shown
    assert room.acting is first.window
    with pytest.raises(PageError):
        second.window.set_page_context(second.window.items[-1], {})
    assert room.acting is first.window
    agent.go.set()
    await run
