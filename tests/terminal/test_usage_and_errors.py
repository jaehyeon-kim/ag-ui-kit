"""The tokens of an answer and a failed result in the terminal."""

import asyncio

from ag_ui.core import (
    AssistantMessage,
    FunctionCall,
    MessagesSnapshotEvent,
    ToolCall,
    ToolMessage,
)
from terminal_screen import screen_text

from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import Step, call_tool, report_usage, say
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.box import MessageBox
from ag_ui_kit.terminal.channel import FoldLine

HOSTILE = "[@click=app.quit]x[/] \x1b[2J"


async def _send(app, pilot, text="Go"):
    app.query_one("#message", MessageBox).write(text)
    await pilot.press("enter")
    await pilot.pause()
    async with asyncio.timeout(10):
        while app.session.status == "running":
            await pilot.pause(0.02)
    await pilot.pause()


async def test_the_line_below_an_answer_is_a_setting():
    for shown in (False, True):
        agent = ScriptedAgent([[say("One"), report_usage(1200, 34)]])
        app = ChatApp(agent, show_usage=shown)
        async with app.run_test(size=(80, 24)) as pilot:
            await _send(app, pilot)
            assert "One" in screen_text(app)
            text = screen_text(app).replace("\xa0", " ")
            assert ("Tokens: 1 234 (1 200 in, 34 out)" in text) == shown


async def test_the_inspector_shows_the_tokens():
    agent = ScriptedAgent([[say("One"), report_usage(10, 1, model=HOSTILE)]])
    app = ChatApp(agent, inspector=True)
    async with app.run_test(size=(100, 40)) as pilot:
        await _send(app, pilot)
        await pilot.press("f12")
        await pilot.pause(0.5)
        text = screen_text(app)
        assert "[@click=app.quit]x[/]" in text
        assert "Tokens: 11 (10 in, 1 out)" in text
        assert "In this conversation: 11 (10 in, 1 out)" in text


async def test_a_result_with_an_error_looks_failed():
    call = ToolCall(id="c1", function=FunctionCall(name="count", arguments="{}"))
    result = ToolMessage(id="t1", tool_call_id="c1", content="[7041]", error=HOSTILE)
    snapshot = Step(
        lambda run: [
            MessagesSnapshotEvent(
                messages=[
                    *run.messages,
                    AssistantMessage(id="a1", tool_calls=[call]),
                    result,
                ]
            )
        ]
    )
    app = ChatApp(ScriptedAgent([snapshot]))
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot)
        text = screen_text(app)
        assert "Count · failed" in text
        assert "[@click=app.quit]x[/]" in text
        assert "7041" not in text
        app.query_one(FoldLine).focus()
        await pilot.press("enter")
        await pilot.pause()
        assert "7041" in screen_text(app)


async def test_a_streamed_failure_looks_failed_also_in_the_inspector():
    agent = ScriptedAgent([call_tool("count", result=3, error=HOSTILE)])
    app = ChatApp(agent, inspector=True)
    async with app.run_test(size=(120, 40)) as pilot:
        await _send(app, pilot)
        assert "Count · failed" in screen_text(app)
        await pilot.press("f12")
        await pilot.pause(0.5)
        assert "failed: [@click=app.quit]x[/]" in screen_text(app)
