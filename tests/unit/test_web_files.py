"""Tests of the files and the commands in the message box, on a page."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import AgentCapabilities
from nicegui import ElementFilter, ui
from nicegui.elements.upload_files import SmallFileUpload
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction

from ag_ui_kit import (
    Attachments,
    ChatSession,
    Command,
    ConversationStore,
    ScriptedAgent,
    web,
)
from ag_ui_kit.client.scripted import say

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 20
HOSTILE = "<img src=x onerror=alert(1)>.txt"


@asynccontextmanager
async def _open(chats: list[ChatSession], **options: Any) -> AsyncIterator[User]:
    """Open a page with a chat in a simulated browser."""
    agent = options.pop("agent", None) or ScriptedAgent([say("Yes.")], repeat=True)
    options.setdefault("attachments", Attachments(max_count=2, max_size=1000))
    async with user_simulation(
        lambda: chats.append(web.chat(agent, **options))
    ) as user:
        await user.open("/")
        await user.should_see(kind=ui.textarea)
        yield user


def _find(user: User, kind: type[Any], name: str = "") -> list[Any]:
    """List the elements of a kind with a class or a name."""
    with user:
        return [
            element
            for element in ElementFilter(kind=kind)
            if not name
            or name in element.classes
            or element.props.get("aria-label") == name
        ]


async def _until(check: Callable[[], bool]) -> None:
    """Wait until the page has what a test looks for."""
    for _ in range(300):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("the page did not change")


async def _add(user: User, *files: tuple[str, str, bytes]) -> None:
    """Send files as the browser does."""
    (loader,) = _find(user, ui.upload)
    await loader.handle_uploads([SmallFileUpload(*file) for file in files])


def _press_enter(user: User) -> None:
    """Press Enter in the message box."""
    (box,) = _find(user, ui.textarea, "Message")
    UserInteraction(user, {box}, None).trigger("keydown.enter.exact")


def _names(user: User) -> list[str]:
    """List the files on the page that are no pictures."""
    return [label.text for label in _find(user, ui.label, "agk-file-name")]


async def test_files_are_shown_removed_and_sent() -> None:
    """A picture shows itself, and another file its name as plain text."""
    chats: list[ChatSession] = []
    async with _open(chats) as user:
        await _add(user, ("a.png", "image/png", PNG), (HOSTILE, "text/plain", b"Hi"))
        await _until(lambda: len(_find(user, ui.element, "agk-remove")) == 2)
        (picture,) = _find(user, ui.element, "agk-picture")
        image = next(iter(picture))
        assert image.props["src"].startswith("data:image/png;base64,")
        assert image.props["alt"] == "a.png"
        assert _names(user) == [HOSTILE]

        (remove,) = _find(user, ui.button, "Remove a.png")
        UserInteraction(user, {remove}, None).click()
        await _until(lambda: not _find(user, ui.element, "agk-picture"))
        _press_enter(user)
        await user.should_see("Yes.")
        content: Any = chats[0].messages[0].content
        (part,) = content
        assert (part.type, part.metadata) == ("document", {"filename": HOSTILE})
        # In the message now, and no more in the box
        assert (_names(user), _find(user, ui.element, "agk-remove")) == ([HOSTILE], [])


async def test_a_refused_file_says_why_on_the_page() -> None:
    """Each reason shows once, and the other files stay."""
    chats: list[ChatSession] = []
    async with _open(chats) as user:
        await _add(
            user,
            ("a.txt", "text/plain", b"a"),
            ("all.zip", "application/zip", b"PK"),
            ("big.txt", "text/plain", b"x" * 1001),
            ("fake.png", "image/png", b"<script>"),
        )
        (problem,) = _find(user, ui.label, "agk-file-problem")
        await _until(lambda: problem.text.count("\n") == 2)
        assert "all.zip is not a type" in problem.text
        assert "big.txt is larger than 1000 B" in problem.text
        assert "fake.png is damaged" in problem.text
        assert _names(user) == ["a.txt"]
        await _add(user, *[(f"{n}.txt", "text/plain", b"a") for n in range(3)])
        await _until(lambda: "up to 2 files" in problem.text)
        assert len(_names(user)) == 2


async def test_the_browser_reports_a_file_that_it_did_not_send() -> None:
    """The reason is that of the core, for the name, type and size that it reports."""
    chats: list[ChatSession] = []
    async with _open(chats) as user:
        (loader,) = _find(user, ui.upload)
        big = {"name": "big.png", "type": "image/png", "size": 9_000_000}
        UserInteraction(user, {loader}, None).trigger("rejected", [big])
        await user.should_see("big.png is larger than 1000 B, the limit.")


async def test_a_message_waits_for_its_files() -> None:
    """Enter does nothing while a file is on its way."""
    chats: list[ChatSession] = []
    async with _open(chats) as user:
        (loader,) = _find(user, ui.upload)
        (box,) = _find(user, ui.textarea, "Message")
        (send,) = _find(user, ui.button, "Send")
        box.value = "Look"
        UserInteraction(user, {loader}, None).trigger("added", 1)
        await _until(lambda: not send.enabled)
        _press_enter(user)
        await asyncio.sleep(0.02)
        assert (chats[0].messages, box.value) == ([], "Look")
        await _add(user, ("a.txt", "text/plain", b"a"))
        await _until(lambda: send.enabled)
        _press_enter(user)
        await _until(lambda: bool(chats[0].messages))
        content: Any = chats[0].messages[0].content
        assert len(content) == 2


async def test_an_agent_that_takes_no_files() -> None:
    """The button says so in place of opening the files."""
    inputs = dict.fromkeys(["image", "pdf", "file"], False)
    says = AgentCapabilities.model_validate({"multimodal": {"input": inputs}})
    agent = ScriptedAgent([say("Yes.")], capabilities=says)
    async with _open([], agent=agent) as user:
        (button,) = _find(user, ui.button, "Add files")
        await _until(lambda: "data-refused" in button.props)
        UserInteraction(user, {button}, None).click()
        await user.should_see("The agent takes no files.")


async def test_no_files_without_the_option() -> None:
    """The page has no place to which a file could be sent."""
    async with _open([], attachments=None) as user:
        assert _find(user, ui.upload) == []
        assert _find(user, ui.button, "Add files") == []


def _commands(user: User) -> list[tuple[str, bool]]:
    """List the offered commands, and whether each one is chosen."""
    return [
        (next(iter(line)).text, line.props["aria-selected"] == "true")
        for line in _find(user, ui.element, "agk-command")
    ]


async def test_commands_by_keyboard() -> None:
    """The keys choose a command, Enter writes it, and a second Enter runs it."""
    ran: list[str] = []
    commands = [
        Command("late", "Late orders", lambda text, _: f"Late {text}?"),
        Command("later", HOSTILE, lambda text, _: ran.append(text)),
    ]
    chats: list[ChatSession] = []
    async with _open(chats, commands=commands) as user:
        (box,) = _find(user, ui.textarea, "Message")
        on_box = UserInteraction(user, {box}, None)
        assert box.props["aria-expanded"] == "false"
        box.value = "/"
        assert _commands(user) == [("/late", True), ("/later", False)]
        assert box.props["aria-expanded"] == "true"
        await user.should_see(HOSTILE)

        def is_chosen(place: int) -> bool:
            return _commands(user)[place][1]

        for key, chosen in (("ArrowDown", 1), ("ArrowDown", 0), ("ArrowUp", 1)):
            on_box.trigger("keydown", key)
            await _until(partial(is_chosen, chosen))
        _press_enter(user)
        await _until(lambda: box.value == "/later ")
        assert _commands(user) == []
        box.value = "/later now"
        _press_enter(user)
        await _until(lambda: ran == ["now"])
        assert (chats[0].messages, box.value) == ([], "")

        # Typed in full, it runs at once, although another name begins with it
        box.value = "/late"
        assert len(_commands(user)) == 2
        _press_enter(user)
        await user.should_see("Late ?")


async def test_escape_closes_the_list_of_commands() -> None:
    """It stays closed for this text, which can be sent as it is."""
    chats: list[ChatSession] = []
    command = Command("late", "Late orders", lambda text, _: "Late?")
    async with _open(chats, commands=[command]) as user:
        (box,) = _find(user, ui.textarea, "Message")
        box.value = "/l"
        UserInteraction(user, {box}, None).trigger("keydown", "Escape")
        await _until(lambda: _commands(user) == [])
        _press_enter(user)
        await _until(lambda: bool(chats[0].messages))
        assert chats[0].messages[0].content == "/l"
        box.value = "/l"
        assert _commands(user) == [("/late", True)]


async def test_a_command_gives_the_files_back() -> None:
    """A command that sends nothing leaves them in the box."""
    command = Command("note", "Keep a note", lambda text, _: None)
    async with _open([], commands=[command]) as user:
        await _add(user, ("a.txt", "text/plain", b"a"))
        (box,) = _find(user, ui.textarea, "Message")
        box.value = "/note"
        _press_enter(user)
        await _until(lambda: box.value == "")
        await asyncio.sleep(0.05)
        assert _names(user) == ["a.txt"]


async def _again(argument: str, session: ChatSession) -> None:
    await session.regenerate()


def _broken(argument: str, session: ChatSession) -> None:
    raise RuntimeError("no database")


@pytest.mark.parametrize(
    ("command", "reason"),
    [(_again, "still answering"), (_broken, "/redo failed")],
)
async def test_a_refused_command_gives_all_back(command: Any, reason: str) -> None:
    """During a run or after a fault, the user has the text and the files again."""
    agent = ScriptedAgent([say("Yes " * 200)], repeat=True, delay=0.01)
    chats: list[ChatSession] = []
    commands = [Command("redo", "Answer again", command)]
    async with _open(chats, agent=agent, commands=commands) as user:
        (box,) = _find(user, ui.textarea, "Message")
        box.value = "Hi"
        _press_enter(user)
        await _until(lambda: chats[0].status == "running" and box.value == "")
        await _add(user, ("a.txt", "text/plain", b"a"))
        await _until(lambda: _names(user) == ["a.txt"])
        box.value = "/redo with care"
        _press_enter(user)
        await _until(lambda: any(reason in text for text in user.notify.messages))
        assert (box.value, _names(user)) == ("/redo with care", ["a.txt"])
        assert chats[0].waiting == []
        await chats[0].stop()


async def test_a_message_that_waited_comes_back_once(tmp_path: Path) -> None:
    """Another window has a run in the conversation, so nothing is sent."""
    store = ConversationStore(tmp_path / "chats.db")
    chats: list[ChatSession] = []
    async with _open(chats, conversations=store, user="ann") as user:
        (box,) = _find(user, ui.textarea, "Message")
        box.value = "Hi"
        _press_enter(user)
        await user.should_see("Yes.")
        await _until(lambda: chats[0].status == "idle")
        assert store.hold("ann", chats[0].thread_id, "another window")
        await _add(user, ("a.txt", "text/plain", b"a"))
        await _until(lambda: _names(user) == ["a.txt"])
        box.value = "Look"
        _press_enter(user)
        await _until(lambda: bool(user.notify.messages))
        await asyncio.sleep(0.05)
        assert (box.value, _names(user)) == ("Look", ["a.txt"])
        assert (chats[0].waiting, len(chats[0].messages)) == ([], 2)
