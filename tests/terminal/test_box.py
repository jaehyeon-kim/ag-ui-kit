"""The message box in the terminal: commands, files, messages that wait and changed ones."""

import asyncio
import os

import pytest
from ag_ui.core import AgentCapabilities
from terminal_screen import screen_text
from textual import events
from textual.screen import ModalScreen
from textual.widgets import Button as PlainButton
from textual.widgets import Input

from ag_ui_kit import (
    Attachments,
    Card,
    Command,
    ComponentRegistry,
    ConversationStore,
    Option,
    ScriptedAgent,
    Select,
)
from ag_ui_kit.client.items import MessageItem
from ag_ui_kit.client.scripted import ask_approval, call_tool, fail, say
from ag_ui_kit.models import Button, Rating
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.box import (
    EditBox,
    FileLine,
    MessageBox,
    PathBox,
    WaitingLine,
    _as_typed,
    paths_for,
)
from ag_ui_kit.terminal.cards import CardButton
from ag_ui_kit.terminal.cards.forms import CardBoxes, Stars
from ag_ui_kit.terminal.channel import SaidView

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
        await pilot.press("end", "enter")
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
        await pilot.press("end", "enter")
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


async def test_enter_twice_adds_a_file_once(tmp_path):
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")
    app = ChatApp(
        ScriptedAgent([]), attachments=Attachments(types=["text/plain"], max_count=1)
    )
    async with app.run_test(size=(100, 24)) as pilot:
        await pilot.press("ctrl+p")
        box = app.query_one(PathBox)
        box._input.value = str(tmp_path / "a.txt")
        await pilot.pause(0.1)
        for _ in range(2):
            app.post_message(events.Key("enter", "\r"))
        async with asyncio.timeout(10):
            while box.display:
                await pilot.pause(0.02)
        await pilot.pause(0.1)
        assert [file.name for file in app._files] == ["a.txt"]


async def test_enter_twice_in_a_changed_message():
    app = ChatApp(ScriptedAgent([say("One."), say("Two.")]))
    async with app.run_test(size=(100, 24)) as pilot:
        await pilot.press("H", "i", "enter")
        async with asyncio.timeout(10):
            while len(app.session.items) < 2 or app.session.status != "idle":
                await pilot.pause(0.02)
        (said,) = app.query(SaidView)
        said.focus()
        await pilot.press("enter")
        async with asyncio.timeout(10):
            while not said.query(EditBox):
                await pilot.pause(0.02)
        await pilot.press("end")
        await pilot.pause(0.05)
        for _ in range(2):
            app.post_message(events.Key("enter", "\r"))
        async with asyncio.timeout(10):
            # The chat is empty for a moment, between the old message and the new one
            while [item.text for item in app.session.items][-1:] != ["Two."]:
                await pilot.pause(0.02)


@pytest.mark.parametrize("size", [40, 100])
async def test_a_table_with_a_column_without_words(size):
    """Its first head is empty, as in most tables that compare things."""
    text = "| | Bike | Car |\n|---|---|---|\n| | 2 | 4 |\n"
    app = ChatApp(ScriptedAgent([say(text)], delay=0.01))
    async with app.run_test(size=(size, 24)) as pilot:
        await pilot.press("H", "i", "enter")
        async with asyncio.timeout(10):
            while len(app.session.items) < 2 or app.session.status != "idle":
                await pilot.pause(0.02)
        await pilot.pause(0.05)
        assert "Bike" in screen_text(app)


@pytest.mark.skipif(os.name == "nt", reason="a link needs a right on Windows")
def test_a_link_to_itself_does_not_hide_the_files(tmp_path):
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")
    (tmp_path / "loop").symlink_to("loop")
    names = [os.path.basename(path) for path in paths_for(f"{tmp_path}{os.sep}")]
    assert names == ["a.txt", "loop"]


def _press(app, *keys):
    """Send keys in one piece, as from a slow connection."""
    for key in keys:
        app.post_message(events.Key(key, key if len(key) == 1 else None))


async def test_a_command_that_arrives_in_one_piece_runs():
    """The list still belongs to the text before."""
    ran = []
    commands = [
        Command(
            name=name,
            description=name,
            run=lambda session, text, name=name: ran.append(name),
        )
        for name in ("address", "new")
    ]
    app = ChatApp(ScriptedAgent([]), commands=commands)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("slash")
        await pilot.pause(0.05)
        _press(app, *"new", "enter")
        await _until(pilot, lambda: ran)
        assert (ran, _box(app).text) == (["new"], "")


@pytest.mark.parametrize("key", ["delete", "enter"])
async def test_a_key_twice_on_a_waiting_message(key):
    agent = _SlowAgent([say("One.")])
    app = ChatApp(agent)
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        for text in ("First", "Second"):
            await pilot.press(*text, "enter")
            await pilot.pause(0.05)
        await pilot.press("ctrl+b")
        _press(app, key, key)
        await _until(pilot, lambda: not app.session.waiting)
        await pilot.pause(0.05)
        assert not list(app._notifications)
        agent.go.set()
        await _idle(app, pilot)


async def _with_a_draft(app, pilot):
    """Two turns, and a message that the user has begun to write."""
    for text in ("one", "two"):
        await app.session.send(text)
    _box(app).write("half a dra")
    await pilot.pause(0.05)


async def _edit_a_message(app, pilot, path):
    app.query(SaidView).last().focus()
    await pilot.press("enter")
    await _until(pilot, lambda: app.query(EditBox))
    app.query_one(EditBox).text = "two agai"
    await pilot.press("end", "n")
    return lambda: "two again" in _texts(app)


async def _open_a_message(app, pilot, path):
    app.query(SaidView).first().focus()
    return lambda: app.query(EditBox)


async def _open_a_conversation(app, pilot, path):
    await app.session.new()
    await pilot.pause(0.05)
    _box(app).text = "half a dra"
    await pilot.press("ctrl+l")
    await _until(pilot, lambda: app.screen.focused is not None and app.screen.is_modal)
    return lambda: not app.screen.is_modal


async def _name_a_file(app, pilot, path):
    await pilot.press("ctrl+p")
    app.query_one(PathBox)._input.value = str(path)
    await pilot.pause(0.1)
    return lambda: not app.query_one(PathBox).display


async def _take_an_earlier_message(app, pilot, path):
    await pilot.press("f3")
    await _until(pilot, lambda: app.screen.focused is not None and app.screen.is_modal)
    return lambda: not app.screen.is_modal


def _card(widget, kind):
    """Press Enter on a control of a card, which starts a run."""

    async def prepare(app, pilot, path):
        app.session.cards.tool("find")(lambda result: Card(widgets=[widget]))
        await app.session.send("card")
        await _until(pilot, lambda: app.query(kind))
        await pilot.pause(0.05)
        control = app.query(kind).first()
        if isinstance(control, CardBoxes):
            control.highlighted = 0
        elif isinstance(control, Stars):
            control.show(3)
        count = len(app.session.items)
        control.focus()
        await _until(pilot, lambda: app.focused is control)
        return lambda: len(app.session.items) >= count + 2

    return prepare


_press_a_button = _card(Button(id="go", label="Go on"), CardButton)
_choose_from_a_list = _card(
    Select(
        id="size", label="Size", options=[Option(value="a", label="A")], look="list"
    ),
    CardBoxes,
)
_give_stars = _card(Rating(id="stars", label="Stars"), Stars)


def _answer(run):
    """Answer with a card when the user asks for one."""
    if run.messages[-1].content == "card":
        return [call_tool("find", result="x"), say("Here.")]
    return say("Answer.")


def _texts(app):
    return [getattr(item, "text", "") for item in app.session.items]


def _enter(app):
    app.post_message(events.Key("enter", "\r"))


@pytest.mark.parametrize(
    "prepare",
    [
        _edit_a_message,
        _open_a_message,
        _open_a_conversation,
        _name_a_file,
        _take_an_earlier_message,
        _press_a_button,
        _choose_from_a_list,
        _give_stars,
    ],
)
async def test_a_second_quick_enter_reaches_nothing_else(
    prepare, tmp_path, monkeypatch
):
    path = tmp_path / "a.txt"
    path.write_text("x", encoding="utf-8")
    app = ChatApp(
        ScriptedAgent([_answer], repeat=True),
        conversations=ConversationStore(tmp_path / "chats.db"),
        attachments=Attachments(),
        cards=ComponentRegistry(),
    )
    async with app.run_test(size=(100, 30)) as pilot:
        await _with_a_draft(app, pilot)
        has_moved = await prepare(app, pilot, path)
        _enter(app)
        monkeypatch.setattr(
            "ag_ui_kit.terminal.app._SECOND_ENTER", 60
        )  # a slow computer
        await _until(pilot, has_moved)
        await _until(pilot, lambda: app.session.status == "idle")
        count, draft = len(app.session.items), _box(app).text
        for _ in range(3):  # a key that is held down
            _enter(app)
            await pilot.pause(0.05)
        await _until(pilot, lambda: app.session.status == "idle")
        assert (len(app.session.items), _box(app).text) == (count, draft)


async def test_a_second_enter_that_no_widget_took_reaches_nothing_else():
    """The app looks for a binding of what has the focus by then."""
    app = ChatApp(ScriptedAgent([say("Answer.")], repeat=True))
    async with app.run_test(size=(100, 30)) as pilot:
        await _with_a_draft(app, pilot)
        said = app.query(SaidView)
        said.first().focus()
        await _until(pilot, lambda: app.focused is said.first())
        # What the first Enter was on, while the next one is on its way
        app._last_enter = (0, app.query_one("#message", MessageBox))
        app._last_enter[1].display = False
        key = events.Key("enter", "\r")
        key._set_forwarded()
        app.post_message(key)
        await pilot.pause(0.1)
        assert not app.query(EditBox)


async def test_a_second_quick_enter_presses_nothing_on_another_screen(monkeypatch):
    pressed = []

    class Dialog(ModalScreen[None]):
        def compose(self):
            yield PlainButton("Delete")

        def on_button_pressed(self):
            pressed.append(True)

    command = Command(
        name="open",
        description="Open",
        run=lambda session, text: app.push_screen(Dialog()) and None,
    )
    app = ChatApp(ScriptedAgent([]), commands=[command])
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.press("slash", *"open")
        await pilot.pause(0.05)
        _enter(app)
        monkeypatch.setattr(
            "ag_ui_kit.terminal.app._SECOND_ENTER", 60
        )  # a slow computer
        await _until(pilot, lambda: app.screen.is_modal and app.focused is not None)
        for _ in range(3):
            _enter(app)
            await pilot.pause(0.05)
        assert not pressed


async def test_a_key_that_is_held_down_starts_the_time_again(monkeypatch):
    """The terminal repeats the key for longer than the half second."""
    clock = [100.0]
    monkeypatch.setattr("ag_ui_kit.terminal.app.monotonic", lambda: clock[0])
    app = ChatApp(ScriptedAgent([say("Answer.")], repeat=True))
    async with app.run_test(size=(100, 30)) as pilot:
        await _with_a_draft(app, pilot)
        has_moved = await _edit_a_message(app, pilot, None)
        _enter(app)
        await _until(pilot, has_moved)
        await _until(pilot, lambda: app.session.status == "idle")
        count = len(app.session.items)
        for _ in range(5):
            clock[0] += 0.3
            _enter(app)
            await pilot.pause(0.02)
        assert (len(app.session.items), _box(app).text) == (count, "half a dra")


@pytest.mark.parametrize("by", ["time", "another key", "a paste", "a click"])
async def test_a_later_enter_sends_the_draft(by, monkeypatch):
    app = ChatApp(ScriptedAgent([say("Answer.")], repeat=True))
    async with app.run_test(size=(100, 30)) as pilot:
        await _with_a_draft(app, pilot)
        has_moved = await _edit_a_message(app, pilot, None)
        _enter(app)
        await _until(pilot, has_moved)
        await _until(pilot, lambda: app.session.status == "idle")
        if by == "time":
            monkeypatch.setattr("ag_ui_kit.terminal.app._SECOND_ENTER", 0)
        elif by == "a paste":
            app.post_message(events.Paste("w"))
        elif by == "a click":
            await pilot.click(_box(app))
        else:
            await pilot.press("w")
        _enter(app)
        said = "half a dra" if by in ("time", "a click") else "half a draw"
        await _until(pilot, lambda: said in _texts(app))
