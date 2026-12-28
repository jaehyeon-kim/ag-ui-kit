"""The inspector in the terminal: events, tools and state, and the file that `check` reads."""

import asyncio

import pytest
from ag_ui.core import TextMessageEndEvent
from terminal_screen import screen_text
from textual.widgets import OptionList, Select, Tabs

from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import Step, call_tool, say, set_state
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.box import MessageBox
from ag_ui_kit.terminal.inspector import InspectorScreen

HOSTILE = "[@click=app.quit]x[/] \x1b]0;title\x07\x1b[2J"


async def _until(pilot, is_true):
    async with asyncio.timeout(10):
        while not is_true():
            await pilot.pause(0.02)


async def _send(app, pilot, text="Hello"):
    app.query_one("#message", MessageBox).write(text)
    await pilot.press("enter")
    await pilot.pause()
    await _until(pilot, lambda: app.session.status != "running")


async def _open(app, pilot):
    await pilot.press("f12")
    await _until(pilot, lambda: isinstance(app.screen, InspectorScreen))
    await _until(pilot, lambda: isinstance(app.focused, OptionList))
    await pilot.pause()


def _orders():
    return ScriptedAgent(
        [
            [
                call_tool("list_orders", {"status": "late"}, result=[1042]),
                set_state({"late": 1}),
                say("One order is late."),
            ],
            [Step(lambda _: [TextMessageEndEvent(message_id="never-started")])],
        ]
    )


async def test_the_events_of_a_run_are_listed():
    app = ChatApp(_orders(), inspector=True)
    async with app.run_test(size=(100, 40)) as pilot:
        await _open(app, pilot)
        assert "No events yet. Send a message." in screen_text(app)
        await pilot.press("escape")
        await _send(app, pilot)
        await _open(app, pilot)
        text = screen_text(app)
        assert "Run 1" in text
        assert "RUN_STARTED" in text
        assert "TOOL_CALL_START  list_orders" in text
        # The pieces of the answer are one line
        assert text.count("TEXT_MESSAGE_CONTENT") == 1
        assert '"type": "RUN_STARTED"' in text
        await pilot.press("down")
        await _until(pilot, lambda: '"toolCallName"' in screen_text(app))
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, InspectorScreen)


async def test_the_tools_and_the_state():
    app = ChatApp(_orders(), inspector=True)
    async with app.run_test(size=(100, 40)) as pilot:
        await _open(app, pilot)
        tabs = app.screen.query_one(Tabs)
        tabs.active = "tools"
        await _until(pilot, lambda: "The agent has named" in screen_text(app))
        tabs.active = "state"
        await _until(pilot, lambda: "share no state" in screen_text(app))
        await pilot.press("escape")
        await _send(app, pilot)
        await _open(app, pilot)
        tabs = app.screen.query_one(Tabs)
        tabs.active = "tools"
        await _until(pilot, lambda: "list_orders  calls: 1" in screen_text(app))
        assert "RUN_STARTED" not in screen_text(app)
        tabs.active = "state"
        await _until(pilot, lambda: '"late": 1' in screen_text(app))


async def test_the_screen_follows_the_newest_run_unless_the_user_chose_another():
    agent = ScriptedAgent([say("One."), say("Two."), say("Three.")])
    app = ChatApp(agent, inspector=True)
    async with app.run_test(size=(100, 40)) as pilot:
        await _send(app, pilot)
        await _open(app, pilot)
        runs = app.screen.query_one(Select)
        assert runs.value == 1
        await app.session.send("Again")
        await _until(pilot, lambda: runs.value == 2)
        await _until(pilot, lambda: "Two." in screen_text(app))
        runs.value = 1
        await _until(pilot, lambda: "One." in screen_text(app))
        await app.session.send("Again")
        await _until(pilot, lambda: len(app.screen._numbers) == 3)
        assert runs.value == 1
        assert "Three." not in screen_text(app)


async def test_the_last_line_stays_chosen_while_events_arrive():
    app = ChatApp(ScriptedAgent([say("One.")]), inspector=True)
    async with app.run_test(size=(100, 40)) as pilot:
        await _open(app, pilot)
        inspector = app.session.inspector
        with inspector.run("") as run:
            inspector.add(run, '{"type": "RUN_STARTED"}')
            inspector.add(run, '{"type": "STEP_STARTED", "stepName": "a"}')
            lines = app.screen.query_one(OptionList)
            await _until(pilot, lambda: lines.option_count == 2)
            assert lines.highlighted == 0
            inspector.add(run, '{"type": "STEP_FINISHED", "stepName": "a"}')
            await _until(pilot, lambda: lines.option_count == 3)
            assert lines.highlighted == 0
            await pilot.press("end")
            inspector.add(run, '{"type": "STEP_STARTED", "stepName": "b"}')
            await _until(pilot, lambda: lines.option_count == 4)
            assert lines.highlighted == 3
            await _until(pilot, lambda: '"stepName": "b"' in screen_text(app))


async def test_a_broken_rule_is_named_and_the_file_is_saved(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = ChatApp(_orders(), inspector=True)
    async with app.run_test(size=(120, 40), notifications=True) as pilot:
        await _open(app, pilot)
        await pilot.press("s")
        await pilot.pause()
        assert not list(tmp_path.iterdir())
        await pilot.press("escape")
        await _send(app, pilot)
        await _send(app, pilot)
        await _open(app, pilot)
        assert "The run failed:" in screen_text(app)
        run = app.session.inspector.runs[-1]
        await pilot.press("s")
        await _until(pilot, lambda: "Saved as events-" in screen_text(app))
        file = tmp_path / run.file_name()
        assert file.read_text(encoding="utf-8") == run.as_stream()
        file.write_text("mine", encoding="utf-8")
        await pilot.press("s")
        await _until(pilot, lambda: len(list(tmp_path.iterdir())) == 2)
        # A file that is there already is never written over
        assert file.read_text(encoding="utf-8") == "mine"


async def test_a_folder_that_takes_no_file_is_no_end_of_the_chat(monkeypatch):
    def refuse(*args, **options):
        raise PermissionError("no room [bold]here[/]")

    app = ChatApp(_orders(), inspector=True)
    async with app.run_test(size=(120, 40), notifications=True) as pilot:
        await _send(app, pilot)
        await _open(app, pilot)
        monkeypatch.setattr("pathlib.Path.open", refuse)
        await pilot.press("s")
        await _until(pilot, lambda: "The events were not saved" in screen_text(app))
        assert "[bold]here[/]" in screen_text(app)


async def test_texts_of_the_agent_are_shown_as_they_are():
    agent = ScriptedAgent(
        [
            [
                call_tool(HOSTILE, {"a": HOSTILE}, result=HOSTILE),
                set_state({HOSTILE: HOSTILE}),
                say(HOSTILE),
            ]
        ]
    )
    app = ChatApp({f"Shop {HOSTILE}": agent, "Other": agent}, inspector=True)
    async with app.run_test(size=(120, 40)) as pilot:
        await _send(app, pilot)
        await _open(app, pilot)
        tabs = app.screen.query_one(Tabs)
        shown = []
        for tab, wanted in (("events", "RUN_"), ("tools", "calls"), ("state", '"[')):
            tabs.active = tab
            await _until(pilot, lambda wanted=wanted: wanted in screen_text(app))
            shown.append(screen_text(app))
        for text in shown:
            assert "[@click=app.quit]x[/]" in text
            assert "\x1b" not in text
            assert "\x07" not in text


@pytest.mark.parametrize("inspector", [False, True])
async def test_the_key_works_only_when_asked_for(inspector):
    app = ChatApp(_orders(), inspector=inspector)
    async with app.run_test(size=(100, 24)) as pilot:
        await pilot.press("f12")
        await pilot.pause()
        assert isinstance(app.screen, InspectorScreen) is inspector
