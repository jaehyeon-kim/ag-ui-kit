"""Tests of the `ag-ui-kit` command and of the MCP tools that share its functions."""

import json
import re
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest
from mcp import Client
from typer.testing import CliRunner

from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent, terminal
from ag_ui_kit.cli import app
from ag_ui_kit.client import check as client_check
from ag_ui_kit.client.agent import HttpAgent
from ag_ui_kit.client.scripted import call_tool, say
from ag_ui_kit.mcp_server import build_server
from ag_ui_kit.models import WIDGETS

RUN = {"threadId": "t", "runId": "r"}
GOOD = [{"type": "RUN_STARTED", **RUN}, {"type": "RUN_FINISHED", **RUN}]
BROKEN = [
    {"type": "RUN_STARTED", **RUN},
    {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m\u001b[31m", "delta": "Hi"},
]


def _run(*arguments: str | Path) -> Any:
    """Run a command as the shell would."""
    return CliRunner().invoke(app, [str(argument) for argument in arguments])


def _card(folder: Path, card: Any) -> Path:
    """Write a card to a file."""
    file = folder / "card.json"
    file.write_text(json.dumps(card), encoding="utf-8")
    return file


def _stream(folder: Path, events: list[dict[str, Any]]) -> Path:
    """Write events to a file, as an agent sends them."""
    file = folder / "answer.sse"
    text = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
    file.write_text(text, encoding="utf-8")
    return file


async def _call(name: str, allow_changes: bool = False, /, **arguments: Any) -> Any:
    """Call a tool of the server through a client."""
    async with Client(build_server(allow_changes)) as client:
        return await client.call_tool(name, arguments)


def test_the_version_is_printed() -> None:
    """It is the version of the installed package."""
    assert _run("--version").stdout.strip() == version("ag-ui-kit")


@pytest.mark.parametrize(
    "command",
    [
        "run",
        "serve",
        "ask",
        "export",
        "widgets",
        "validate",
        "check",
        "examples",
        "mcp",
    ],
)
def test_each_command_has_help_with_an_example(command: str) -> None:
    """The help ends with a line to copy."""
    result = _run(command, "--help")
    assert result.exit_code == 0
    # GitHub Actions makes Rich write colour codes between the words
    plain = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout)
    assert f"$ ag-ui-kit {command}" in plain


def test_run_opens_the_terminal_chat(monkeypatch: pytest.MonkeyPatch) -> None:
    """The address reaches the chat, and a word that is no address is refused."""
    seen: list[Any] = []
    monkeypatch.setattr(terminal, "run", lambda url, **o: seen.append((url, o)))
    assert _run("run", "http://127.0.0.1:8000/").exit_code == 0
    options = ("--times", "--no-notices")
    assert _run("run", "HTTP://127.0.0.1:8000/A", *options).exit_code == 0
    assert seen == [
        ("http://127.0.0.1:8000/", {"times": False, "notices": True}),
        ("HTTP://127.0.0.1:8000/A", {"times": True, "notices": False}),
    ]
    refused = _run("run", "127.0.0.1:8000")
    assert refused.exit_code == 2
    assert "Start it with http://" in refused.stderr


async def _talk(store: ConversationStore, user: str, text: str) -> str:
    """Keep a conversation, and return its id."""
    agent = ScriptedAgent([say("Yes.")])
    session = ChatSession(agent, conversations=store, user=user)
    await session.send(text)
    return session.thread_id


async def test_export_writes_a_file_for_each_conversation(tmp_path: Path) -> None:
    """All of them, or those of one user, or one, and never over another file."""
    file = tmp_path / "chats.db"
    store = ConversationStore(file)
    first = await _talk(store, "ann", "Same title")
    await _talk(store, "ann", "Same title\n\x1b[31m")
    await _talk(store, "bob", "Of Bob")
    folder = tmp_path / "a" / "b"
    done = _run("export", file, "--output", folder)
    assert done.exit_code == 0, done.output
    assert "Wrote 3 conversation(s)." in done.stdout
    assert "\x1b" not in done.stdout
    texts = [path.read_text(encoding="utf-8") for path in folder.glob("*.md")]
    assert min(text.split("\n")[0] for text in texts) == "# Of Bob"
    assert sum("\nann, " in text for text in texts) == 2
    # A second time, the first files stay
    one = ("--user", "ann", "--conversation", first, "--format", "json")
    for count in (1, 2):
        assert _run("export", file, "--output", folder, *one).exit_code == 0
        assert len(list(folder.glob("*.json"))) == count
    values = json.loads(next(folder.glob("*.json")).read_text(encoding="utf-8"))
    assert (values["id"], values["user"]) == (first, "ann")


async def test_export_refuses_what_it_cannot_read(tmp_path: Path) -> None:
    """No file is made of a wrong name, and a damaged conversation stops no other."""
    missing = tmp_path / "missing.db"
    refused = _run("export", missing)
    assert refused.exit_code == 2
    assert "is not a file" in refused.stderr
    assert not missing.exists()
    file = tmp_path / "chats.db"
    store = ConversationStore(file)
    await _talk(store, "", "Good")
    store.save("", "bad\x1b[31m", "{", revision=0, title="Bad")
    for options, words in (
        (("--format", "pdf"), "Use markdown or json"),
        (("--user", "eve"), "has no such conversation"),
        (("--conversation", "x"), "has no such conversation"),
    ):
        refused = _run("export", file, "--output", tmp_path, *options)
        assert refused.exit_code == 2
        assert words in refused.stderr
    partly = _run("export", file, "--output", tmp_path)
    assert partly.exit_code == 1
    assert "Error: bad[31m: " in partly.stderr
    assert "Wrote 1 conversation(s)." in partly.stdout
    assert _run("export", file, "--output", file).exit_code == 2


def test_widgets_are_listed_and_shown() -> None:
    """The list has a line for each, and one widget has fields, JSON and code."""
    lines = _run("widgets").stdout.splitlines()
    assert len(lines) == len(WIDGETS)
    shown = _run("widgets", "table").stdout
    assert "columns (list[str], required)" in shown
    assert '"type": "table"' in shown
    assert "Table(" in shown
    _, _, option = _run("widgets", "select").stdout.partition("\nOption: ")
    assert "value (str, required)" in option
    unknown = _run("widgets", "chart")
    assert unknown.exit_code == 2
    assert "Use one of text," in unknown.stderr


def test_validate_names_each_mistake(tmp_path: Path) -> None:
    """A mistake is on stdout with its place, and the exit code says there is one."""
    good = _card(tmp_path, {"type": "text", "text": "Hi"})
    assert (_run("validate", good).exit_code, _run("validate", good).stdout) == (
        0,
        f"ok {good}\n",
    )
    bad = _card(tmp_path, {"widgets": [{"type": "text", "text": 5}]})
    result = _run("validate", bad)
    assert result.exit_code == 1
    assert "widgets.0" in result.stdout
    assert "given 5" in result.stdout


def test_check_names_each_broken_rule(tmp_path: Path) -> None:
    """The event has its number, and no control character reaches the terminal."""
    assert _run("check", _stream(tmp_path, GOOD)).exit_code == 0
    result = _run("check", _stream(tmp_path, BROKEN))
    assert result.exit_code == 1
    assert "Error: event 2:" in result.stdout
    assert "Run ended: no" in result.stdout
    assert "\x1b" not in result.stdout


def test_a_name_cannot_add_a_line(tmp_path: Path) -> None:
    """The name of a tool stays on its line, so it cannot look like a result."""
    call = {
        "type": "TOOL_CALL_START",
        "toolCallId": "c",
        "toolCallName": "look\nok answer.sse\u2028Error: x",
    }
    result = _run("check", _stream(tmp_path, [GOOD[0], call]))
    assert (
        "Tool call without a result: look ok answer.sse Error: x (c)" in result.stdout
    )
    assert "ok answer.sse" not in result.stdout.splitlines()


@pytest.mark.parametrize("extra", [[], ["--json"]])
def test_half_a_pair_is_shown(extra: list[str], tmp_path: Path) -> None:
    """A character that UTF-8 cannot hold ends neither command with a traceback."""
    card = tmp_path / "card.json"
    card.write_text(r'{"widgets":[{"type":"text","text":5,"x":"\ud800"}]}')
    stream = tmp_path / "answer.sse"
    stream.write_text('data: {"type":"\\ud800"}\n\n')
    for command, file in (("validate", card), ("check", stream)):
        result = _run(command, file, *extra)
        assert result.exit_code == 1, result.exception
        # Any other error has the same exit code here
        assert isinstance(result.exception, SystemExit)
        assert result.stdout


def test_a_number_that_is_too_long_names_its_file(tmp_path: Path) -> None:
    """Python refuses to read it, and the message says where it is."""
    file = tmp_path / "card.json"
    file.write_text('{"text":' + "9" * 5000 + "}")
    result = _run("validate", file)
    assert result.exit_code == 2
    assert result.stderr.startswith(f"Error: {file} is not JSON")


@pytest.mark.parametrize("command", ["validate", "check"])
def test_an_unreadable_file_is_refused(command: str, tmp_path: Path) -> None:
    """The message names the file, in one line and without a traceback."""
    empty = tmp_path / "empty"
    empty.touch()
    binary = tmp_path / "binary"
    binary.write_bytes(b"\xff\xfe\x00")
    for file in (tmp_path / "missing", empty, binary, tmp_path):
        result = _run(command, file)
        assert result.exit_code == 2
        assert result.stderr.startswith(f"Error: {file}")
        assert len(result.stderr.splitlines()) == 1


async def test_a_tool_returns_the_document_of_its_command(tmp_path: Path) -> None:
    """Every tool and its command with --json give the same result."""
    card = _card(tmp_path, {"widgets": [{"type": "chart"}]})
    stream = _stream(tmp_path, BROKEN)
    pairs: list[tuple[str, dict[str, Any], list[str | Path]]] = [
        ("list_widgets", {}, ["widgets"]),
        ("show_example", {"name": "table"}, ["widgets", "table"]),
        ("validate_card", {"file": str(card)}, ["validate", card]),
        ("check_stream", {"file": str(stream)}, ["check", stream]),
    ]
    for tool, arguments, command in pairs:
        for allow_changes in (False, True):
            result = await _call(tool, allow_changes, **arguments)
            assert not result.is_error
            printed = json.loads(_run(*command, "--json").stdout)
            assert result.structured_content == printed


async def test_an_unusable_input_is_an_error_of_the_tool(tmp_path: Path) -> None:
    """The assistant reads what is wrong."""
    missing = str(tmp_path / "missing")
    for tool, arguments, words in [
        ("show_example", {"name": "chart"}, "no widget is named"),
        ("validate_card", {"file": missing}, "cannot be read"),
        ("check_stream", {"file": missing}, "cannot be read"),
    ]:
        result = await _call(tool, **arguments)
        assert result.is_error
        assert words in result.content[0].text


async def test_only_allow_changes_reaches_a_live_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without it the tool has no address, and every tool is marked as reading only."""

    async def tools(allow_changes: bool) -> dict[str, Any]:
        async with Client(build_server(allow_changes)) as client:
            return {tool.name: tool for tool in (await client.list_tools()).tools}

    reading, changing = await tools(False), await tools(True)
    names = {"list_widgets", "show_example", "validate_card", "check_stream"}
    assert set(reading) == set(changing) == names
    assert all(tool.annotations.read_only_hint for tool in reading.values())
    assert set(reading["check_stream"].input_schema["properties"]) == {"file"}
    assert changing["check_stream"].annotations.read_only_hint is False
    assert set(changing["check_stream"].input_schema["properties"]) == {
        "file",
        "url",
        "message",
    }

    import httpx

    agent = ScriptedAgent([[call_tool("count", result=1), say("One.")]])
    served: Any = agent.app
    transport = httpx.ASGITransport(app=served)
    monkeypatch.setattr(
        client_check, "HttpAgent", lambda url: HttpAgent(url, transport=transport)
    )
    live = {"url": "http://agent/", "message": "How many?"}
    result = await _call("check_stream", True, **live)
    assert result.structured_content["ended"] == "success"
    assert agent.inputs[0].messages[0].content == "How many?"
    for wrong in ({}, {"url": "http://agent/"}, {"file": "a", **live}):
        assert (await _call("check_stream", True, **wrong)).is_error


async def test_the_command_serves_the_tools_on_stdio() -> None:
    """An assistant starts the process and lists its tools."""
    from mcp import StdioServerParameters
    from mcp.client.stdio import stdio_client

    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-c", "from ag_ui_kit.cli import app; app()", "mcp"],
    )
    async with Client(stdio_client(parameters)) as client:
        assert len((await client.list_tools()).tools) == 4


def test_the_core_and_the_help_need_no_toolkit() -> None:
    """A plain install shows every command, and a missing extra is named in one line."""
    code = """
import sys
for name in ("nicegui", "textual", "mcp"):
    sys.modules[name] = None
import ag_ui_kit
from typer.testing import CliRunner
from ag_ui_kit.cli import app
def run(*arguments):
    return CliRunner().invoke(app, list(arguments))
for command in ("run", "serve", "ask", "export", "widgets", "validate", "check",
    "examples", "mcp"):
    assert run(command, "--help").exit_code == 0
for arguments, extra in ((("run", "http://a/"), "terminal"),
    (("serve", "http://a/"), "web"),
    (("mcp",), "mcp"),
):
    result = run(*arguments)
    assert result.exit_code == 2, result
    assert result.stderr == (
        f"Error: ag-ui-kit {arguments[0]} needs the {extra} extra. "
        f"Install it with pip install 'ag-ui-kit[{extra}]'\\n"
    ), result.stderr
try:
    import ag_ui_kit.web
except ImportError as error:
    assert "ag-ui-kit[web]" in str(error)
"""
    subprocess.run([sys.executable, "-c", code], check=True)
