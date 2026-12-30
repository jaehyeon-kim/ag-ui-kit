"""Tests of the choice between agents and of the work of sub-agents, on a page."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction

from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent, web
from ag_ui_kit.client.items import SubagentItem
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_tool,
    delegate,
    fail,
    finish_tool,
    say,
)

HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }}"


@asynccontextmanager
async def _open(*agents: Any, **options: Any) -> AsyncIterator[tuple[User, Any]]:
    """Open a page with a chat in a simulated browser."""
    chats: list[ChatSession] = []
    async with user_simulation(
        lambda: chats.append(web.chat(*agents, **options))
    ) as user:
        await user.open("/")
        yield user, chats[0]


def _find(user: User, kind: type[Any], name: str) -> list[Any]:
    """List the elements of a kind with a class or a name, from top to bottom."""
    with user:
        return [
            element
            for element in ElementFilter(kind=kind)
            if name in element.classes or element.props.get("aria-label") == name
        ]


async def _until(check: Callable[[], bool]) -> None:
    """Wait until the page has what a test looks for."""
    for _ in range(300):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("the page did not change")


def _says(text: str) -> ScriptedAgent:
    """Return an agent that gives the same answer to everything."""
    return ScriptedAgent([say(text)], repeat=True)


def _line_of(user: User, text: str) -> ui.expansion:
    """Return the line of a sub-agent."""
    with user:
        (line,) = (
            element
            for element in ElementFilter(kind=ui.expansion)
            if element.props.get("label") == text
        )
    return line


async def test_the_user_chooses_an_agent() -> None:
    """The choice stands in place of the title, and each agent has its own chat."""
    agents = {"Shop": _says("From the shop."), "Services": _says("From services.")}
    async with _open(agents) as (user, session):
        await _until(lambda: session.status == "idle")
        (choice,) = _find(user, ui.select, "Agent")
        assert choice.value == "Shop"
        (title,) = _find(user, ui.label, "agk-title-text")
        assert "agk-hidden" in title.classes
        await session.send("Hello")
        await user.should_see("From the shop.")
        choice.set_value("Services")
        await _until(lambda: session.agent_name == "Services")
        await user.should_not_see("From the shop.")
        assert title.text == "Services"
        await session.choose_agent("Shop")
        await user.should_see("From the shop.")
        assert choice.value == "Shop"


async def test_one_agent_has_no_choice() -> None:
    """A mapping with one agent shows its name as the title."""
    async with _open({"Shop": _says("Hi")}) as (user, session):
        await _until(lambda: session.status == "idle")
        assert _find(user, ui.select, "Agent") == []
        (title,) = _find(user, ui.label, "agk-title-text")
        assert title.text == "Shop"
        assert "agk-hidden" not in title.classes


async def test_another_agent_during_a_run() -> None:
    """The first one goes on, and the choice leads back to its answer."""
    slow = ScriptedAgent([say("One two three four")], delay=0.02)
    async with _open({"Slow": slow, "Other": _says("Hi")}, title="Desk") as (
        user,
        session,
    ):
        await _until(lambda: session.status == "idle")
        (choice,) = _find(user, ui.select, "Agent")
        (title,) = _find(user, ui.label, "agk-title-text")
        assert (title.text, "agk-hidden" in title.classes) == ("Desk", False)
        run = asyncio.create_task(session.send("Go"))
        await user.should_see(kind=ui.markdown, content="One")
        choice.set_value("Other")
        await _until(lambda: session.agent_name == "Other")
        await user.should_not_see(kind=ui.markdown, content="One")
        await run
        choice.set_value("Slow")
        await user.should_see(kind=ui.markdown, content="One two three four")


async def test_the_list_names_the_agent(tmp_path: Path) -> None:
    """A conversation opens with its agent, whose name stands below the title."""
    store = ConversationStore(tmp_path / "chats.db")
    agents = {"Shop": _says("a"), HOSTILE: _says("b")}
    async with _open(agents, conversations=store, user="ann") as (user, session):
        await session.send("One")
        await session.choose_agent(HOSTILE)
        await session.send("Two")
        await _until(
            lambda: (
                [label.text for label in _find(user, ui.label, "agk-history-agent")]
                == [HOSTILE, "Shop"]
            )
        )
        await _until(lambda: _find(user, ui.button, "agk-history-title")[1].enabled)
        one = _find(user, ui.button, "agk-history-title")[1]
        UserInteraction(user, {one}, None).click()
        await _until(lambda: session.agent_name == "Shop")


async def test_waiting_messages_do_not_go_to_another_agent() -> None:
    """A message that was meant for one agent comes back into the box."""
    asks, other = ScriptedAgent([ask_approval("refund")]), ScriptedAgent([])
    async with _open({"Asks": asks, "Other": other}) as (user, session):
        await session.send("Refund")
        await session.send_later("And tell me why")
        await session.choose_agent("Other")
        (box,) = _find(user, ui.textarea, "Message")
        await _until(lambda: box.value == "And tell me why")
        assert session.waiting == []
        assert other.inputs == []


async def test_the_work_of_a_subagent() -> None:
    """It stands inside a line that closes when it is done, and opens with a click."""
    steps = [call_tool("look", result=1), call_tool("read", result=2), say("Found.")]
    script = [[delegate(HOSTILE, steps, description=HOSTILE), say("All done.")]]
    async with _open(ScriptedAgent(script)) as (user, session):
        await session.send("Go")
        line = _line_of(user, f"{HOSTILE}: done")
        assert line.value is False
        inside = {
            element.text
            for element in line.descendants()
            if isinstance(element, ui.label)
        }
        assert {HOSTILE, "Used 2 tools"} <= inside
        texts = [
            element.content
            for element in line.descendants()
            if isinstance(element, ui.markdown)
        ]
        assert texts == ["Found."]
        # Only the answer itself has the buttons of an answer
        assert len(_find(user, ui.button, "Copy")) == 1
        line.set_value(True)
        item = next(item for item in session.items if isinstance(item, SubagentItem))
        await session._change(item)
        assert line.value is True


async def test_a_subagent_that_waits_and_one_that_fails() -> None:
    """Both stay open, so that the user sees the question and the reason."""
    script: list[Any] = [
        delegate("Refunds", ask_approval("refund"), subagent_id="r"),
        [
            delegate("Refunds", finish_tool("Paid"), subagent_id="r"),
            delegate("Search", say("I look."), error="No key"),
        ],
    ]
    async with _open(ScriptedAgent(script), brand=web.Brand(assistant="AI")) as (
        user,
        session,
    ):
        await session.send("Go")
        line = _line_of(user, "Refunds: waiting for you")
        assert line.value is True
        user.find(kind=ui.button, content="Approve").click()
        await _until(lambda: session.status == "idle")
        assert _line_of(user, "Refunds: done").value is False
        failed = _line_of(user, "Search: failed")
        assert failed.value is True
        await user.should_see("No key")


async def test_a_second_try_takes_the_lines_away() -> None:
    """The page forgets the elements that it removed."""
    script: list[Any] = [
        [delegate("A", [delegate("B", say("b"))]), say("Old")],
        [delegate("A", say("a")), fail("Broken")],
        say("New"),
    ]
    async with _open(ScriptedAgent(script)) as (user, session):
        await session.send("Go")
        await session.regenerate()
        await user.should_see("Broken")
        await session.regenerate()
        await user.should_see("New")
        with user:
            assert list(ElementFilter(kind=ui.expansion)) == []


async def test_a_line_without_work_does_not_open() -> None:
    """There is nothing to see behind it."""
    async with _open(ScriptedAgent([delegate("Quiet", [])])) as (user, session):
        await session.send("Go")
        assert _line_of(user, "Quiet: done").props["disable"] is True
