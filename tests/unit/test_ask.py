"""Tests of `ag-ui-kit ask`: one question from a script."""

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest
from ag_ui.core import (
    AssistantMessage,
    MessagesSnapshotEvent,
    RunFinishedCancelledOutcome,
    RunFinishedEvent,
    RunStartedEvent,
)
from typer.testing import CliRunner

from ag_ui_kit import ScriptedAgent
from ag_ui_kit.cli import _common, app
from ag_ui_kit.client import ask as client_ask
from ag_ui_kit.client.agent import HttpAgent
from ag_ui_kit.client.scripted import (
    Step,
    ask_approval,
    call_tool,
    fail,
    report_usage,
    say,
    think,
)

URL = "http://agent.test/"
TOKEN = "tok-7f3a9c0d1e2b4f5a6c7d"


@pytest.fixture(autouse=True)
def _no_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("AG_UI_KIT_HEADERS", "AG_UI_KIT_HEADERS_FILE"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Answer the command with an agent, over HTTP as a real one."""

    def start(agent: Any) -> list[dict[str, str]]:
        seen: list[dict[str, str]] = []

        async def note(request: httpx.Request) -> None:
            seen.append(dict(request.headers))

        def client(self: HttpAgent) -> httpx.AsyncClient:
            transport = httpx.ASGITransport(app=agent.app)
            return httpx.AsyncClient(
                transport=transport, event_hooks={"request": [note]}
            )

        monkeypatch.setattr(HttpAgent, "_client", client)
        return seen

    return start


def _ask(*arguments: str, stdin: str | bytes | None = None, **variables: str) -> Any:
    return CliRunner().invoke(
        app, ["ask", URL, *arguments], input=stdin, env=variables or None
    )


def test_the_answer_is_printed_and_nothing_else(serve: Any) -> None:
    """A script can use standard output as it is."""
    agent = ScriptedAgent(
        [[think("Hm"), call_tool("list_orders", result=[1042]), say("Order 1042.")]]
    )
    serve(agent)
    result = _ask("Which orders are late?")
    assert (result.exit_code, result.stdout, result.stderr) == (0, "Order 1042.\n", "")
    assert agent.inputs[0].messages[0].content == "Which orders are late?"
    # Nothing offers the agent an interface that is not there
    assert agent.inputs[0].tools == []


async def test_the_answer_arrives_in_pieces() -> None:
    """And not only once the run has ended."""
    pieces: list[str] = []
    agent = ScriptedAgent([say("one two three four")], delay=0.001)
    result = await client_ask.ask(agent, "Go", on_text=pieces.append)
    assert len(pieces) > 2
    assert "".join(pieces) == result.answer == "one two three four"


async def test_two_messages_have_a_line_between_them() -> None:
    """And a text that the agent replaces is printed again, because the first one stays."""
    pieces: list[str] = []
    replaced = Step(
        lambda run: [
            MessagesSnapshotEvent(
                messages=[*run.messages, AssistantMessage(id="a", content="Whole")]
            )
        ]
    )
    agent = ScriptedAgent([[say("One"), say("Two"), replaced]])
    result = await client_ask.ask(agent, "Go", on_text=pieces.append)
    assert "".join(pieces) == "One\n\nTwo\n\nWhole"
    assert result.answer.endswith("Whole")


@pytest.mark.parametrize("arguments", [[], ["-"]])
def test_the_question_can_come_from_standard_input(
    arguments: list[str], serve: Any
) -> None:
    """Such as the output of another program."""
    agent = ScriptedAgent([say("Yes")])
    serve(agent)
    assert _ask(*arguments, stdin="Is it late?\nTell me.\n").exit_code == 0
    assert agent.inputs[0].messages[0].content == "Is it late?\nTell me."


def test_json_holds_the_whole_result(serve: Any) -> None:
    """One document, which any program reads."""
    serve(
        ScriptedAgent(
            [
                [
                    call_tool("count", {"day": 1}, result={"late": 2}),
                    call_tool("pack", result="x", error="no box"),
                    say("Two."),
                    report_usage(10, 2),
                ]
            ]
        )
    )
    result = _ask("How many?", "--json")
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "status": "done",
        "answer": "Two.",
        "error": None,
        "approvals": [],
        "tools": [
            {
                "name": "count",
                "status": "done",
                "arguments": {"day": 1},
                "result": {"late": 2},
            },
            {"name": "pack", "status": "failed", "arguments": {}, "result": "no box"},
        ],
        "usage": {"input": 10, "output": 2, "total": 12, "is_complete": True},
    }


@pytest.mark.parametrize("extra", [[], ["--json"]])
def test_an_approval_ends_with_a_code_of_its_own(extra: list[str], serve: Any) -> None:
    """The script hears what the agent wants, and the agent gets no answer."""
    agent = ScriptedAgent(
        [[say("One moment."), ask_approval("cancel_order", {"order_id": 1042})]]
    )
    serve(agent)
    result = _ask("Cancel order 1042", *extra)
    assert result.exit_code == 3
    assert 'cancel_order {"order_id": 1042}' in result.stderr
    assert "Nothing was approved" in result.stderr
    # No second run, so neither a yes nor a no reached the agent
    assert len(agent.inputs) == 1
    if extra:
        document = json.loads(result.stdout)
        assert document["status"] == "waiting"
        assert document["error"] is None
        (asked,) = document["approvals"]
        assert (asked["tool"], asked["arguments"]) == (
            "cancel_order",
            {"order_id": 1042},
        )
    else:
        assert result.stdout == "One moment.\n"


@pytest.mark.parametrize("extra", [[], ["--json"]])
def test_a_run_that_fails_ends_with_one(extra: list[str], serve: Any) -> None:
    """The part of the answer that came stays on standard output."""
    serve(ScriptedAgent([[say("I look"), fail("the model is gone\nError: x")]]))
    result = _ask("Go", *extra)
    assert result.exit_code == 1
    (line,) = result.stderr.splitlines()
    assert line == "Error: the model is gone Error: x"
    if extra:
        document = json.loads(result.stdout)
        assert (document["status"], document["answer"]) == ("failed", "I look")
        assert "the model is gone" in document["error"]
    else:
        assert result.stdout == "I look\n"


def test_a_run_that_the_agent_stops_is_no_success(serve: Any) -> None:
    """Its answer may be half of one."""

    class Stopped:
        async def app(self, scope: Any, receive: Any, send: Any) -> None:
            body = json.loads((await receive())["body"])
            ids = {"thread_id": body["threadId"], "run_id": body["runId"]}
            events = [
                RunStartedEvent(**ids),
                RunFinishedEvent(**ids, outcome=RunFinishedCancelledOutcome()),
            ]
            text = "".join(
                f"data: {e.model_dump_json(by_alias=True, exclude_none=True)}\n\n"
                for e in events
            )
            kind = [(b"content-type", b"text/event-stream")]
            await send({"type": "http.response.start", "status": 200, "headers": kind})
            await send({"type": "http.response.body", "body": text.encode()})

    serve(Stopped())
    result = _ask("Go")
    assert (result.exit_code, result.stdout) == (1, "")
    assert "stopped the run" in result.stderr


def test_an_agent_that_is_not_there(monkeypatch: pytest.MonkeyPatch) -> None:
    """One line, without a traceback."""
    result = CliRunner().invoke(app, ["ask", "http://127.0.0.1:9/", "Go"])
    assert (result.exit_code, result.stdout) == (1, "")
    assert "cannot reach the agent" in result.stderr
    assert len(result.stderr.splitlines()) == 1


@pytest.mark.parametrize(
    ("arguments", "stdin", "words"),
    [
        (["agent.test", "Go"], None, "is not an address"),
        (["http://127.0.0.1:99999/", "Go"], None, "is not an address"),
        (["http://1.2.3.999/", "Go"], None, "is not an address"),
        (["http://", "Go"], None, "names no computer"),
        (["http://:8000/", "Go"], None, "names no computer"),
        (["http://?a", "Go"], None, "names no computer"),
        ([URL, "  "], None, "the question is empty"),
        ([URL], "\n", "the question is empty"),
        ([URL, "-"], b"\xff\xfe", "not UTF-8"),
        ([URL, "Go", "--headers-file", "missing"], None, "cannot be read"),
    ],
)
def test_a_command_that_cannot_start_ends_with_two(
    arguments: list[str], stdin: Any, words: str
) -> None:
    """So a script tells its own mistake from one of the agent."""
    result = CliRunner().invoke(app, ["ask", *arguments], input=stdin)
    assert (result.exit_code, result.stdout) == (2, "")
    assert words in result.stderr


def test_a_person_without_a_question_does_not_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """In a terminal, standard input would wait for a text that nobody writes."""

    class Terminal:
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr("ag_ui_kit.cli.ask.sys", type("S", (), {"stdin": Terminal()}))
    from ag_ui_kit.cli.ask import _read_question

    with pytest.raises(ValueError, match="there is no question"):
        _read_question(None)


def test_the_token_reaches_the_agent_and_no_output(serve: Any, tmp_path: Path) -> None:
    """From the variable or from a file, as `serve` takes it."""
    seen = serve(ScriptedAgent([say("Yes"), fail(f"bad {TOKEN}")]))
    lines = f"Authorization: Bearer {TOKEN}"
    assert _ask("Go", AG_UI_KIT_HEADERS=lines).exit_code == 0
    file = tmp_path / "headers"
    file.write_text(lines)
    failed = _ask("Go", "--headers-file", str(file))
    assert [one["authorization"] for one in seen] == [f"Bearer {TOKEN}"] * 2
    assert failed.exit_code == 1
    assert TOKEN not in failed.output


def test_no_control_character_reaches_the_terminal(serve: Any) -> None:
    """The text of an agent cannot change the colours or move the cursor."""
    serve(ScriptedAgent([say("a\x1b[31mb\x07 c\td")]))
    assert _ask("Go").stdout == "a[31mb c\td\n"


def test_half_a_pair_is_printed(capsys: pytest.CaptureFixture[str]) -> None:
    """UTF-8 has no form for it."""
    _common.show("a\ud800b", ends_line=False)
    assert capsys.readouterr().out == "a?b"


async def test_a_command_that_is_given_up_ends_the_run() -> None:
    """Ctrl+C cancels it, and no connection stays open."""
    agent = ScriptedAgent([say("word " * 500)], delay=0.01)
    task = asyncio.create_task(client_ask.ask(agent, "Go"))
    async with asyncio.timeout(5):
        while not agent.inputs:
            await asyncio.sleep(0.001)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 2)


def test_it_needs_no_extra() -> None:
    """A plain install asks, because a server has neither a browser nor a terminal."""
    code = """
import sys
for name in ("nicegui", "textual", "mcp"):
    sys.modules[name] = None
from typer.testing import CliRunner
from ag_ui_kit.cli import app
result = CliRunner().invoke(app, ["ask", "http://127.0.0.1:9/", "Go"])
assert result.exit_code == 1, result
assert "cannot reach the agent" in result.stderr
"""
    subprocess.run([sys.executable, "-c", code], check=True)


def test_a_pipe_carries_utf8_on_windows() -> None:
    """Python uses the character set of the system there, which has no arrow."""
    code = """
import httpx
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.cli import app
from ag_ui_kit.client.agent import HttpAgent
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent([lambda run: say(run.messages[0].content + " \\u2192")])
transport = httpx.ASGITransport(app=agent.app)
HttpAgent._client = lambda self: httpx.AsyncClient(transport=transport)
app(["ask", "http://agent.test/"])
"""
    done = subprocess.run(
        [sys.executable, "-c", code],
        input="Gr\u00fc\u00dfe".encode(),
        env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"},
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr.decode()
    # A line on Windows ends with two characters
    assert done.stdout.decode().splitlines() == ["Gr\u00fc\u00dfe \u2192"]
