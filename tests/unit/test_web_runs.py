"""Tests of the runs that go on while their page is loaded again, closed or opened twice."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import BaseEvent, RunAgentInput
from nicegui import Client, ElementFilter, ui
from nicegui.testing import User, user_simulation

from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent, web
from ag_ui_kit.client.scripted import ask_approval, call_frontend_tool, say
from ag_ui_kit.client.tools import frontend_tool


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


@pytest.fixture
def store(tmp_path: Path) -> ConversationStore:
    """Return an empty store."""
    return ConversationStore(tmp_path / "chats.db")


@asynccontextmanager
async def _open(root: Callable[[], Any]) -> AsyncIterator[User]:
    """Open a page in a simulated browser."""
    async with user_simulation(root) as user:
        await user.open("/")
        yield user


async def _again(user: User) -> Client:
    """Load the page again in the same tab, and return the page before."""
    assert user.client is not None
    before = user.client
    await user.open("/")
    return before


def _send(user: User, text: str) -> None:
    """Write a message and press Enter."""
    user.find(ui.textarea).type(text).trigger("keydown.enter.exact")


def _find(user: User, name: str) -> list[Any]:
    """List the elements with a class or a name."""
    with user:
        return [
            element
            for element in ElementFilter()
            if name in element.classes or element.props.get("aria-label") == name
        ]


def _offers_to_delete(user: User, title: str) -> bool:
    """Tell whether the menu of a conversation has the entry."""
    button, _menu = _find(user, f"More: {title}")
    return any(getattr(e, "text", "") == "Delete" for e in button.descendants())


async def _until(check: Callable[[], bool]) -> None:
    """Wait until the page has what a test looks for."""
    async with asyncio.timeout(5):
        while not check():
            await asyncio.sleep(0.01)


async def test_a_reload_keeps_the_chat_of_an_application(
    store: ConversationStore,
) -> None:
    """The run goes on, and the next words come to the new page."""
    agent = Gated([say("One two.")])
    chats: list[ChatSession] = []
    async with _open(
        lambda: chats.append(web.chat(agent, conversations=store, user="ann"))
    ) as user:
        _send(user, "Go")
        await user.should_see(kind=ui.markdown, content="One")
        before = await _again(user)
        await user.should_see(kind=ui.markdown, content="One")
        # The server hears a moment later that the first page is gone
        before.delete()
        agent.go.set()
        await user.should_see(kind=ui.markdown, content="One two.")
        assert chats[1].thread_id == chats[0].thread_id
        assert len(agent.inputs) == 1


async def test_a_chat_without_a_user_ends_with_its_page() -> None:
    """Nobody can tell who opens the next page."""
    agent = Gated([say("One two.")])
    chats: list[ChatSession] = []
    async with _open(lambda: chats.append(web.chat(agent))) as user:
        _send(user, "Go")
        await user.should_see(kind=ui.markdown, content="One")
        before = await _again(user)
        await user.should_not_see(kind=ui.markdown, content="One")
        before.delete()
        await _until(lambda: chats[0]._is_closed)


async def test_a_screen_reader_waits_for_the_whole_answer() -> None:
    """The list is read as it grows, and an answer only once it is complete."""
    agent = Gated([say("One two.")])
    async with _open(lambda: web.chat(agent)) as user:
        _send(user, "Go")
        await user.should_see(kind=ui.markdown, content="One")
        (answer,) = _find(user, "agk-assistant")
        assert answer.props["aria-busy"] == "true"
        assert answer.parent_slot.parent.props["aria-live"] == "polite"
        agent.go.set()
        await user.should_see(kind=ui.markdown, content="One two.")
        assert answer.props["aria-busy"] == "false"


async def test_another_user_of_the_same_tab_starts_anew(
    store: ConversationStore,
) -> None:
    """The first one may have logged out, and the run is still theirs."""
    agent, names = Gated([say("Secret of Ann.")]), ["ann", "bob"]
    async with _open(
        lambda: web.chat(agent, conversations=store, user=names.pop(0))
    ) as user:
        _send(user, "Go")
        await user.should_see(kind=ui.markdown, content="Secret")
        await _again(user)
        await user.should_see("How can I help?")
        await user.should_not_see(kind=ui.markdown, content="Secret")
        await user.should_see("No conversations yet")
        agent.go.set()


async def test_two_chats_of_a_page_keep_apart(store: ConversationStore) -> None:
    """Each goes on with its own conversation after a reload."""
    first, second = ScriptedAgent([say("From one.")]), ScriptedAgent([say("Two.")])
    chats: list[ChatSession] = []

    def page() -> None:
        for agent in (first, second):
            chats.append(web.chat(agent, conversations=store, user="ann"))

    async with _open(page) as user:
        await chats[0].send("A")
        await chats[1].send("B")
        await _again(user)
        await _until(lambda: bool(chats[2].items and chats[3].items))
        assert [chat.thread_id for chat in chats[2:]] == [
            chat.thread_id for chat in chats[:2]
        ]


async def test_what_the_application_sent_stays(store: ConversationStore) -> None:
    """A page that starts a conversation itself is not put back to the last one."""
    agent = ScriptedAgent([say("One.")], repeat=True)
    chats: list[ChatSession] = []

    async def page() -> None:
        chats.append(web.chat(agent, conversations=store, user="ann"))
        await chats[-1].send(f"Question {len(chats)}")

    async with _open(page) as user:
        await user.should_see("Question 1")
        await _again(user)
        await user.should_see("Question 2")
        assert chats[0].thread_id != chats[1].thread_id


async def test_a_question_waits_for_the_next_page(store: ConversationStore) -> None:
    """The user closes the page, the agent asks, and a later page takes the answer."""
    agent = ScriptedAgent([ask_approval("refund"), say("Done.")])
    chats: list[ChatSession] = []
    async with _open(
        lambda: chats.append(web.chat(agent, conversations=store, user="ann"))
    ) as user:
        assert user.client is not None
        first = user.client
        first.delete()
        await chats[0].send("Refund it")
        assert user.notify.messages == []
        user.tab_id = "another tab"
        await user.open("/")
        await _until(lambda: bool(_find(user, "agk-history-waiting")))
        user.find(kind=ui.button, content="Refund it").click()
        await user.should_see("Approve")
        user.find(kind=ui.button, content="Approve").click()
        await user.should_see(kind=ui.markdown, content="Done.")


async def test_the_list_shows_what_works(store: ConversationStore) -> None:
    """Another conversation opens meanwhile, and the sign goes when the answer is there."""
    agent = Gated([say("One two."), say("Other.")])
    async with _open(lambda: web.chat(agent, conversations=store, user="ann")) as user:
        _send(user, "First")
        await user.should_see(kind=ui.markdown, content="One")
        await _until(lambda: bool(_find(user, "agk-history-running")))
        assert not _offers_to_delete(user, "First")
        user.find("New conversation").click()
        await user.should_see("How can I help?")
        assert _find(user, "agk-history-running")
        agent.go.set()
        await _until(lambda: not _find(user, "agk-history-running"))
        await _until(lambda: _offers_to_delete(user, "First"))
        await user.should_not_see(kind=ui.markdown, content="One two.")


async def test_a_tool_of_a_run_draws_on_the_new_page(store: ConversationStore) -> None:
    """The page that started the run is gone when the agent calls the tool."""

    @frontend_tool
    def tell(text: str) -> str:
        ui.notify(text)
        return "told"

    agent = Gated([[say("One two."), call_frontend_tool("tell", {"text": "Hey"})]])
    async with _open(
        lambda: web.chat(agent, conversations=store, user="ann", tools=[tell])
    ) as user:
        _send(user, "Go")
        await user.should_see(kind=ui.markdown, content="One")
        (await _again(user)).delete()
        await user.should_see(kind=ui.markdown, content="One")
        agent.go.set()
        await _until(lambda: user.notify.messages == ["Hey"])


async def test_a_tool_without_a_page_fails_no_run(store: ConversationStore) -> None:
    """Its result goes to the agent, and what it draws has no page."""

    @frontend_tool
    def tell(text: str) -> str:
        ui.notify(text)
        return "told"

    agent = Gated(
        [[say("One."), call_frontend_tool("tell", {"text": "x"})], say("Two.")]
    )
    chats: list[ChatSession] = []
    async with _open(
        lambda: chats.append(
            web.chat(agent, conversations=store, user="ann", tools=[tell])
        )
    ) as user:
        _send(user, "Go")
        await user.should_see(kind=ui.markdown, content="One.")
        assert user.client is not None
        user.client.delete()
        agent.go.set()
        await _until(lambda: chats[0].status == "idle")
        assert chats[0].messages[-2].content == "told"
        assert chats[0].messages[-1].content == "Two."


@pytest.mark.parametrize("limit", [-1, float("nan")])
def test_a_limit_below_zero_is_refused(limit: float) -> None:
    """Both entry points say so before they draw anything."""
    for entry in (web.chat, web.run):
        with pytest.raises(ValueError, match="keep_running"):
            entry(ScriptedAgent([]), keep_running=limit)
