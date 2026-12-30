"""Earlier messages, the editor, comments, times and notices in the terminal."""

import asyncio
import contextlib
import os
import re
import sys
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from terminal_screen import screen_text
from textual import events
from textual.widgets import Input, OptionList

from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent
from ag_ui_kit.client.scripted import ask_approval, call_tool, say
from ag_ui_kit.terminal import ChatApp, earlier
from ag_ui_kit.terminal.box import MessageBox
from ag_ui_kit.terminal.channel import AnswerView, CommentBox
from ag_ui_kit.terminal.earlier import EarlierScreen
from ag_ui_kit.terminal.lists import HistoryScreen
from ag_ui_kit.terminal.notices import Notices
from ag_ui_kit.terminal.text import clock

HOSTILE = "\x1b]0;title\x07[@click=app.quit]x[/]"


async def _idle(app, pilot):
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


async def _keys(app, pilot, *keys):
    await pilot.press(*keys)
    await _idle(app, pilot)


def _says(text="Yes."):
    return ScriptedAgent([say(text)], repeat=True)


@pytest.fixture
def store(tmp_path):
    return ConversationStore(tmp_path / "chats.db")


# Earlier messages


async def test_up_and_down_go_through_the_earlier_messages():
    app = ChatApp(_says())
    async with app.run_test(size=(80, 24)) as pilot:
        box = app.query_one("#message", MessageBox)
        await pilot.press("up")
        assert box.text == ""
        for text in ("One", "Two\nlines", "Two\nlines", "Three"):
            await _send(app, pilot, text)
        box.write("half a")
        await pilot.press("up")
        assert box.text == "Three"
        # The same message twice is one step, and the cursor first crosses its lines
        await pilot.press("up")
        assert box.text == "Two\nlines"
        await pilot.press("up", "up")
        assert box.text == "One"
        await pilot.press("up")
        assert box.text == "One"
        await pilot.press("down", "down", "down")
        assert box.text == "half a"
        await pilot.press("down")
        assert box.text == "half a"


async def test_a_changed_message_is_the_new_beginning():
    app = ChatApp(_says())
    async with app.run_test(size=(80, 24)) as pilot:
        box = app.query_one("#message", MessageBox)
        await _send(app, pilot, "One")
        await _send(app, pilot, "Two")
        await pilot.press("up", "!", "up")
        assert box.text == "Two"
        await pilot.press("down")
        assert box.text == "Two!"


async def test_up_moves_inside_a_long_line_first():
    app = ChatApp(_says())
    async with app.run_test(size=(40, 24)) as pilot:
        box = app.query_one("#message", MessageBox)
        await _send(app, pilot, "One")
        long = "word " * 20
        box.write(long)
        await pilot.press("up")
        assert box.text == long
        await pilot.press(*["up"] * 4)
        assert box.text == "One"


async def test_a_search_brings_an_earlier_message_back():
    app = ChatApp(_says())
    async with app.run_test(size=(80, 24)) as pilot:
        box = app.query_one("#message", MessageBox)
        await pilot.press("f3")
        assert not isinstance(app.screen, EarlierScreen)
        for text in ("Blue coat", "Red coat " + HOSTILE, "Scarf"):
            await _send(app, pilot, text)
        await pilot.press("f3")
        await pilot.pause()
        text = screen_text(app)
        assert "\x1b" not in text
        assert text.index("Scarf") < text.index("Red coat") < text.index("Blue coat")
        await pilot.press(*"COAT", "down")
        await pilot.pause()
        assert app.screen.query_one(OptionList).option_count == 2
        await pilot.press("enter")
        await pilot.pause()
        assert box.text == "Blue coat"
        assert app.focused is box
        # Nothing fits, and Escape leaves the box as it is
        await pilot.press("f3", *"xyz", "enter")
        await pilot.pause()
        assert isinstance(app.screen, EarlierScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert box.text == "Blue coat"


# The editor


def _editor(tmp_path, monkeypatch, body):
    """Make a program that stands for an editor, and let the app run it without a terminal."""
    script = tmp_path / "an editor.py"
    script.write_text(f"import sys\npath = sys.argv[-1]\n{body}\n", encoding="utf-8")
    quote = '"' if os.name == "nt" else "'"
    monkeypatch.setenv("EDITOR", f"{sys.executable} {quote}{script}{quote}")
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.setattr(ChatApp, "suspend", lambda self: contextlib.nullcontext())


@pytest.mark.skipif(os.name == "nt", reason="the paths of the test need POSIX quotes")
async def test_the_editor_changes_the_message(tmp_path, monkeypatch):
    log = tmp_path / "path.txt"
    body = (
        "import os, stat\n"
        f"open({str(log)!r}, 'w').write(path + ' ' + oct(os.stat(path).st_mode & 0o77))\n"
        "text = open(path, encoding='utf-8').read()\n"
        "open(path, 'w', encoding='utf-8').write(text + ' ünd\\nmore\\n')"
    )
    _editor(tmp_path, monkeypatch, body)
    app = ChatApp(_says())
    async with app.run_test(size=(80, 24)) as pilot:
        box = app.query_one("#message", MessageBox)
        box.write("One")
        await pilot.press("f4")
        await _until(pilot, lambda: box.text != "One")
        assert box.text == "One ünd\nmore"
        assert app.focused is box
        assert not app._is_editing
    path = log.read_text().split(" ")[0]
    assert not os.path.exists(path)


@pytest.mark.skipif(os.name == "nt", reason="the paths of the test need POSIX quotes")
async def test_an_editor_that_fails_leaves_the_message(tmp_path, monkeypatch):
    _editor(tmp_path, monkeypatch, "open(path, 'w').write('x')\nsys.exit(1)")
    app = ChatApp(_says())
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        box = app.query_one("#message", MessageBox)
        box.write("One")
        await pilot.press("f4")
        await _until(pilot, lambda: not app._is_editing)
        assert box.text == "One"
        monkeypatch.setenv("VISUAL", "/no/such/editor")
        await pilot.press("f4")
        await _until(pilot, lambda: "The editor did not open" in screen_text(app))
        monkeypatch.delenv("VISUAL")
        monkeypatch.delenv("EDITOR")
        await pilot.press("f4")
        await _until(pilot, lambda: "VISUAL or EDITOR" in screen_text(app))
        assert box.text == "One"


@pytest.mark.skipif(os.name == "nt", reason="the paths of the test need POSIX quotes")
async def test_a_message_that_comes_back_stays_beside_the_editor(tmp_path, monkeypatch):
    _editor(
        tmp_path,
        monkeypatch,
        "import os, time\n"
        f"while not os.path.exists({str(tmp_path / 'go')!r}): time.sleep(0.01)\n"
        "open(path, 'w').write('One edited')",
    )
    app = ChatApp(_says())
    async with app.run_test(size=(80, 24)) as pilot:
        box = app.query_one("#message", MessageBox)
        box.write("One")
        await pilot.press("f4")
        await _until(pilot, lambda: app._is_editing)
        await app._put_into_box("It waited", [])
        (tmp_path / "go").touch()
        await _until(pilot, lambda: not app._is_editing)
        assert box.text == "It waited\n\nOne edited"


def test_an_editor_with_a_space_in_its_path_on_windows(monkeypatch):
    command = '"C:\\Program Files\\Editor\\edit.exe" --wait'
    system = SimpleNamespace(name="nt", environ={"EDITOR": command})
    monkeypatch.setattr(earlier, "os", system)
    assert earlier.editor_command() == [
        "C:\\Program Files\\Editor\\edit.exe",
        "--wait",
    ]


async def test_a_terminal_that_cannot_give_way_says_so(monkeypatch):
    monkeypatch.setenv("VISUAL", "true")
    app = ChatApp(_says())
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        # A test has no terminal, as a chat in Textual Web
        await pilot.press("f4")
        await _until(pilot, lambda: "The editor did not open" in screen_text(app))
        assert not app._is_editing


# Ratings


async def test_a_bad_answer_can_have_a_comment():
    got = []
    app = ChatApp(
        _says(), on_rating=lambda i, _: got.append((i.rating, i.comment, i.run_id))
    )
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        run = app.session.items[-1].run_id
        await _keys(app, pilot, "ctrl+o", "minus")
        assert isinstance(app.focused, CommentBox)
        # The keys of the answer are letters here
        await _keys(app, pilot, *"rc1", "enter")
        assert got == [("down", "", run), ("down", "rc1", run)]
        assert "Bad answer: rc1" in screen_text(app)
        assert isinstance(app.focused, AnswerView)
        await _keys(app, pilot, "minus")
        assert got[-1] == (None, "", run)
        assert not app.query(CommentBox)
        await _keys(app, pilot, "minus", "escape")
        assert not app.query(CommentBox)
        assert len(got) == 4
        assert app.session.items[-1].rating == "down"


# Branches and times


async def test_the_chat_goes_on_in_a_new_conversation(store):
    app = ChatApp(_says(), conversations=store)
    async with app.run_test(size=(100, 24)) as pilot:
        await _send(app, pilot, "One")
        await _send(app, pilot, "Two")
        first = app.session.thread_id
        await _keys(app, pilot, "ctrl+b", "b")
        await _until(pilot, lambda: app.session.thread_id != first)
        box = app.query_one("#message", MessageBox)
        await _until(pilot, lambda: box.text == "Two")
        assert app.focused is box
        assert len(app.session.items) == 2
        box.clear()
        second = app.session.thread_id
        await _keys(app, pilot, "ctrl+o", "b")
        await _until(pilot, lambda: app.session.thread_id != second)
        assert box.text == ""
        titles = [entry.title for entry in await app.session.list_conversations()]
        assert titles == ["One (continued) (continued)", "One (continued)", "One"]


async def test_without_a_store_there_is_no_branch():
    app = ChatApp(_says())
    async with app.run_test(size=(100, 24)) as pilot:
        await _send(app, pilot)
        await _keys(app, pilot, "ctrl+o")
        assert "new conversation" not in screen_text(app)


async def test_a_message_shows_its_time_when_the_application_wants_it():
    clock_time = re.compile(r"^ +\d\d:\d\d$", re.MULTILINE)
    agent = ScriptedAgent([[say("One."), call_tool("find", result=1), say("Two.")]])
    app = ChatApp(agent, times=True)
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        assert len(app.query(".time")) == 3
        first = app.query(AnswerView).first()
        assert first.children[0].has_class("time")
        await first.show()
        assert len(first.query(".time")) == 1
        assert clock_time.search(re.sub(r"[ \u2500-\u257f]+$", "", screen_text(app)))
    app = ChatApp(_says())
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        assert not app.query(".time")


def test_a_clock_names_another_day():
    now = datetime.now(UTC)
    assert re.fullmatch(r"\d\d:\d\d", clock(now))
    before = now - timedelta(days=2)
    assert clock(before) == f"{before.astimezone():%Y-%m-%d %H:%M}"


# The list


async def _talk(store, *texts):
    for text in texts:
        session = ChatSession(_says(), conversations=store)
        await session.send(text)


async def test_the_list_is_searched(store):
    await _talk(store, "Blue coat", "Red scarf")
    app = ChatApp(_says(), conversations=store)
    async with app.run_test(size=(130, 24)) as pilot:
        await pilot.press("ctrl+l")
        await _until(pilot, lambda: "Blue coat" in screen_text(app))
        await pilot.press("slash", *"SCARF")
        await _until(pilot, lambda: "Blue coat" not in screen_text(app))
        # Enter goes to what was found, and does not rename it
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.focused, OptionList)
        assert "Conversations · SCARF" in screen_text(app)
        await pilot.press("slash", *"xx")
        await _until(pilot, lambda: "No conversation has these" in screen_text(app))
        await pilot.press("escape")
        await _until(pilot, lambda: "Blue coat" in screen_text(app))
        assert "Red scarf" in screen_text(app)
        assert {e.title for e in store.list_conversations()} == {
            "Blue coat",
            "Red scarf",
        }


async def test_the_list_pins_saves_and_deletes(store, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    await _talk(store, "One", "Two")
    app = ChatApp(_says(), conversations=store)
    async with app.run_test(size=(130, 24), notifications=True) as pilot:
        await pilot.press("ctrl+l")
        await _until(pilot, lambda: "One" in screen_text(app))
        await pilot.press("end", "p")
        await _until(pilot, lambda: "Pinned" in screen_text(app))
        # The line of the keys follows a moment after the list
        await _until(pilot, lambda: "Unpin" in screen_text(app))
        text = screen_text(app)
        assert text.index("One") < text.index("Two")
        await pilot.press("e")
        await pilot.pause()
        await pilot.press("enter")
        await _until(pilot, lambda: "Saved as" in screen_text(app))
        (file,) = tmp_path.glob("*-one-*.md")
        assert file.read_text(encoding="utf-8").startswith("# One")
        await pilot.press("e", "tab", "enter")
        await _until(pilot, lambda: bool(list(tmp_path.glob("*.json"))))
        # The first button deletes nothing, and the second one only the old ones
        await _keys(app, pilot, "D", "enter")
        await _keys(app, pilot, "D", "tab", "enter")
        assert len(store.list_conversations()) == 2
        await _keys(app, pilot, "D", "tab", "tab", "enter")
        await _until(pilot, lambda: "No conversations yet" in screen_text(app))
        assert isinstance(app.screen, HistoryScreen)
        assert not app.screen.query(Input)


async def test_a_folder_that_takes_no_file_is_named(store, tmp_path, monkeypatch):
    await _talk(store, "One")
    app = ChatApp(_says(), conversations=store)
    folder = tmp_path / "gone"
    folder.mkdir()
    monkeypatch.chdir(folder)
    async with app.run_test(size=(130, 24), notifications=True) as pilot:
        await pilot.press("ctrl+l")
        await _until(pilot, lambda: "One" in screen_text(app))

        def refuse(name, text):
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr("ag_ui_kit.terminal.lists.save_new", refuse)
        await pilot.press("e", "enter")
        await _until(pilot, lambda: "was not saved" in screen_text(app))


# Notices


async def test_the_terminal_rings_only_while_the_user_looks_elsewhere(monkeypatch):
    written = []
    monkeypatch.setattr(
        ChatApp, "_write_past_screen", lambda self, text: written.append(text)
    )
    agent = ScriptedAgent([say("One."), say("Two."), ask_approval("wipe")])
    app = ChatApp(agent, title="Shop\x07 " + HOSTILE)
    async with app.run_test(size=(80, 24)) as pilot:
        title = "Shop ]0;title[@click=app.quit]x[/]"
        assert written == ["\x1b[22;2t", f"\x1b]2;{title}\a"]
        await _send(app, pilot)
        assert len(written) == 2
        app.post_message(events.AppBlur())
        await pilot.pause()
        app.ask("More")
        await _idle(app, pilot)
        assert written[2:] == ["\a", f"\x1b]2;● {title}\a"]
        app.post_message(events.AppFocus())
        await pilot.pause()
        assert written[4:] == [f"\x1b]2;{title}\a"]
        app.post_message(events.AppFocus())
        await pilot.pause()
        app.post_message(events.AppBlur())
        await pilot.pause()
        app.ask("Go")
        await _idle(app, pilot)
        # The agent asks
        assert written[5:] == ["\a", f"\x1b]2;● {title}\a"]
    assert written[-1] == "\x1b[23;2t"


async def test_an_application_switches_the_notices_off(monkeypatch):
    written = []
    monkeypatch.setattr(
        ChatApp, "_write_past_screen", lambda self, text: written.append(text)
    )
    app = ChatApp(_says(), notices=False)
    async with app.run_test(size=(80, 24)) as pilot:
        app.post_message(events.AppBlur())
        app.ask("Go")
        await _idle(app, pilot)
    assert written == []


def test_a_title_changes_with_its_sign():
    written = []
    notices = Notices(written.append)
    notices.rename("Early")
    notices.tell()
    notices.start("Shop")
    notices.rename("Shop")
    notices.rename("Desk\n2")
    notices.end()
    notices.end()
    assert written[-3:] == ["\x1b]2;● Shop\a", "\x1b]2;● Desk 2\a", "\x1b[23;2t"]
