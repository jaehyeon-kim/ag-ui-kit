"""The conversations, the choice of the agent and the sub-agents in the terminal."""

import asyncio

import pytest
from terminal_screen import screen_text
from textual import events
from textual.widgets import Input, OptionList

from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_tool,
    delegate,
    fail,
    say,
    think,
)
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.app import MessageBox
from ag_ui_kit.terminal.channel import AnswerView, SubagentView
from ag_ui_kit.terminal.lists import HistoryScreen

HOSTILE = "\x1b]0;title\x07[@click=app.quit]x[/]"


async def _idle(app, pilot):
    """Wait until the agent has finished and the screen shows it."""
    async with asyncio.timeout(10):
        await pilot.pause()
        while app.session.status == "running":
            await pilot.pause(0.01)
        await pilot.pause(0.05)


async def _until(pilot, is_true):
    async with asyncio.timeout(10):
        while not is_true():
            await pilot.pause(0.02)


async def _send(app, pilot, text="Hello"):
    app.query_one("#message", MessageBox).write(text)
    await pilot.press("enter")
    await _idle(app, pilot)


async def _open_list(app, pilot):
    await pilot.press("ctrl+l")
    await _until(pilot, lambda: isinstance(app.focused, OptionList))
    await pilot.pause()


@pytest.fixture
def store(tmp_path):
    return ConversationStore(tmp_path / "chats.db")


# Conversations


async def test_an_earlier_conversation_is_opened(store):
    app = ChatApp(ScriptedAgent([say("One."), say("Two.")]), conversations=store)
    async with app.run_test(size=(100, 24)) as pilot:
        await _send(app, pilot, "First")
        await _open_list(app, pilot)
        assert "• First" in screen_text(app)
        await pilot.press("n")
        await _idle(app, pilot)
        assert "How can I help?" in screen_text(app)
        await _send(app, pilot, "Second")
        await _open_list(app, pilot)
        text = screen_text(app)
        assert text.index("• Second") < text.index("First")
        await pilot.press("down", "enter")
        await _until(pilot, lambda: "One." in screen_text(app))
        assert "Two." not in screen_text(app)
        assert app.focused is app.query_one("#message")


async def test_a_conversation_is_renamed_and_deleted(store):
    app = ChatApp(ScriptedAgent([say("One.")]), conversations=store)
    async with app.run_test(size=(100, 24)) as pilot:
        await _send(app, pilot, "First")
        await _open_list(app, pilot)
        await pilot.press("r")
        await pilot.pause()
        assert app.focused.value == "First"
        app.screen.query_one(Input).value = HOSTILE
        await pilot.press("enter")
        await _until(pilot, lambda: "[@click=app.quit]" in screen_text(app))
        assert "\x1b" not in screen_text(app)
        # The first button keeps the conversation
        await pilot.press("d", "enter")
        await pilot.pause(0.1)
        assert "Delete “" not in screen_text(app)
        assert await app.session.list_conversations()
        await pilot.press("d")
        await pilot.pause()
        assert "Delete “" in screen_text(app)
        await pilot.press("tab", "enter")
        await _until(pilot, lambda: "No conversations yet" in screen_text(app))
        await pilot.press("escape")
        await pilot.pause()
        assert "How can I help?" in screen_text(app)


async def test_escape_leaves_the_change_and_then_the_list(store):
    app = ChatApp(ScriptedAgent([say("One.")]), conversations=store)
    async with app.run_test(size=(100, 24)) as pilot:
        await _send(app, pilot, "First")
        await _open_list(app, pilot)
        await pilot.press("r", *"x")
        await pilot.pause()
        assert "Cancel" in screen_text(app)
        assert "Close the list" not in screen_text(app)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, HistoryScreen)
        assert "First" in screen_text(app)
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, HistoryScreen)


async def test_the_list_shows_more_and_only_the_own_user(store):
    async def fill(user, count):
        for number in range(count):
            agent = ScriptedAgent([say("Hi.")])
            app = ChatApp(agent, conversations=store, user=user)
            await app.session.send(f"{user} {number}")
            await app.session.close()

    await fill("ann", 32)
    await fill("bob", 1)
    app = ChatApp(ScriptedAgent([]), conversations=store, user="ann")
    async with app.run_test(size=(100, 50)) as pilot:
        await _open_list(app, pilot)
        text = screen_text(app)
        assert "bob" not in text
        assert "ann 2 " in text
        assert "ann 1 " not in text
        await pilot.press("end", "enter")
        await _until(pilot, lambda: "ann 0 " in screen_text(app))
        assert "Show more" not in screen_text(app)


async def test_during_a_run_another_conversation_starts(store):
    go = asyncio.Event()

    class Slow(ScriptedAgent):
        async def run(self, run_input):
            async for event in super().run(run_input):
                yield event
                await go.wait()

    app = ChatApp(Slow([say("Two orders.")]), conversations=store)
    async with app.run_test(size=(100, 24)) as pilot:
        await pilot.press(*"First", "enter")
        await _until(pilot, lambda: app.session.status == "running")
        await _open_list(app, pilot)
        await _until(pilot, lambda: "The agent is working" in screen_text(app))
        # The run would save it again
        assert "Delete" not in screen_text(app)
        await pilot.press("n")
        await _until(pilot, lambda: "How can I help?" in screen_text(app))
        go.set()
        await _open_list(app, pilot)
        await _until(pilot, lambda: "The agent is working" not in screen_text(app))
        await pilot.press("enter")
        await _until(pilot, lambda: "Two orders." in screen_text(app))


def test_quitting_keeps_what_a_run_has_brought(tmp_path):
    async def quit_during_the_run(pilot):
        await pilot.press(*"First", "enter")
        async with asyncio.timeout(10):
            while len(app.session.items) < 2:
                await pilot.pause(0.02)
        await pilot.press("ctrl+q")

    async def read():
        session = ChatSession(ScriptedAgent([]), conversations=store)
        (found,) = await session.list_conversations()
        await session.open(found.id)
        return [getattr(item, "text", "") for item in session.items]

    store = ConversationStore(tmp_path / "chats.db")
    agent = ScriptedAgent([say("word " * 300)], delay=0.02)
    app = ChatApp(agent, conversations=store)
    # The program ends with the app, so nothing goes on after it
    app.run(headless=True, auto_pilot=quit_during_the_run)
    question, answer, note = asyncio.run(read())
    assert question == "First"
    assert answer.startswith("word")
    assert note == "Stopped"


async def test_a_chat_that_keeps_nothing_has_no_list():
    app = ChatApp(ScriptedAgent([]))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("ctrl+l")
        await pilot.pause()
        assert not isinstance(app.screen, HistoryScreen)


# Several agents


async def test_the_user_chooses_the_agent(store):
    agents = {
        "Shop": ScriptedAgent([say("Two orders.")]),
        "Services " + HOSTILE: ScriptedAgent([say("All run.")]),
    }
    app = ChatApp(agents, title="Desk", conversations=store)
    async with app.run_test(size=(100, 24)) as pilot:
        await _idle(app, pilot)
        assert "Desk · Shop" in screen_text(app)
        await _send(app, pilot)
        # The focus is on a message of the first agent
        await pilot.press("ctrl+b", "ctrl+g")
        await pilot.pause()
        text = screen_text(app)
        assert "Services" in text
        assert "\x1b" not in text
        await pilot.press("down", "enter")
        await _until(pilot, lambda: "Desk · Services" in screen_text(app))
        assert "Two orders." not in screen_text(app)
        assert app.focused is app.query_one("#message")
        await pilot.press("end")
        await _send(app, pilot)
        assert "All run." in screen_text(app)
        await _open_list(app, pilot)
        assert "Hello  Shop · " in screen_text(app)
        await pilot.press("down", "enter")
        await _until(pilot, lambda: "Two orders." in screen_text(app))
        assert "Desk · Shop" in screen_text(app)


@pytest.mark.parametrize("agent", [ScriptedAgent([]), {"Shop": ScriptedAgent([])}])
async def test_one_agent_is_no_choice(agent):
    app = ChatApp(agent)
    async with app.run_test(size=(80, 24)) as pilot:
        await _idle(app, pilot)
        await pilot.press("ctrl+g")
        await pilot.pause()
        assert not app.screen.is_modal


# Sub-agents


async def test_the_work_of_a_sub_agent_closes_when_it_is_done():
    steps = [think("Look."), call_tool("find", result=1), say("Found it.")]
    agent = ScriptedAgent(
        [[delegate("services_agent", steps, description="Asks " + HOSTILE), say("Up.")]]
    )
    app = ChatApp(agent)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        text = screen_text(app)
        assert "✓ Services agent: done ▸" in text
        assert "Found it." not in text
        assert "Up." in text
        app.query_one(SubagentView).query("FoldLine").first().focus()
        await pilot.press("enter")
        await pilot.pause()
        text = screen_text(app)
        for part in ("Asks", "[@click=app.quit]", "✓ Find", "Found it."):
            assert part in text
        assert "\x1b" not in text
        # The key goes to the answers of the agent itself
        await pilot.press("ctrl+o")
        assert app.focused.item.text == "Up."


async def test_a_failed_sub_agent_stays_open_and_says_why():
    script = [delegate("research", [say("Half.")], error="no model"), say("Sorry.")]
    app = ChatApp(ScriptedAgent([script]))
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        text = screen_text(app)
        assert "! Research: failed ▾" in text
        assert "no model" in text
        assert "Half." in text


async def test_sub_agents_inside_another_one_keep_their_items():
    inner = delegate("inner", [say("Deep.")], error="broken")
    outer = delegate("outer", [inner, say("Outer text.")], error="broken")
    app = ChatApp(ScriptedAgent([[outer, say("End.")]]))
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        first, second = app.query(SubagentView)
        assert second in first.work.children
        texts = [view.item.text for view in second.query(AnswerView)]
        assert texts == ["Deep."]
        # The keys of a conversation do not reach into it
        await app.session.regenerate()
        await _idle(app, pilot)
        assert len(app.query(SubagentView)) == 0


async def test_a_question_of_a_sub_agent_is_answered():
    asks = delegate("orders", [ask_approval("cancel_order")], subagent_id="s1")
    goes_on = delegate("orders", [say("Cancelled.")], subagent_id="s1")
    app = ChatApp(ScriptedAgent([asks, [goes_on, say("Done.")]]))
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        assert "Orders: waiting for you" in screen_text(app)
        await pilot.press("tab", "enter")
        await _idle(app, pilot)
        text = screen_text(app)
        assert "✓ Orders: done ▸" in text
        assert "Done." in text


async def test_calls_in_a_row_are_grouped_inside_a_sub_agent():
    calls = [call_tool("find", result=1)] * 2
    script = [delegate("orders", calls, error="stopped"), call_tool("find", result=1)]
    app = ChatApp(ScriptedAgent([script]))
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        work = app.query_one(SubagentView).work
        assert app.query_one(".tool-group").parent is work
        app.query_one(".tool-group").focus()
        await pilot.press("enter")
        await pilot.pause()
        # The line of the calls does not close the sub-agent
        assert app.query_one(SubagentView).work.display
        assert screen_text(app).count("✓ Find ▸") == 3


async def test_a_run_that_fails_leaves_the_chat_usable():
    app = ChatApp(ScriptedAgent([[delegate("a", [fail("no model")])], say("Hi.")]))
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        await pilot.press("ctrl+r")
        await _idle(app, pilot)
        assert "Hi." in screen_text(app)


# A second Enter that arrives before the first one has closed the screen


@pytest.mark.parametrize("key", ["f3", "ctrl+l", "ctrl+g"])
async def test_enter_twice_in_a_list(store, key):
    agents = {
        "Shop": ScriptedAgent([say("One.")], repeat=True),
        "Other": ScriptedAgent([say("Two.")], repeat=True),
    }
    app = ChatApp(agents, conversations=store)
    async with app.run_test(size=(100, 24)) as pilot:
        await _send(app, pilot)
        await pilot.press(key)
        await _until(pilot, lambda: len(app.screen_stack) == 2)
        await pilot.pause(0.05)
        for _ in range(2):
            app.post_message(events.Key("enter", "\r"))
        await _until(pilot, lambda: len(app.screen_stack) == 1)
        await _idle(app, pilot)
        assert "One." in screen_text(app)
