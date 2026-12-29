"""Tests of the commands of the application, and of suggestions that take their time."""

import asyncio
from typing import Any

import pytest

from ag_ui_kit import (
    Attachment,
    Attachments,
    ChatSession,
    Command,
    NotSentError,
    ScriptedAgent,
)
from ag_ui_kit.client.scripted import say

NOTES = Attachment(name="notes.txt", media_type="text/plain", data=b"Fragile")


def _late(argument: str, session: ChatSession) -> str:
    return f"Which orders of {argument or 'all shops'} are late?"


async def _new(argument: str, session: ChatSession) -> None:
    await session.new()


def _broken(argument: str, session: ChatSession) -> None:
    raise RuntimeError("no database")


COMMANDS = [
    Command("late", "Ask for the late orders", _late),
    Command("later", "Remind me", lambda argument, session: None),
    Command("new", "Start again", _new),
    Command("broken", "Always fails", _broken),
]


def _session(**options: Any) -> ChatSession:
    """Return a chat with commands."""
    agent = ScriptedAgent([say("Yes.")], repeat=True)
    return ChatSession(agent, commands=COMMANDS, attachments=Attachments(), **options)


def _asked(session: ChatSession) -> list[Any]:
    """List what the user said."""
    return [m.content for m in session.messages if m.role == "user"]


async def test_a_command_sends_the_text_that_it_returns() -> None:
    """The text after the name reaches the function."""
    session = _session()
    assert await session.enter("/late Main Street")
    assert await session.enter(" /late")
    assert _asked(session) == [
        "Which orders of Main Street are late?",
        "Which orders of all shops are late?",
    ]


async def test_a_command_without_a_text_sends_nothing() -> None:
    """The channel then keeps the files."""
    session = _session()
    await session.send("Hi")
    assert not await session.enter("/later", [NOTES])
    assert not await session.enter("/new")
    assert session.items == []


@pytest.mark.parametrize("text", ["/unknown", "/etc/hosts", "/", "// late", "is /late"])
async def test_another_text_with_a_slash_is_a_message(text: str) -> None:
    """A path or a typing mistake reaches the agent as it is."""
    session = _session()
    assert await session.enter(text)
    assert _asked(session) == [text]


async def test_a_failing_command_says_so() -> None:
    """The error names the command, and only the application learns the reason."""
    errors: list[Exception] = []
    session = _session(on_error=errors.append)
    with pytest.raises(NotSentError, match=r"^/broken failed$"):
        await session.enter("/broken now", [NOTES])
    assert session.items == []
    assert [str(error) for error in errors] == ["no database"]
    assert session.status == "idle"


async def test_a_command_during_a_run() -> None:
    """A message of it waits, and one that needs an idle chat is refused."""
    agent = ScriptedAgent([say("Yes " * 20)], repeat=True, delay=0.002)
    session = ChatSession(agent, commands=COMMANDS)
    run = asyncio.create_task(session.send("One"))
    while not agent.inputs:
        await asyncio.sleep(0)
    await session.enter("/late")
    assert [message.text for message in session.waiting] == [_late("", session)]
    with pytest.raises(NotSentError, match="still answering"):
        await session.enter("/new")
    await run
    assert _asked(session) == ["One", _late("", session)]


def test_the_commands_to_offer() -> None:
    """All after the slash, then those that begin with the letters."""
    session = _session()

    def names(text: str) -> list[str]:
        return [command.name for command in session.find_commands(text)]

    assert names("/") == ["late", "later", "new", "broken"]
    assert names("/LAT") == ["late", "later"]
    for text in ("", "late", "/late ", "/late now", "/x", "a /", "//"):
        assert names(text) == []


def test_wrong_commands_are_refused() -> None:
    """A name that nobody can type, and a name twice."""
    for name in ("", "/late", "two words"):
        with pytest.raises(ValueError, match="takes a name"):
            Command(name, "Late orders", _late)
    with pytest.raises(ValueError, match="two commands are named 'late'"):
        ChatSession(ScriptedAgent([]), commands=[COMMANDS[0], COMMANDS[0]])


class _Listener:
    """Keeps what the chat offers with each status."""

    def __init__(self) -> None:
        self.heard: list[tuple[str, list[str]]] = []

    def __getattr__(self, name: str) -> Any:
        async def hear(*arguments: Any) -> None:
            if name == "status_changed":
                self.heard.append((arguments[0], list(arguments[1])))

        return hear


async def test_slow_suggestions_do_not_hold_up_the_chat() -> None:
    """The answer is there first, and the suggestions follow."""
    ready = asyncio.Event()

    async def suggest(session: ChatSession) -> list[str]:
        await ready.wait()
        return ["What next?"]

    session, listener = _session(suggestions=suggest), _Listener()
    session.add_listener(listener)
    await session.send("Hi")
    assert (session.status, listener.heard[-1]) == ("idle", ("idle", []))
    ready.set()
    await asyncio.sleep(0.01)
    assert listener.heard[-1] == ("idle", ["What next?"])


async def test_suggestions_for_an_old_answer_are_given_up() -> None:
    """Those of the first answer come after the second message, and are not shown."""
    waits: list[asyncio.Future[list[str]]] = []

    async def suggest(session: ChatSession) -> list[str]:
        waits.append(asyncio.get_running_loop().create_future())
        return await waits[-1]

    session = _session(suggestions=suggest)
    await session.send("One")
    await asyncio.sleep(0)
    first = waits[-1]
    await session.send("Two")
    await asyncio.sleep(0)
    assert first.cancelled()
    waits[-1].set_result(["New"])
    await asyncio.sleep(0.01)
    assert session.suggestions == ["New"]
    await session.close()


@pytest.mark.parametrize("is_async", [True, False])
async def test_failing_suggestions_are_reported(is_async: bool) -> None:
    """The chat goes on without them."""
    errors: list[Exception] = []

    def fails(session: ChatSession) -> Any:
        raise RuntimeError("no model")

    async def fails_later(session: ChatSession) -> Any:
        raise RuntimeError("no model")

    suggest = fails_later if is_async else fails
    session = _session(suggestions=suggest, on_error=errors.append)
    await session.send("Hi")
    await asyncio.sleep(0.01)
    assert (session.status, session.suggestions) == ("idle", [])
    assert "no model" in str(errors[-1])


async def test_one_text_is_one_suggestion() -> None:
    """A model that answers with a text does not give one button for each letter."""
    session = _session(suggestions=lambda session: "What next?")
    await session.send("Hi")
    assert session.suggestions == ["What next?"]
