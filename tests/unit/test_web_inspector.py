"""Tests of the inspector on a page."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction

from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent, check_stream, web
from ag_ui_kit.client.scripted import call_tool, fail, say, set_state

HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }}"


@asynccontextmanager
async def _open(*runs: Any, **options: Any) -> AsyncIterator[tuple[User, ChatSession]]:
    """Open a page with a chat in a simulated browser."""
    chats: list[ChatSession] = []
    agent = ScriptedAgent(runs)
    async with user_simulation(
        lambda: chats.append(web.chat(agent, **options))
    ) as user:
        await user.open("/")
        yield user, chats[0]


def _named(user: User, name: str) -> list[Any]:
    """List the elements that a screen reader calls by a name."""
    with user:
        return [e for e in ElementFilter() if e.props.get("aria-label") == name]


def _texts(user: User, name: str) -> list[str]:
    """List the texts of the labels with a class."""
    with user:
        labels = [e for e in ElementFilter(kind=ui.label) if name in e.classes]
        return [label.text for label in labels]


async def _until(check: Callable[[], bool]) -> None:
    """Wait until the page has what a test looks for."""
    for _ in range(300):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("the page did not change")


def _press(user: User, name: str) -> None:
    (button,) = (e for e in _named(user, name) if isinstance(e, ui.button))
    UserInteraction(user, {button}, None).click()


async def test_off_by_default() -> None:
    """A visitor of the page finds no way to the events."""
    async with _open(say("Hello")) as (user, session):
        await session.send("Hi")
        assert _named(user, "Inspector") == []


async def test_the_events_the_tools_and_the_state() -> None:
    """The panel follows the chat while it is open."""
    async with _open(
        [set_state({"orders": 3}), call_tool("list_orders", result=[])],
        fail("no model"),
        inspector=True,
    ) as (user, session):
        _press(user, "Inspector")
        await user.should_see("No events yet. Send a message.")
        await session.send("Go")
        await _until(lambda: "RUN_FINISHED" in _texts(user, "agk-inspector-type"))
        await session.send("Go")
        await _until(lambda: "RUN_ERROR" in _texts(user, "agk-inspector-type"))
        assert "TOOL_CALL_START" not in _texts(user, "agk-inspector-type")
        await user.should_see("The run failed: no model")
        (choice,) = (
            e for e in _named(user, "Inspector run") if isinstance(e, ui.select)
        )
        choice.set_value(1)
        assert "TOOL_CALL_START" in _texts(user, "agk-inspector-type")
        with user:
            (tabs,) = ElementFilter(kind=ui.tabs)
        tabs.set_value("tools")
        await _until(lambda: "calls: 1" in _texts(user, "agk-inspector-about"))
        tabs.set_value("state")
        await _until(lambda: bool(_texts(user, "agk-inspector-code")))
        assert _texts(user, "agk-inspector-code") == ['{\n  "orders": 3\n}']


async def test_the_events_are_saved() -> None:
    """The file is the one that `ag-ui-kit check` reads."""
    async with _open(say("Hello"), inspector=True) as (user, session):
        await session.send("Go")
        _press(user, "Inspector")
        _press(user, "Save the events")
        answer = await user.download.next()
        assert check_stream(answer.text).valid


async def test_a_closed_panel_draws_nothing() -> None:
    """A long answer costs nothing while nobody looks."""
    async with _open(say("Hello"), inspector=True) as (user, session):
        _press(user, "Inspector")
        _press(user, "Close the inspector")
        await session.send("Go")
        await asyncio.sleep(0.5)
        assert _texts(user, "agk-inspector-type") == []


async def test_a_hostile_event_is_text() -> None:
    """The names and the values of an agent never become a part of the page."""
    script = [set_state({HOSTILE: HOSTILE}), call_tool(HOSTILE, {}, result=HOSTILE)]
    async with _open(script, inspector=True) as (user, session):
        await session.send("Go")
        _press(user, "Inspector")
        await _until(lambda: HOSTILE in _texts(user, "agk-inspector-about"))
        with user:
            for element in ElementFilter(kind=ui.html):
                assert "onerror" not in element.content


async def test_a_tool_that_failed_is_named_in_words() -> None:
    """The colour is not the only sign, and the reason is plain text."""
    reason = "<img src=x onerror=alert(1)>"
    async with _open(call_tool("count", result=3, error=reason), inspector=True) as (
        user,
        session,
    ):
        await session.send("Go")
        _press(user, "Inspector")
        await _until(lambda: f"failed: {reason}" in _texts(user, "agk-inspector-about"))
        with user:
            red = [
                label.text
                for label in ElementFilter(kind=ui.label)
                if "agk-text-danger" in label.classes
            ]
        assert red == ["TOOL_CALL_RESULT"]
        assert session.inspector is not None
        (event,) = [e for e in session.inspector.runs[-1].events if e.is_error]
        assert '"error"' in event.text


async def test_the_events_belong_to_the_open_conversation(tmp_path: Path) -> None:
    """Both conversations have one run, so the choice of the run looks the same."""
    store = ConversationStore(tmp_path / "chats.db")
    agent = ScriptedAgent([call_tool("list_orders", result=[]), say("Hello")])
    chats: list[ChatSession] = []

    def page() -> None:
        chats.append(web.chat(agent, conversations=store, user="ann", inspector=True))

    async with user_simulation(page) as user:
        await user.open("/")
        await chats[0].send("One")
        _press(user, "Inspector")
        await _until(lambda: "TOOL_CALL_START" in _texts(user, "agk-inspector-type"))
        await User(user.http_client).open("/")
        await chats[1].send("Two")
        await chats[0].open(chats[1].thread_id)
        await _until(lambda: "TEXT_MESSAGE_START" in _texts(user, "agk-inspector-type"))
        assert "TOOL_CALL_START" not in _texts(user, "agk-inspector-type")


async def test_the_way_back_to_a_conversation_shows_its_run_again(
    tmp_path: Path,
) -> None:
    """A new conversation has no run, so the panel is empty meanwhile."""
    store = ConversationStore(tmp_path / "chats.db")
    chats: list[ChatSession] = []

    def page() -> None:
        chat = web.chat(
            ScriptedAgent([say("Hello")]),
            conversations=store,
            user="ann",
            inspector=True,
        )
        chats.append(chat)

    async with user_simulation(page) as user:
        await user.open("/")
        _press(user, "Inspector")
        other = User(user.http_client)
        await other.open("/")
        shown, second = chats
        await second.send("Go")

        def has_events() -> bool:
            return "RUN_FINISHED" in _texts(user, "agk-inspector-type")

        await shown.open(second.thread_id)
        await _until(has_events)
        await shown.new()
        await _until(lambda: not has_events())
        await shown.open(second.thread_id)
        await _until(has_events)
