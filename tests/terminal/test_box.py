"""The message box in the terminal: commands, files, messages that wait and changed ones."""

import asyncio
import os

import pytest
from ag_ui.core import AgentCapabilities
from terminal_screen import screen_text
from textual.widgets import Input

from ag_ui_kit import Attachments, Command, ScriptedAgent
from ag_ui_kit.client.items import MessageItem
from ag_ui_kit.client.scripted import ask_approval, fail, say
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.box import (
    EditBox,
    FileLine,
    MessageBox,
    WaitingLine,
    _as_typed,
    paths_for,
)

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


def _box(app):
    return app.query_one("#message", MessageBox)


async def _send(app, pilot, text="Hello"):
    _box(app).write(text)
    await pilot.press("enter")
    await _idle(app, pilot)


def _footer(app):
    return [
        active.binding.description
        for active in app.screen.active_bindings.values()
        if active.binding.show
    ]


class _SlowAgent(ScriptedAgent):
    """Waits in its first run until the test lets it go on."""

    def __init__(self, script):
        super().__init__(script)
        self.go = asyncio.Event()

    async def run(self, run_input):
        async for event in super().run(run_input):
            yield event
            await self.go.wait()


# Messages that wait


async def test_a_message_during_a_run_waits_and_is_sent_after_it():
    agent = _SlowAgent([say("One."), say("Two.")])
    app = ChatApp(agent)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press(*"First", "enter")
        await pilot.pause(0.05)
        await pilot.press(*"Second", "enter")
        await pilot.pause(0.05)
        text = screen_text(app)
        assert "Sent when the agent is done" in text
        assert "Second" in text
        assert _box(app).text == ""
        agent.go.set()
        await _idle(app, pilot)
        text = screen_text(app)
        assert "Two." in text
        assert "Sent when the agent is done" not in text
    assert agent.inputs[1].messages[-1].content == "Second"


async def test_a_message_that_waits_is_changed_or_taken_away():
    agent = _SlowAgent([say("One.")])
    app = ChatApp(agent)
    async with app.run_test(size=(80, 24)) as pilot:
        for text in ("First", "Second", "Third"):
            await pilot.press(*text, "enter")
            await pilot.pause(0.05)
        assert "Edit" in _footer(app)
        await pilot.press("ctrl+b", "ctrl+b", "delete")
        await pilot.pause(0.05)
        assert [message.text for message in app.session.waiting] == ["Third"]
        assert app.focused is _box(app)
        await pilot.press(*"typed")
        await pilot.press("ctrl+b", "enter")
        await pilot.pause(0.05)
        assert app.session.waiting == []
        assert not app.query(WaitingLine)
        assert _box(app).text == "Third\n\ntyped"
        await pilot.press("escape")
        await _idle(app, pilot)
    assert len(agent.inputs) == 1


async def test_escape_on_a_line_goes_back_and_does_not_stop_the_run():
    app = ChatApp(_SlowAgent([say("One.")]))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press(*"First", "enter")
        await pilot.pause(0.05)
        await pilot.press(*"Second", "enter")
        await pilot.pause(0.05)
        await pilot.press("ctrl+b", "escape")
        assert app.focused is _box(app)
        assert app.session.status == "running"


async def test_messages_that_wait_come_back_when_the_run_stops():
    app = ChatApp(_SlowAgent([say("One.")]))
    async with app.run_test(size=(80, 24)) as pilot:
        for text in ("First", "Second", "Third"):
            await pilot.press(*text, "enter")
            await pilot.pause(0.05)
        await pilot.press(*"typed", "escape")
        await _idle(app, pilot)
        assert _box(app).text == "Second\n\nThird\n\ntyped"
        assert not app.query(WaitingLine)


async def test_the_box_is_locked_while_a_question_waits():
    agent = ScriptedAgent([ask_approval("cancel_order"), say("Done.")])
    app = ChatApp(agent)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        assert _box(app).disabled
        assert app.focused is None
        await pilot.press("escape")
        await _idle(app, pilot)
        assert app.focused is _box(app)


# A sent message


async def test_a_sent_message_is_changed():
    agent = ScriptedAgent([say("One."), say("Two."), say("Three.")])
    app = ChatApp(agent)
    async with app.run_test(size=(80, 30)) as pilot:
        assert "Edit" not in _footer(app)
        await _send(app, pilot, "First")
        await _send(app, pilot, "Second")
        await pilot.press("ctrl+b", "ctrl+b", "enter")
        await pilot.pause()
        assert "The messages below this one are removed." in screen_text(app)
        await pilot.press(*" again", "enter")
        await _idle(app, pilot)
        text = screen_text(app)
        assert "First again" in text
        assert "Three." in text
        assert "Two." not in text
        assert not app.query(EditBox)
        assert app.focused is _box(app)
    assert agent.inputs[2].messages[-1].content == "First again"


async def test_escape_leaves_a_sent_message_as_it_is():
    agent = ScriptedAgent([say("One.")])
    app = ChatApp(agent)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "First")
        await pilot.press("ctrl+b", "enter", *" again", "escape")
        await pilot.pause()
        text = screen_text(app)
        assert "First" in text
        assert "again" not in text
        assert "removed" not in text
        await pilot.press("escape")
        assert app.focused is _box(app)
    assert len(agent.inputs) == 1


# Commands


def _commands(called):
    def late(argument, session):
        called.append(argument)
        return f"Which orders of {argument or 'all shops'} are late?"

    def clear(argument, session):
        called.append("clear")

    def broken(argument, session):
        raise RuntimeError("no printer")

    return [
        Command("late", "Ask for late orders", late),
        Command("clear", "Forget the filter " + HOSTILE, clear),
        Command("label", "Print a label", broken),
    ]


async def test_a_slash_opens_the_commands_and_the_keys_choose_one():
    called = []
    agent = ScriptedAgent([say("None.")])
    app = ChatApp(agent, commands=_commands(called))
    async with app.run_test(size=(100, 24)) as pilot:
        await pilot.press("slash")
        await pilot.pause()
        text = screen_text(app)
        assert "Ask for late orders" in text
        assert "[@click=app.quit]" in text
        assert "\x1b" not in text
        await pilot.press("l")
        await pilot.pause()
        assert "Forget the filter" not in screen_text(app)
        await pilot.press("down", "up", "enter")
        await pilot.pause()
        assert _box(app).text == "/late "
        assert "Ask for late orders" not in screen_text(app)
        await pilot.press(*"Main", "enter")
        await _idle(app, pilot)
    assert called == ["Main"]
    assert agent.inputs[0].messages[-1].content == "Which orders of Main are late?"


async def test_enter_on_a_whole_name_runs_the_command():
    called = []
    app = ChatApp(ScriptedAgent([]), commands=_commands(called))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press(*"/clear", "enter")
        await _idle(app, pilot)
        assert _box(app).text == ""
    assert called == ["clear"]


async def test_escape_closes_the_commands_until_the_text_changes():
    app = ChatApp(ScriptedAgent([]), commands=_commands([]))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("slash", "escape")
        await pilot.pause()
        assert "Ask for late orders" not in screen_text(app)
        assert _box(app).text == "/"
        await pilot.press("l", "tab")
        await pilot.pause()
        assert _box(app).text == "/late "


async def test_a_command_is_taken_with_a_click():
    app = ChatApp(ScriptedAgent([]), commands=_commands([]))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("slash")
        await pilot.pause()
        await pilot.click("#commands", offset=(3, 1))
        await pilot.pause()
        assert _box(app).text == "/clear "
        assert app.focused is _box(app)


async def test_a_command_that_fails_puts_the_text_back(tmp_path):
    (tmp_path / "note.txt").write_text("Call Ana")
    app = ChatApp(ScriptedAgent([]), commands=_commands([]), attachments=Attachments())
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        await _add(app, pilot, tmp_path / "note.txt")
        await pilot.press(*"/label 7", "enter")
        await _until(pilot, lambda: "/label failed" in screen_text(app))
        assert _box(app).text == "/label 7"
        assert [line.file.name for line in app.query(FileLine)] == ["note.txt"]


async def test_a_command_without_a_message_keeps_the_files(tmp_path):
    (tmp_path / "note.txt").write_text("Call Ana")
    app = ChatApp(ScriptedAgent([]), commands=_commands([]), attachments=Attachments())
    async with app.run_test(size=(80, 24)) as pilot:
        await _add(app, pilot, tmp_path / "note.txt")
        await pilot.press(*"/clear", "enter")
        await _idle(app, pilot)
        assert _box(app).text == ""
        assert len(app.query(FileLine)) == 1


# Files


async def _add(app, pilot, path):
    """Type a path and add its file."""
    count = len(app.query(FileLine))
    await pilot.press("ctrl+p")
    app.query_one("#path Input", Input).value = str(path)
    await pilot.pause()
    await pilot.press("enter")
    await _until(pilot, lambda: len(app.query(FileLine)) > count)
    await pilot.pause()


async def test_a_path_is_completed_and_the_file_is_sent(tmp_path):
    folder = tmp_path / "orders"
    folder.mkdir()
    (folder / "late.txt").write_text("1042")
    (folder / "tool.exe").write_bytes(b"MZ")
    agent = ScriptedAgent([say("One order.")])
    app = ChatApp(agent, attachments=Attachments(types=["text/*"]))
    # The folder of a test has a long path on Windows
    async with app.run_test(size=(200, 24)) as pilot:
        assert "Add files" in _footer(app)
        await pilot.press("ctrl+p")
        app.query_one("#path Input", Input).value = f"{tmp_path}/o"
        await _until(pilot, lambda: f"orders{os.sep}" in screen_text(app))
        await pilot.press("tab")
        await _until(pilot, lambda: "late.txt" in screen_text(app))
        # The agent takes no such file, so the list leaves it out
        assert "tool.exe" not in screen_text(app)
        await pilot.press("enter")
        await _until(pilot, lambda: bool(app.query(FileLine)))
        await pilot.pause()
        assert app.focused is _box(app)
        assert "late.txt · 4 B" in screen_text(app)
        await pilot.press("enter")
        await _idle(app, pilot)
        assert not app.query(FileLine)
        assert "+ late.txt · 4 B" in screen_text(app)
    (message,) = [i for i in app.session.items if isinstance(i, MessageItem)][:1]
    assert message.attachments[0].data == b"1042"


async def test_a_file_is_taken_away(tmp_path):
    (tmp_path / "a.txt").write_text("a")
    app = ChatApp(ScriptedAgent([]), attachments=Attachments())
    async with app.run_test(size=(80, 24)) as pilot:
        # Two equal files are two lines
        await _add(app, pilot, tmp_path / "a.txt")
        await _add(app, pilot, tmp_path / "a.txt")
        app.query(FileLine).last().focus()
        await pilot.press("backspace")
        await pilot.pause()
        assert len(app.query(FileLine)) == 1
        assert app.focused is _box(app)


async def test_a_refused_file_says_why_and_the_line_stays_open(tmp_path):
    (tmp_path / "big.txt").write_text("too long")
    app = ChatApp(ScriptedAgent([]), attachments=Attachments(max_size=3))
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        await pilot.press("ctrl+p")
        app.query_one("#path Input", Input).value = str(tmp_path / "big.txt")
        await pilot.press("enter")
        await _until(pilot, lambda: "larger than" in screen_text(app))
        assert app.query_one("#path").display
        await pilot.press("escape")
        await pilot.pause()
        assert not app.query_one("#path").display
        assert app.focused is _box(app)


@pytest.mark.parametrize("typed", ["x" * 3000, "~nobody-here/orders.txt"])
async def test_a_path_that_no_computer_has_is_refused(typed):
    """The system refuses the question itself, which ended the program. Enter came before
    the list of the new text, so a file of the list before was added."""
    app = ChatApp(ScriptedAgent([]), attachments=Attachments())
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        await pilot.press("ctrl+p")
        app.query_one("#path Input", Input).value = typed
        await pilot.press("enter")
        await _until(pilot, lambda: bool(app._notifications))
        (told,) = app._notifications
        assert told.message.endswith("cannot be read.")
        assert app.query_one("#path").display
        assert not app.query(FileLine)


async def test_a_dropped_file_has_a_path_for_a_shell(tmp_path):
    (tmp_path / "late orders.txt").write_text("1042")
    app = ChatApp(ScriptedAgent([]), attachments=Attachments())
    async with app.run_test(size=(80, 24)) as pilot:
        spaced = str(tmp_path / "late orders.txt").replace(" ", "\\ ")
        # A terminal on Windows writes quotes
        quoted = f'"{tmp_path / "late orders.txt"}"'
        await _add(app, pilot, quoted if os.name == "nt" else spaced)
        await _add(app, pilot, f"'{tmp_path / 'late orders.txt'}' ")
        assert len(app.query(FileLine)) == 2


async def test_an_agent_that_takes_no_files_is_not_asked_for_a_path():
    capabilities = AgentCapabilities.model_validate(
        {"multimodal": {"input": {"image": False, "pdf": False, "file": False}}}
    )
    agent = ScriptedAgent([], capabilities=capabilities)
    app = ChatApp(agent, attachments=Attachments())
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        await _idle(app, pilot)
        await pilot.press("ctrl+p")
        await _until(pilot, lambda: "The agent takes no files" in screen_text(app))
        assert not app.query_one("#path").display


async def test_a_chat_without_files_offers_none():
    app = ChatApp(ScriptedAgent([]))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("ctrl+p")
        assert not app.query_one("#path").display
        assert "Add files" not in _footer(app)


async def test_files_of_a_failed_run_come_back(tmp_path):
    (tmp_path / "a.txt").write_text("a")

    class Slow(_SlowAgent):
        pass

    app = ChatApp(Slow([fail("no model")]), attachments=Attachments())
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press(*"First", "enter")
        await pilot.pause(0.05)
        await _add(app, pilot, tmp_path / "a.txt")
        await pilot.press("enter")
        await pilot.pause(0.05)
        assert "a.txt" in screen_text(app)
        assert not app.query(FileLine)
        app.session.agent.go.set()
        await _idle(app, pilot)
        assert len(app.query(FileLine)) == 1


def test_a_path_lists_what_begins_with_it(tmp_path, monkeypatch):
    for name in ("b.txt", "Ba.txt", ".hidden"):
        (tmp_path / name).write_text("x")
    if os.name != "nt":
        # Windows refuses such a name
        (tmp_path / "bell\x07.txt").write_text("x")
    (tmp_path / "bin").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("USERPROFILE" if os.name == "nt" else "HOME", str(tmp_path))
    assert paths_for("b") == ["b.txt", "Ba.txt", f"bin{os.sep}"]
    assert paths_for(".h") == [".hidden"]
    assert paths_for("~/bi") == [os.path.join("~", "bin", "")]
    assert paths_for("~") == [f"~{os.sep}"]


@pytest.mark.skipif(os.name != "nt", reason="the path of a Windows network drive")
def test_a_dropped_file_of_a_network_drive():
    assert str(_as_typed('"\\\\server\\share\\a.txt"')) == "\\\\server\\share\\a.txt"


@pytest.mark.parametrize("begun", ["/no/such/folder/a", "a\0b/c", "~nobody-here/x"])
def test_a_path_that_cannot_be_read_lists_nothing(begun):
    assert paths_for(begun) == []
