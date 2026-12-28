"""Tests of the list of conversations and of the messages that a user changes, on a page."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction

from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent, web
from ag_ui_kit.client.scripted import ask_approval, fail, say
from ag_ui_kit.web import app as web_app

HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }}"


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


def _says(text: str = "Yes.", **options: Any) -> ScriptedAgent:
    """Return an agent that gives the same answer to everything."""
    return ScriptedAgent([say(text)], repeat=True, **options)


async def _talk(store: ConversationStore, user: str, *texts: str) -> ChatSession:
    """Keep a conversation in the store."""
    session = ChatSession(_says(), conversations=store, user=user)
    for text in texts:
        await session.send(text)
    return session


def _find(user: User, kind: type[Any], name: str) -> list[Any]:
    """List the elements of a kind with a class or a name."""
    with user:
        return [
            element
            for element in ElementFilter(kind=kind)
            if name in element.classes or element.props.get("aria-label") == name
        ]


def _titles(user: User) -> list[str]:
    """List the conversations on the page."""
    return [button.text for button in _find(user, ui.button, "agk-history-title")]


async def _until(check: Callable[[], bool]) -> None:
    """Wait until the page has what a test looks for."""
    for _ in range(300):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("the page did not change")


def _on(user: User, element: Any) -> UserInteraction[Any]:
    """Act on one element."""
    return UserInteraction(user, {element}, None)


def _press(user: User, name: str) -> None:
    """Click the first button with a name."""
    buttons = _find(user, ui.button, name)
    _on(user, min(buttons, key=lambda button: button.id)).click()


async def test_a_user_opens_only_their_own(store: ConversationStore) -> None:
    """The list and what it opens belong to the user of the page."""
    await _talk(store, "bob", "Secret of Bob")
    await _talk(store, "ann", HOSTILE)
    async with _open(
        lambda: web.chat(_says(), conversations=store, user="ann")
    ) as user:
        await _until(lambda: _titles(user) == [HOSTILE])
        await user.should_not_see("Secret of Bob")
        (title,) = _find(user, ui.button, "agk-history-title")
        assert title.props["title"] == HOSTILE
        user.find(kind=ui.button, content=HOSTILE).click()
        await user.should_see(kind=ui.label, content=HOSTILE)
        await user.should_see(kind=ui.markdown, content="Yes.")
        await _until(
            lambda: (
                _find(user, ui.button, "agk-history-title")[0].props.get("aria-current")
                == "true"
            )
        )


async def test_new_rename_and_delete(store: ConversationStore) -> None:
    """Each has a button with a name, and a deletion asks first."""
    await _talk(store, "ann", "One")
    chats: list[ChatSession] = []
    async with _open(
        lambda: chats.append(web.chat(_says(), conversations=store, user="ann"))
    ) as user:
        await _until(lambda: _titles(user) == ["One"])
        _press(user, "Rename: One")
        (box,) = _find(user, ui.input, "Rename")
        box.value = "First"
        _on(user, box).trigger("keydown.enter")
        await _until(lambda: _titles(user) == ["First"])

        await chats[0].send("Two")
        await _until(lambda: _titles(user) == ["Two", "First"])
        user.find("New conversation").click()
        await _until(lambda: not chats[0].items)

        _press(user, "Delete: First")
        await user.should_see("Delete “First”?")
        user.find("Cancel").click()
        await _until(lambda: _titles(user) == ["Two", "First"])
        _press(user, "Delete: First")
        user.find(kind=ui.button, content="Delete").click()
        await _until(lambda: len(store.list_conversations("ann")) == 1)
        await _until(lambda: _titles(user) == ["Two"])
        await user.should_not_see("Delete “First”?")


async def test_an_open_question_can_be_left(store: ConversationStore) -> None:
    """The box is locked while it is open, and free in another conversation."""
    chats: list[ChatSession] = []
    agent = ScriptedAgent([ask_approval("refund")])
    async with _open(
        lambda: chats.append(web.chat(agent, conversations=store, user="ann"))
    ) as user:
        await user.should_see("New conversation")
        await chats[0].send("Refund")
        (box,) = _find(user, ui.textarea, "Message")
        assert "readonly" in box.props
        user.find("New conversation").click()
        await _until(lambda: "readonly" not in box.props)


async def test_a_long_list_comes_in_parts(store: ConversationStore) -> None:
    """The newest are first, and a button adds more."""
    for number in range(35):
        await _talk(store, "ann", f"Question {number}")
    async with _open(
        lambda: web.chat(_says(), conversations=store, user="ann")
    ) as user:
        await _until(lambda: len(_titles(user)) == 30)
        user.find("Show more").click()
        await _until(lambda: len(_titles(user)) == 35)
        await user.should_not_see("Show more")


async def test_a_store_that_fails_is_named(store: ConversationStore) -> None:
    """The list says why it is empty, and the chat works."""
    store.path.write_bytes(b"broken" * 1000)
    chats: list[ChatSession] = []
    async with _open(
        lambda: chats.append(web.chat(_says(), conversations=store, user="ann"))
    ) as user:
        await user.should_see("cannot use")
        await chats[0].send("Hi")
        await user.should_see(kind=ui.markdown, content="Yes.")
        await user.should_see("This conversation is not saved")


async def test_without_a_store_there_is_no_list() -> None:
    """The page looks as before."""
    async with _open(lambda: web.chat(_says())) as user:
        await user.should_see(kind=ui.textarea)
        await user.should_not_see("New conversation")
        assert not _find(user, ui.element, "agk-frame")


def test_a_store_needs_to_know_the_users(store: ConversationStore) -> None:
    """Otherwise everybody would see the same conversations."""
    for host in ("0.0.0.0", "192.168.1.5", "::", "shop.example.com", ""):
        with pytest.raises(ValueError, match="same conversations"):
            web.run(_says(), conversations=store, host=host)
    with pytest.raises(ValueError, match="same conversations"):
        web.chat(_says(), conversations=store)
    for host in ("127.0.0.1", "localhost", "::1", "127.0.0.2"):
        assert web_app._is_this_computer(host)


async def test_the_name_of_a_user() -> None:
    """It may come from an async function, and nobody is not a user."""

    async def ann() -> str:
        return "ann"

    assert await web_app._name_of(None) == ""
    assert await web_app._name_of(ann) == "ann"
    assert await web_app._name_of(lambda: 7) == "7"
    for nobody in (lambda: None, lambda: ""):
        assert await web_app._name_of(nobody) is None


async def test_a_message_is_changed() -> None:
    """The box takes the place of the message, and Escape leaves it as it was."""
    chats: list[ChatSession] = []
    async with _open(lambda: chats.append(web.chat(_says()))) as user:
        await user.should_see(kind=ui.textarea)
        await chats[0].send("One")
        await chats[0].send("Two")
        assert len(_find(user, ui.button, "Edit")) == 2
        _press(user, "Edit")
        await user.should_see("The messages below this one are removed.")
        (box,) = _find(user, ui.textarea, "Edit")
        _on(user, box).trigger("keydown.escape.stop")
        await user.should_not_see("The messages below this one are removed.")

        _press(user, "Edit")
        (box,) = _find(user, ui.textarea, "Edit")
        box.value = "Changed"
        _on(user, box).trigger("keydown.enter.exact")
        await _until(
            lambda: chats[0].status == "idle" and "Changed" in _asked(chats[0])
        )
        await user.should_see(kind=ui.label, content="Changed")


def _asked(session: ChatSession) -> list[Any]:
    """Return what the user said."""
    return [m.content for m in session.messages if m.role == "user"]


async def test_a_message_waits_on_the_page() -> None:
    """It stands above the box, can be changed, and comes back after a broken run."""
    chats: list[ChatSession] = []
    agent = ScriptedAgent([[say("Yes " * 60), fail("down")]], delay=0.005)
    async with _open(lambda: chats.append(web.chat(agent))) as user:
        await user.should_see(kind=ui.textarea)
        (box,) = _find(user, ui.textarea, "Message")
        user.find(ui.textarea).type("One").trigger("keydown.enter.exact")
        await _until(lambda: chats[0].status == "running" and bool(agent.inputs))
        assert "readonly" not in box.props
        user.find(ui.textarea).type("Two").trigger("keydown.enter.exact")
        await user.should_see("Sent when the agent is done")
        (line,) = _find(user, ui.label, "agk-waiting-text")
        assert (line.text, box.value) == ("Two", "")
        with user:
            (edit,) = [b for b in _find(user, ui.button, "Edit") if b.visible][-1:]
        _on(user, edit).click()
        await _until(lambda: box.value == "Two")
        assert chats[0].waiting == []
        user.find(ui.textarea).type("!").trigger("keydown.enter.exact")
        await user.should_see("Two!")
        box.value = "half a"
        await _until(lambda: chats[0].status == "idle")
        await _until(lambda: box.value == "Two!\n\nhalf a")
        await user.should_not_see("Sent when the agent is done")
