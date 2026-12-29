"""Tests of what the inspector keeps, and of the file that `ag-ui-kit check` reads."""

import json
import tracemalloc
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from ag_ui.core import (
    AgentCapabilities,
    BaseEvent,
    RunAgentInput,
    RunFinishedEvent,
    RunStartedEvent,
    StateSnapshotEvent,
)
from typer.testing import CliRunner

from ag_ui_kit import (
    ChatSession,
    HttpAgent,
    ScriptedAgent,
    check_stream,
    frontend_tool,
)
from ag_ui_kit.cli import app
from ag_ui_kit.client import inspector as module
from ag_ui_kit.client.inspector import Inspector, as_json
from ag_ui_kit.client.scripted import (
    call_frontend_tool,
    call_tool,
    fail,
    say,
    set_state,
)


def _session(*runs: Any, **options: Any) -> tuple[ChatSession, Inspector]:
    """Return a chat with an inspector."""
    session = ChatSession(ScriptedAgent(runs), inspector=True, **options)
    assert session.inspector is not None
    return session, session.inspector


def _answering(content: str) -> HttpAgent:
    """Return an agent that answers each run with a text."""

    def answer(_: httpx.Request) -> httpx.Response:
        headers = {"content-type": "text/event-stream"}
        return httpx.Response(200, headers=headers, content=content.encode())

    return HttpAgent("http://agent.test/", transport=httpx.MockTransport(answer))


START = 'data: {"type": "RUN_STARTED", "threadId": "t", "runId": "r"}\n\n'
END = 'data: {"type": "RUN_FINISHED", "threadId": "t", "runId": "r"}\n\n'


async def test_off_by_default() -> None:
    """Nobody pays for what nobody asked for."""
    session = ChatSession(ScriptedAgent([say("Hello")]))
    await session.send("Hi")
    assert session.inspector is None


async def test_the_saved_events_pass_the_check(tmp_path: Path) -> None:
    """The file of a good run holds what the agent sent, a null in the state too."""
    session, inspector = _session(
        [set_state({"a": None, "b": "ä\u2028\n"}), call_tool("f", result=1), say("Hi")]
    )
    await session.send("Go")
    (run,) = inspector.runs
    assert run.end == "finished"
    result = check_stream(run.as_stream())
    assert result.valid, result.errors
    assert not result.warnings
    assert sum(result.events.values()) == len(run.events)
    snapshot = next(e for e in run.events if e.type == "STATE_SNAPSHOT")
    assert json.loads(snapshot.text)["snapshot"] == {"a": None, "b": "ä\u2028\n"}
    file = tmp_path / run.file_name()
    file.write_text(run.as_stream(), encoding="utf-8")
    done = CliRunner().invoke(app, ["check", str(file)])
    assert done.exit_code == 0, done.output


@pytest.mark.parametrize(
    ("bad", "kind"),
    [
        ("data: not JSON\n\n", "?"),
        (
            'data: {"type": "TEXT_MESSAGE_END", "messageId": "m"}\n\n',
            "TEXT_MESSAGE_END",
        ),
        ('data: {"type": "TOOL_CALL_START"}\n\n', "TOOL_CALL_START"),
        ("data: " + "[" * 500 + "\n\n", "?"),
    ],
)
async def test_the_event_that_breaks_a_run_is_in_the_file(bad: str, kind: str) -> None:
    """The check then finds it, with the number that the panel shows."""
    session = ChatSession(_answering(START + bad + END), inspector=True)
    await session.send("Go")
    assert session.inspector is not None
    (run,) = session.inspector.runs
    assert run.end == "failed"
    assert run.error
    assert run.events[-1].type == kind
    problem = check_stream(run.as_stream()).errors[0]
    assert problem.event == run.events[-1].number == 2


async def test_an_event_of_several_lines_stays_whole() -> None:
    """Server-Sent Events may split the JSON over lines."""
    end = 'data: {"type": "RUN_FINISHED",\ndata: "threadId": "t", "runId": "r"}\n\n'
    session = ChatSession(_answering(START + end), inspector=True)
    await session.send("Go")
    assert session.inspector is not None
    assert check_stream(session.inspector.runs[0].as_stream()).valid


async def test_an_error_of_the_agent_ends_the_run() -> None:
    """The panel shows why."""
    session, inspector = _session(fail("no model"))
    await session.send("Go")
    assert (inspector.runs[0].end, inspector.runs[0].error) == ("failed", "no model")


async def test_an_agent_of_the_application_is_inspected() -> None:
    """Its events have no text of their own, so the kit writes one."""

    class Own:
        async def run(self, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
            ids: dict[str, Any] = {
                "thread_id": run_input.thread_id,
                "run_id": run_input.run_id,
            }
            yield RunStartedEvent(**ids)
            yield StateSnapshotEvent(snapshot=None)
            yield RunFinishedEvent(**ids)

        async def get_capabilities(self) -> AgentCapabilities | None:
            return None

    session = ChatSession(Own(), inspector=True)
    await session.send("Go")
    assert session.inspector is not None
    (run,) = session.inspector.runs
    assert [event.type for event in run.events] == [
        "RUN_STARTED",
        "STATE_SNAPSHOT",
        "RUN_FINISHED",
    ]
    assert check_stream(run.as_stream()).valid


async def test_pieces_of_one_text_are_one_line() -> None:
    """A long answer would otherwise fill the panel."""
    session, inspector = _session([say("One two three."), say("Four.")])
    await session.send("Go")
    lines = inspector.runs[0].lines()
    texts = [line for line in lines if line.type == "TEXT_MESSAGE_CONTENT"]
    assert [line.about for line in texts] == ["One two three.", "Four."]
    assert len(texts[0].events) == 3
    assert texts[0].details().count("messageId") == 3


async def test_tools() -> None:
    """Those of the interface, those the agent names and those it has called."""

    @frontend_tool
    def print_label(order_id: int) -> str:
        """Print a label."""
        return str(order_id)

    capabilities = AgentCapabilities.model_validate(
        {"tools": {"items": [{"name": "refund", "description": "Pay back"}]}}
    )
    agent = ScriptedAgent(
        [
            [call_tool("list_orders", result=[]), call_tool("list_orders", result=[])],
            call_frontend_tool("print_label", {"order_id": 1}),
            say("Done"),
        ],
        capabilities=capabilities,
    )
    session = ChatSession(agent, tools=[print_label], inspector=True)
    await session.send("Go")
    await session.send("Print")
    label, refund, orders = session.inspected_tools()
    assert (label.name, label.is_frontend, label.calls) == ("print_label", True, 1)
    assert "order_id" in label.details()
    assert (refund.name, refund.description, refund.calls) == ("refund", "Pay back", 0)
    assert (orders.name, orders.is_frontend, orders.calls) == ("list_orders", False, 2)


async def test_old_runs_and_long_runs_are_left_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The memory has a limit."""
    session, inspector = _session(*[say("Hello") for _ in range(25)])
    for _ in range(25):
        await session.send("Go")
    assert len(inspector.runs) == 20
    assert inspector.runs[-1].number == 25
    monkeypatch.setattr(module, "MAX_INSPECTED_SIZE", 2000)
    session, inspector = _session(say("Hello"), say("word " * 100))
    await session.send("Go")
    await session.send("Go")
    (run,) = inspector.runs
    assert run.number == 2
    assert run.size <= 2000
    assert run.left_out > 50
    assert f": {run.left_out} events are left out" in run.as_stream()


@pytest.mark.parametrize("name", ["x", "\u4e2d" * 200])
def test_the_size_is_what_the_events_take(name: str) -> None:
    """A short event is mostly the objects around its text."""
    inspector = Inspector()
    text = json.dumps({"type": "CUSTOM", "name": name}, ensure_ascii=False)
    tracemalloc.start()
    with inspector.run("") as run:
        for _ in range(5000):
            inspector.add(run, f"{text} ")
    used, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert used * 0.8 < run.size < used * 1.5


def test_a_name_cannot_add_an_event() -> None:
    """The name of an agent stands in a comment of the file."""
    inspector = Inspector()
    with inspector.run("Shop\n\ndata: {}\n\n") as run:
        pass
    assert "\ndata" not in run.as_stream()


def test_a_long_value_is_cut() -> None:
    """The panel stays usable with a large state."""
    assert len(as_json({"a": "b" * 1_000_000})) < 101_000
    endless: dict[str, Any] = {}
    endless["self"] = endless
    assert as_json(endless)
