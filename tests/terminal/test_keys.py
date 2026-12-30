"""What the user reaches with keys: answers, code, folded lines, a retry, the newest message."""

import asyncio

import pytest
from terminal_screen import screen_text
from textual.events import Key, Resize
from textual.widget import Widget
from textual.widgets import Button, Label, Static

from ag_ui_kit import AgentError, Card, ComponentRegistry, Labels, ScriptedAgent, Text
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_tool,
    fail,
    finish_tool,
    say,
    think,
)
from ag_ui_kit.terminal import ChatApp, markdown
from ag_ui_kit.terminal.app import MessageBox
from ag_ui_kit.terminal.channel import AnswerView, FoldLine

CODE = "Use this:\n\n```python\nprint(1042)\n```\n\nIt prints."


async def _idle(app, pilot):
    """Wait until the agent has finished and the screen shows it."""
    async with asyncio.timeout(10):
        await pilot.pause()
        while app.session.status == "running":
            await pilot.pause(0.01)
        await pilot.pause(0.05)


async def _send(app, pilot, text="Hello"):
    app.query_one("#message", MessageBox).text = text
    await pilot.press("enter")
    await _idle(app, pilot)


async def _keys(app, pilot, *keys):
    await pilot.press(*keys)
    await _idle(app, pilot)


def _column(app, text):
    """Where a text starts on its line."""
    return next(r.index(text) for r in screen_text(app).splitlines() if text in r)


def _footer(app):
    """The names that the footer shows."""
    return [
        active.binding.description
        for active in app.screen.active_bindings.values()
        if active.binding.show
    ]


# Answers


async def test_an_answer_is_copied_and_the_focus_goes_back():
    app = ChatApp(ScriptedAgent([say("**Two** orders.")]))
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        assert "Answers" not in _footer(app)
        await _send(app, pilot)
        before = _column(app, "Two orders.")
        await _keys(app, pilot, "ctrl+o", "c")
        assert _column(app, "Two orders.") == before
        assert app.clipboard == "**Two** orders."
        assert "Copied" in screen_text(app)
        assert "Good answer" not in _footer(app)
        await pilot.press("escape")
        assert app.focused is app.query_one("#message")


async def test_a_copied_text_cannot_act_on_a_shell():
    # The first sign ends a paste, so a shell would run the line after it
    text = "rm\x1b[201~\ncurl example.com\n\x07"
    app = ChatApp(ScriptedAgent([say(text)]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        await _keys(app, pilot, "ctrl+o", "c")
        assert app.clipboard == "rm[201~\ncurl example.com\n"


async def test_the_clipboard_of_macos_gets_utf_8(monkeypatch):
    started = []
    monkeypatch.setenv("LC_ALL", "C")
    monkeypatch.delenv("SSH_CONNECTION", raising=False)
    monkeypatch.setattr(markdown.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(
        markdown.subprocess, "run", lambda *a, **options: started.append((a, options))
    )

    class Screen:
        is_headless = False

        def copy_to_clipboard(self, text):
            pass

        def notify(self, text, **options):
            pass

    markdown.copy_text(Screen(), "Grüße", "Copied")
    ((command,), options) = started[0]
    assert command == ["/usr/bin/pbcopy"]
    assert options["input"] == "Grüße".encode()
    assert options["env"]["LC_ALL"] == "en_US.UTF-8"


async def test_a_clipboard_that_hangs_does_not_stop_the_chat(monkeypatch):
    said = []
    monkeypatch.delenv("SSH_CONNECTION", raising=False)
    monkeypatch.setattr(markdown.shutil, "which", lambda name: f"/usr/bin/{name}")

    def hang(command, *, timeout, **options):
        raise markdown.subprocess.TimeoutExpired(command, timeout)

    monkeypatch.setattr(markdown.subprocess, "run", hang)

    class Screen:
        is_headless = False

        def copy_to_clipboard(self, text):
            said.append(text)

        def notify(self, text, **options):
            said.append(text)

    markdown.copy_text(Screen(), "One", "Copied")
    assert said == ["One", "Copied"]


async def test_a_chat_that_ends_with_an_error_closes_its_connection(monkeypatch):
    app = ChatApp(ScriptedAgent([say("One.")]))
    closed = []

    async def stop():
        raise RuntimeError("the delivery failed")

    async def close():
        closed.append(True)

    monkeypatch.setattr(app._delivery, "stop", stop)
    monkeypatch.setattr(app.session, "close", close)
    with pytest.raises(RuntimeError):
        await app.on_unmount()
    assert closed == [True]


async def test_the_key_goes_from_answer_to_answer():
    app = ChatApp(ScriptedAgent([say("One."), say("Two.")]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        await _send(app, pilot)
        seen = []
        for _ in range(3):
            await pilot.press("ctrl+o")
            assert isinstance(app.focused, AnswerView)
            seen.append(app.focused.item.text)
    assert seen == ["Two.", "One.", "Two."]


async def test_an_answer_is_asked_for_again():
    app = ChatApp(ScriptedAgent([say("One."), say("Two.")]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        await _keys(app, pilot, "ctrl+o", "r")
        text = screen_text(app)
    assert "Two." in text
    assert "One." not in text


async def test_a_rating_is_shown_and_taken_back():
    ratings = []
    app = ChatApp(
        ScriptedAgent([say("One.")]),
        on_rating=lambda item, session: ratings.append(item.rating),
    )
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        await _keys(app, pilot, "ctrl+o", "minus")
        assert app.query(".rating").only_one(Static).render().plain == "Bad answer"
        # The box for a comment has the keys now
        await _keys(app, pilot, "escape")
        await _keys(app, pilot, "plus")
        await _keys(app, pilot, "plus")
        assert not app.query(".rating")
    assert ratings == ["down", "up", None]


async def test_an_action_of_the_application_has_a_number():
    kept = []
    app = ChatApp(
        ScriptedAgent([say("One.")]),
        message_actions={"Keep": lambda item, session: kept.append(item.text)},
    )
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        await _keys(app, pilot, "ctrl+o")
        assert "Keep" in _footer(app)
        await _keys(app, pilot, "1")
    assert kept == ["One."]


async def test_code_is_copied_without_its_fence():
    app = ChatApp(ScriptedAgent([say(CODE)]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        await _keys(app, pilot, "ctrl+o", "tab")
        assert "Copy the code" in _footer(app)
        await pilot.press("c")
        assert app.clipboard.strip() == "print(1042)"


# Lines that open


async def test_reasoning_opens_and_closes():
    app = ChatApp(ScriptedAgent([[think("Count **them**."), say("Two.")]]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        assert "Thought for a moment ▸" in screen_text(app)
        assert "Count" not in screen_text(app)
        app.query_one(FoldLine).focus()
        await _keys(app, pilot, "enter")
        assert "Count them." in screen_text(app)
        await _keys(app, pilot, "space")
        assert "Count" not in screen_text(app)


async def test_open_reasoning_follows_the_thoughts():
    text = "word " * 60 + "end"
    app = ChatApp(ScriptedAgent([[think(text), say("Two.")]], delay=0.005))
    async with app.run_test(size=(80, 30)) as pilot:
        app.query_one("#message", MessageBox).text = "Hello"
        await pilot.press("enter")
        async with asyncio.timeout(5):
            while not any(line.can_focus for line in app.query(FoldLine)):
                await pilot.pause(0.01)
        app.query_one(FoldLine).focus()
        await pilot.press("enter")
        await _idle(app, pilot)
        shown = " ".join(screen_text(app).split())
        assert shown.count("word") == 60
        assert "end" in shown


async def test_reasoning_without_a_text_does_not_open():
    app = ChatApp(ScriptedAgent([[think(), say("Two.")]]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        assert not app.query_one(FoldLine).can_focus
        assert "▸" not in screen_text(app)


async def test_calls_in_a_row_are_one_line_that_opens():
    steps = [call_tool("find_order", {"id": 1042}, result={"carrier": "CTT"})] * 3
    app = ChatApp(ScriptedAgent([[*steps, say("Found.")]]))
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        assert "✓ Used 3 tools ▸" in screen_text(app)
        assert "Find order" not in screen_text(app)
        app.query(".tool-group").first().focus()
        await _keys(app, pilot, "enter")
        assert screen_text(app).count("✓ Find order ▸") == 3
        await _keys(app, pilot, "tab", "enter")
        text = screen_text(app)
        assert '{"id":1042}' in text
        assert '{"carrier":"CTT"}' in text


async def test_a_call_that_needs_an_approval_leaves_its_group():
    agent = ScriptedAgent(
        [
            [
                call_tool("a", result=1),
                call_tool("b", result=1),
                ask_approval("cancel_order"),
            ],
            [finish_tool("cancelled"), say("Done.")],
        ]
    )
    app = ChatApp(agent)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        assert "✓ Used 2 tools" in screen_text(app)
        assert "? Cancel order · waiting for you" in screen_text(app)
        await app.session.stop()
        await _idle(app, pilot)
        assert "✓ Used 2 tools" in screen_text(app)


async def test_a_group_goes_with_the_answer_that_is_asked_for_again():
    steps = [call_tool("a", result=1), call_tool("b", result=1), say("One.")]
    app = ChatApp(ScriptedAgent([steps, say("Two.")]))
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        await _keys(app, pilot, "ctrl+o", "r")
        assert "Used" not in screen_text(app)
        assert not app.query(".tool-group")


# Errors and scrolling


async def test_a_broken_run_is_tried_again_with_a_key():
    errors = []
    app = ChatApp(ScriptedAgent([fail("no model"), say("Hi.")]), on_error=errors.append)
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        assert "Try again" in screen_text(app)
        await _keys(app, pilot, "ctrl+r")
        text = screen_text(app)
        assert "Hi." in text
        assert "no model" not in text
        assert "Try again" not in _footer(app)
    assert [type(error) for error in errors] == [AgentError]


async def test_the_chat_stays_where_the_user_scrolled():
    long = "\n\n".join(f"Line {n}" for n in range(60))
    app = ChatApp(ScriptedAgent([say(long), say("The newest."), say("After it.")]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        assert "Line 59" in screen_text(app)
        assert "Go to the newest message" not in _footer(app)
        await _keys(app, pilot, "pageup")
        await pilot.pause(0.5)
        assert "Line 59" not in screen_text(app)
        assert "Go to the newest message" in _footer(app)
        await app.session.send("More")
        await _idle(app, pilot)
        assert "The newest." not in screen_text(app)
        await _keys(app, pilot, "ctrl+n")
        assert "The newest." in screen_text(app)
        assert "Go to the newest message" not in _footer(app)
        await _keys(app, pilot, "pageup")
        await _send(app, pilot)
        assert "After it." in screen_text(app)


async def test_the_chat_stays_at_its_end_when_its_size_changes():
    long = "\n\n".join(f"Line {n}" for n in range(60))
    app = ChatApp(ScriptedAgent([say(long)]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        view = app.channel.view
        # Textual can leave it here when the suggestions come back after an answer
        view.set_reactive(Widget.scroll_y, view.max_scroll_y - 3)
        assert view.is_behind
        view.post_message(Resize(view.size, view.virtual_size))
        await pilot.pause()
        assert not view.is_behind
        await _keys(app, pilot, "pageup")
        await pilot.pause(0.5)
        view.post_message(Resize(view.size, view.virtual_size))
        await pilot.pause()
        assert view.is_behind


async def test_the_page_keys_scroll_while_the_agent_works_or_waits():
    long = "\n\n".join(f"Line {n}" for n in range(60))
    app = ChatApp(ScriptedAgent([say(long), ask_approval("cancel_order")]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        await _send(app, pilot)
        assert app.session.status == "waiting"
        assert app.focused is None
        await _keys(app, pilot, "pageup")
        await pilot.pause(0.5)
        assert app.channel.view.is_behind
        await _keys(app, pilot, "pagedown")
        await pilot.pause(0.5)
        assert not app.channel.view.is_behind


async def test_tab_goes_to_the_question_that_waits():
    listed = call_tool("list_orders", {}, result=[1042])
    question = ask_approval("cancel_order", {"order_id": 1042})
    app = ChatApp(ScriptedAgent([[listed, say("One.")], question]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        await _send(app, pilot)
        seen = []
        for _ in range(2):
            await pilot.press("tab")
            seen.append(app.focused.widget_id)
        assert seen == ["approve", "deny"]


async def test_ctrl_c_says_which_key_quits():
    labels = Labels(quit="Beenden", press_to_quit="{key} beendet das Programm.")
    app = ChatApp(ScriptedAgent([]), labels=labels)
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        app.screen.set_focus(None)
        await _keys(app, pilot, "ctrl+c")
        assert "Ctrl+Q beendet das Programm." in screen_text(app)
        assert "Press" not in screen_text(app)


# Texts and parts of the application


async def test_every_text_can_be_in_another_language():
    labels = Labels(
        welcome="Womit kann ich helfen?",
        hint="Fragen Sie nach Bestellungen.",
        placeholder="Nachricht schreiben",
        quit="Beenden",
        answers="Antworten",
        tools={"list_orders": "Bestellungen"},
        tools_used="{count} Werkzeuge benutzt",
        no_rows="Keine Zeilen",
    )
    app = ChatApp(ScriptedAgent([call_tool("list_orders", result=[])]), labels=labels)
    async with app.run_test(size=(80, 24)) as pilot:
        await _idle(app, pilot)
        text = screen_text(app)
        for part in ("Womit kann ich", "Fragen Sie", "Nachricht schreiben", "Beenden"):
            assert part in text
        assert "Quit" not in text
        await _send(app, pilot)
        assert "✓ Bestellungen" in screen_text(app)


async def test_the_application_draws_parts_of_its_own():
    parts = {
        "title": lambda session: Label("My shop"),
        "welcome": lambda session: Label("Good morning, Ana"),
        "footer": lambda session: Label("Answers can be wrong"),
    }
    app = ChatApp(ScriptedAgent([say("Hi.")]), title="Not shown", parts=parts)
    async with app.run_test(size=(80, 24)) as pilot:
        await _idle(app, pilot)
        text = screen_text(app)
        for part in ("My shop", "Good morning, Ana", "Answers can be wrong"):
            assert part in text
        assert "How can I help?" not in text
        assert "Not shown" not in text
        await _send(app, pilot)
        assert "Good morning" not in screen_text(app)


def test_wrong_options_are_refused():
    agent = ScriptedAgent([])
    with pytest.raises(ValueError, match="parts has 'top'"):
        ChatApp(agent, parts={"top": lambda session: Label("")})
    with pytest.raises(ValueError, match="more than the nine"):
        ChatApp(agent, message_actions={str(n): print for n in range(10)})


async def test_a_call_with_a_card_is_in_no_group():
    charts = ComponentRegistry()
    charts.tool("chart")(lambda _: Card(widgets=[Text(text="A chart")]))
    steps = [call_tool("chart", result=1), call_tool("chart", result=1)]
    app = ChatApp(ScriptedAgent([steps]), cards=charts)
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        assert screen_text(app).count("A chart") == 2
        assert "Used" not in screen_text(app)


async def test_the_focus_stays_away_from_the_chat_while_the_agent_works():
    question = ask_approval("cancel_order", {"order_id": 1042})
    listed = call_tool("list_orders", {}, result=[1042])
    script = [[listed, say("One."), question], [say("Order 1042 is cancelled.")]]
    app = ChatApp(ScriptedAgent(script, delay=0.05))
    async with app.run_test() as pilot:
        await _send(app, pilot)
        button = next(b for b in app.query(Button) if str(b.label) == "Approve")
        button.focus()
        await pilot.press("enter")
        seen = set()
        async with asyncio.timeout(10):
            while app.session.status != "idle":
                await pilot.pause(0.02)
                seen.add(type(app.focused).__name__)
        await _idle(app, pilot)
        assert "FoldLine" not in seen
        assert isinstance(app.focused, MessageBox)


async def test_enter_twice_gives_a_comment_once():
    got = []
    app = ChatApp(
        ScriptedAgent([say("One.")]),
        on_rating=lambda item, session: got.append(item.comment),
    )
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot)
        await _keys(app, pilot, "ctrl+o", "minus")
        await _keys(app, pilot, *"short")
        for _ in range(2):
            app.post_message(Key("enter", "\r"))
        await _idle(app, pilot)
    assert got == ["", "short"]


async def test_tab_goes_to_the_question_after_a_screen_was_closed():
    script = [say("One."), say("Two."), ask_approval("pay")]
    app = ChatApp(ScriptedAgent(script), inspector=True)
    async with app.run_test(size=(80, 24)) as pilot:
        for _ in script:
            await _send(app, pilot)
        await _keys(app, pilot, "f12")
        await _keys(app, pilot, "escape")
        await _keys(app, pilot, "tab")
        assert app.focused.widget_id == "approve"


@pytest.mark.parametrize("is_narrow_from_the_start", [True, False])
@pytest.mark.parametrize("width", [4, 9, 16])
async def test_a_very_narrow_window_does_not_end_the_chat(
    width, is_narrow_from_the_start
):
    """The box and its text are still there when the window is wide again."""
    app = ChatApp(ScriptedAgent([say(CODE), ask_approval("pay")]))
    size = (width, 6) if is_narrow_from_the_start else (80, 24)
    async with app.run_test(size=size) as pilot:
        for _ in range(2):
            await _send(app, pilot)
        await pilot.resize_terminal(width, 6)
        await pilot.pause(0.05)
        await pilot.resize_terminal(80, 24)
        await pilot.pause(0.05)
        assert "Approve" in screen_text(app)
