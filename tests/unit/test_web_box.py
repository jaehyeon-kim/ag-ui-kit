"""Tests of the message box, the ratings, the times and the notices of a page."""

import asyncio
import json
import re
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction

from ag_ui_kit import ChatBusyError, ChatSession, ConversationStore, ScriptedAgent, web
from ag_ui_kit.client import store as holds
from ag_ui_kit.client.items import MessageItem
from ag_ui_kit.client.scripted import ask_approval, say

HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }}"


@asynccontextmanager
async def _chat(
    agent: Any = None, **options: Any
) -> AsyncIterator[tuple[User, ChatSession]]:
    """Open a page with a chat in a simulated browser."""
    chats: list[ChatSession] = []
    agent = agent or ScriptedAgent([say("Yes.")], repeat=True)
    async with user_simulation(
        lambda: chats.append(web.chat(agent, **options))
    ) as user:
        await user.open("/")
        await user.should_see(kind=ui.textarea)
        yield user, chats[0]


def _said(session: ChatSession) -> list[MessageItem]:
    """List the messages of a chat."""
    return [item for item in session.items if isinstance(item, MessageItem)]


def _find(user: User, name: str) -> list[Any]:
    """List the elements with a class or a name, in their order."""
    with user:
        return [
            element
            for element in ElementFilter()
            if name in element.classes or element.props.get("aria-label") == name
        ]


def _on(user: User, element: Any) -> UserInteraction[Any]:
    """Act on one element."""
    return UserInteraction(user, {element}, None)


async def _until(user: User, check: Callable[[], bool]) -> None:
    """Wait until the page has what a test looks for."""
    for _ in range(50):
        if check():
            return
        await user.should_see(kind=ui.textarea)
        await asyncio.sleep(0.02)
    raise AssertionError("the page did not change")


# The box


async def test_up_brings_the_last_message_back() -> None:
    """Only into an empty box, and not while the box is locked."""
    agent = ScriptedAgent([say("Yes."), ask_approval("wipe")])
    async with _chat(agent) as (user, session):
        (box,) = _find(user, "Message")
        # Nothing was said yet
        _on(user, box).trigger("keydown")
        assert not box.value
        await session.send(HOSTILE)
        _on(user, box).trigger("keydown")
        assert box.value == HOSTILE
        box.value = "half a"
        _on(user, box).trigger("keydown")
        assert box.value == "half a"
        box.value = ""
        await session.send("Go")
        _on(user, box).trigger("keydown")
        assert box.value == ""


# Ratings


async def test_a_bad_answer_can_have_a_comment() -> None:
    """The application hears of the rating at once, and again with the comment."""
    got: list[tuple[Any, str, str]] = []
    options = {"on_rating": lambda i, _: got.append((i.rating, i.comment, i.run_id))}
    async with _chat(**options) as (user, session):
        await session.send("Hi")
        name = "What was wrong? (optional)"
        assert not _find(user, name)
        _on(user, _find(user, "Bad answer")[0]).click()
        await _until(user, lambda: bool(_find(user, name)))
        (box,) = _find(user, name)
        box.value = HOSTILE
        _on(user, box).trigger("keydown.enter")
        # A second Enter gives it only once
        _on(user, box).trigger("keydown.enter")
        await _until(user, lambda: len(got) == 2)
        run = session.items[-1].run_id
        assert run
        assert got == [("down", "", run), ("down", HOSTILE, run)]
        await _until(user, lambda: not _find(user, name))
        # As a text, and not as HTML
        assert [e.text for e in _find(user, "agk-comment")] == [HOSTILE]
        # The second click takes both back
        _on(user, _find(user, "Bad answer")[0]).click()
        await _until(user, lambda: got[-1] == (None, "", run))
        assert not _find(user, "agk-comment")


async def test_a_comment_can_be_left_out() -> None:
    """An empty box and Escape end it, and a good answer has none."""
    got: list[Any] = []
    async with _chat(on_rating=lambda item, _: got.append(item.rating)) as (user, chat):
        await chat.send("Hi")
        name = "What was wrong? (optional)"
        for way in ("keydown.enter", "keydown.escape.stop"):
            _on(user, _find(user, "Bad answer")[0]).click()
            await _until(user, lambda: bool(_find(user, name)))
            _on(user, _find(user, name)[0]).trigger(way)
            await _until(user, lambda: not _find(user, name))
            _on(user, _find(user, "Good answer")[0]).click()
            await _until(user, lambda: got[-1] == "up")
            assert not _find(user, name)
        assert got == ["down", "up"] * 2


async def test_a_comment_that_was_refused_can_be_sent_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    got: list[str] = []
    async with _chat(on_rating=lambda i, _: got.append(i.comment)) as (user, session):
        await session.send("Hi")
        name = "What was wrong? (optional)"
        _on(user, _find(user, "Bad answer")[0]).click()
        await _until(user, lambda: bool(_find(user, name)))
        (box,) = _find(user, name)
        box.value = "Too short"

        async def refuse(*arguments: Any) -> None:
            raise ChatBusyError("not now")

        with monkeypatch.context() as patch:
            patch.setattr(ChatSession, "rate", refuse)
            _on(user, box).trigger("keydown.enter")
            await _until(user, lambda: bool(user.notify.messages))
        _on(user, box).trigger("keydown.enter")
        await _until(user, lambda: got == ["", "Too short"])


# Times


async def test_a_message_shows_its_time_when_the_application_wants_it(
    tmp_path: Path,
) -> None:
    """The browser writes it. A message of an older file has none."""
    async with _chat() as (user, session):
        await session.send("Hi")
        assert not _find(user, "agk-time")
    async with _chat(times=True) as (user, session):
        await session.send("Hi")
        times = [clock.props["datetime"] for clock in _find(user, "agk-time")]
        assert times == [item.time and item.time.isoformat() for item in _said(session)]
    store = ConversationStore(tmp_path / "chats.db")
    first = ChatSession(ScriptedAgent([say("Yes.")]), conversations=store, user="ann")
    await first.send("Hi")
    _said(first)[0].time = None
    await first.set_state({"a": 1})
    async with _chat(times=True, conversations=store, user="ann") as (user, session):
        await session.open(first.thread_id)
        assert len(_find(user, "agk-time")) == 1


# Notices


def _hear(user: User) -> list[dict[str, Any]]:
    """Keep what the page passes to the browser as a notice."""
    heard: list[dict[str, Any]] = []
    pattern = re.compile(r"agk\.notice\(getHtmlElement\(\d+\), (\{.*\})\)")
    user.javascript_rules[pattern] = lambda match: heard.append(json.loads(match[1]))
    return heard


async def test_the_browser_hears_of_an_answer_and_of_a_question() -> None:
    """Without a word of the conversation, which a locked screen would show."""
    agent = ScriptedAgent([say("Secret."), ask_approval("wipe")])
    async with _chat(agent, title="Shop") as (user, session):
        heard = _hear(user)
        await session.send("Hi")
        await session.send("Go")
        await _until(user, lambda: len(heard) == 2)
        thread = {"title": "Shop", "conversation": session.thread_id}
        assert heard == [
            {**thread, "text": "The answer is ready"},
            {**thread, "text": "The agent asks"},
        ]


async def test_a_notice_opens_its_conversation(tmp_path: Path) -> None:
    """The user may have gone on to another one."""
    store = ConversationStore(tmp_path / "chats.db")
    async with _chat(conversations=store, user="ann") as (user, session):
        await session.send("Hi")
        first = session.thread_id
        await session.new()
        (button,) = _find(user, "Tell me when an answer is ready")
        _on(user, button).trigger("notice", {"detail": first})
        await _until(user, lambda: session.thread_id == first)
        # What a page sends is no id of the server
        _on(user, button).trigger("notice", {"detail": {"x": 1}})
        _on(user, button).trigger("notice", {"detail": first})
        await user.should_see("Hi")
        assert user.notify.messages == []


async def test_an_application_switches_the_notices_off() -> None:
    """Then there is no button either."""
    async with _chat(notices=False) as (user, session):
        heard = _hear(user)
        await session.send("Hi")
        await user.should_see(kind=ui.markdown, content="Yes.")
        await asyncio.sleep(0.1)
        assert heard == []
        assert not _find(user, "Tell me when an answer is ready")


@pytest.mark.parametrize("name", ["boxKey", "notice", "offerNotices", "allowNotices"])
def test_the_page_has_the_functions_that_the_server_calls(name: str) -> None:
    """A renamed function would only fail in a browser."""
    script = Path(web.__file__).with_name("chat.js").read_text(encoding="utf-8")
    assert re.search(rf"^  (async )?{name}\(", script, re.MULTILINE)


# Focus


def _focused(user: User) -> list[int]:
    """Keep the ids of the elements that get the focus."""
    ids: list[int] = []
    pattern = re.compile(r"const go = .*?getHtmlElement\((\d+)\).*", re.DOTALL)
    user.javascript_rules[pattern] = lambda match: ids.append(int(match[1]))
    return ids


@pytest.mark.parametrize("way", ["comment", "nothing", "escape"])
async def test_the_focus_goes_back_to_the_rating(way: str) -> None:
    """The box with the focus goes away, and the keyboard would start at the top."""
    async with _chat(on_rating=lambda *_: None) as (user, session):
        await session.send("Hi")
        ids = _focused(user)
        name = "What was wrong? (optional)"
        _on(user, _find(user, "Bad answer")[0]).click()
        await _until(user, lambda: bool(_find(user, name)))
        (box,) = _find(user, name)
        if way == "comment":
            box.value = "Too short"
        key = "keydown.escape.stop" if way == "escape" else "keydown.enter"
        _on(user, box).trigger(key)
        await _until(user, lambda: not _find(user, name))
        await _until(user, lambda: ids[-1:] == [_find(user, "Bad answer")[0].id])


async def test_the_focus_goes_to_the_message_box_after_a_stop() -> None:
    """The button with the focus goes away."""
    agent = ScriptedAgent([say("Yes.")], repeat=True, delay=30)
    async with _chat(agent) as (user, session):
        sent = asyncio.create_task(session.send("Hi"))
        await _until(user, lambda: session.status == "running")
        ids = _focused(user)
        _on(user, _find(user, session.labels.stop)[0]).click()
        await _until(user, lambda: ids[-1:] == [_find(user, "Message")[0].id])
        assert session.status == "idle"
        await sent


async def test_the_focus_goes_to_the_message_box_after_an_edit() -> None:
    """A second Enter sends nothing and shows no notice."""
    agent = ScriptedAgent([say("Yes.")], repeat=True, delay=0.01)
    async with _chat(agent) as (user, session):
        await session.send("Hi")
        ids = _focused(user)
        _on(user, _find(user, "Edit")[0]).click()

        def boxes() -> list[Any]:
            return [e for e in _find(user, "Edit") if isinstance(e, ui.textarea)]

        await _until(user, lambda: bool(boxes()))
        (box,) = boxes()
        box.value = "Hello"
        keys = {e.type for e in box._event_listeners.values()}
        (enter,) = [key for key in keys if key.startswith("keydown.enter")]
        _on(user, box).trigger(enter)
        _on(user, box).trigger(enter)
        await _until(user, lambda: len(agent.inputs) == 2)
        await _until(user, lambda: session.status == "idle")
        assert ids[-1:] == [_find(user, "Message")[0].id]
        assert [item.text for item in _said(session)] == ["Hello", "Yes."]
        assert not user.notify.messages


async def test_the_focus_stays_in_an_edit_that_another_session_refuses(
    tmp_path: Path,
) -> None:
    store, other = ConversationStore(tmp_path / "chats.db"), object()
    async with _chat(conversations=store, user="ann") as (user, session):
        await session.send("Hi")
        ids = _focused(user)
        _on(user, _find(user, "Edit")[0]).click()

        def boxes() -> list[Any]:
            return [e for e in _find(user, "Edit") if isinstance(e, ui.textarea)]

        await _until(user, lambda: bool(boxes()))
        (box,) = boxes()
        box.value = "Hello"
        keys = {e.type for e in box._event_listeners.values()}
        (enter,) = [key for key in keys if key.startswith("keydown.enter")]
        assert holds.hold(store, "ann", session.thread_id, other)
        _on(user, box).trigger(enter)
        await _until(user, lambda: bool(user.notify.messages))
        holds.release(other)
        await _until(user, lambda: ids[-1:] == [box.id])
        assert boxes() == [box]


async def test_an_edit_during_the_save_of_a_rating_moves_the_focus(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The change waits for the save, and no run goes on that would refuse it."""
    store = ConversationStore(tmp_path / "chats.db")
    options = {"conversations": store, "user": "ann", "on_rating": lambda *_: None}
    async with _chat(**options) as (user, session):
        await session.send("Hi")
        ids = _focused(user)
        _on(user, _find(user, "Edit")[0]).click()

        def boxes() -> list[Any]:
            return [e for e in _find(user, "Edit") if isinstance(e, ui.textarea)]

        await _until(user, lambda: bool(boxes()))
        (box,) = boxes()
        box.value = "Hello"
        keys = {e.type for e in box._event_listeners.values()}
        (enter,) = [key for key in keys if key.startswith("keydown.enter")]
        save, saving, go = store.save, threading.Event(), threading.Event()

        def slow(*arguments: Any, **options: Any) -> Any:
            saving.set()
            go.wait(10)
            return save(*arguments, **options)

        monkeypatch.setattr(store, "save", slow)
        rating = asyncio.create_task(session.rate(session.items[-1].id, "up"))
        await _until(user, saving.is_set)
        assert session.status == "running"
        _on(user, box).trigger(enter)
        await _until(user, lambda: ids[-1:] == [_find(user, "Message")[0].id])
        go.set()
        await rating
        await _until(user, lambda: _said(session)[0].text == "Hello")


async def test_an_edit_that_was_refused_can_be_sent_again() -> None:
    """A run started while the box was open."""
    agent = ScriptedAgent([say("Yes.")], repeat=True, delay=0.05)
    async with _chat(agent) as (user, session):
        await session.send("Hi")
        ids = _focused(user)
        _on(user, _find(user, "Edit")[0]).click()

        def boxes() -> list[Any]:
            return [e for e in _find(user, "Edit") if isinstance(e, ui.textarea)]

        await _until(user, lambda: bool(boxes()))
        (box,) = boxes()
        box.value = "Hello"
        keys = {e.type for e in box._event_listeners.values()}
        (enter,) = [key for key in keys if key.startswith("keydown.enter")]
        running = asyncio.create_task(session.send("More"))
        await _until(user, lambda: session.status == "running")
        _on(user, box).trigger(enter)
        await _until(user, lambda: bool(user.notify.messages))
        assert ids[-1:] == [box.id]
        await running
        assert boxes() == [box]
        _on(user, box).trigger(enter)
        await _until(user, lambda: len(agent.inputs) == 3)
        await _until(user, lambda: session.status == "idle")
        assert [item.text for item in _said(session)] == ["Hello", "Yes."]
