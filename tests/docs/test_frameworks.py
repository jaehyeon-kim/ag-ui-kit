"""An agent of each framework in Connect an Agent runs, and the chat shows what it does.

Each framework runs in an environment of its own, `uv run --isolated --no-dev --group
<name>`, and is reached over HTTP, as a user's agent is. Its model is
frameworks/scripted_model.py, a server on this machine that speaks the provider's own
format, so no key is needed and no model is called. frameworks/<name>_agent.py uses every
feature of the page's table, and docs/snippets/connect-an-agent/<name>_agent.py is the
short agent that the page shows.
"""

import asyncio
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import pytest
from docs_helpers import REPO
from nicegui import ui
from nicegui.testing import user_simulation
from snippet_runs import SNIPPETS, screens

from ag_ui_kit import (
    Attachment,
    Attachments,
    Card,
    ChatSession,
    ComponentRegistry,
    HttpAgent,
    Interaction,
    Table,
    Text,
    frontend_tool,
    web,
)
from ag_ui_kit.client.items import (
    ApprovalItem,
    MessageItem,
    NoticeItem,
    ReasoningItem,
    StateItem,
    SubagentItem,
    ToolItem,
)
from ag_ui_kit.terminal import ChatApp

AGENTS = Path(__file__).parent / "frameworks"
PAGE_AGENTS = SNIPPETS / "connect-an-agent"

# How `uv run` gets the packages of each framework. Python 3.13 is the newest that all of
# them allow.
_ALONE = ["--isolated", "--python", "3.13"]
FRAMEWORKS = {
    "langgraph": [*_ALONE, "--no-dev", "--group", "langgraph"],
    "adk": [*_ALONE, "--no-dev", "--group", "google-adk"],
    "strands": [*_ALONE, "--no-dev", "--group", "strands"],
    "openai_agents": [*_ALONE, "--no-dev", "--group", "openai-agents"],
    # Its FastAPI does not fit ag-ui-kit's extras. CrewAI 1.15.56 loses a lock when the
    # integration copies the flow, and each run then ends with an error
    "crewai": [
        *_ALONE,
        "--no-project",
        "--with",
        "ag-ui-crewai==1.1.0",
        "--with",
        "crewai==1.15.23",
        "--with",
        "uvicorn",
    ],
}
# The question that makes the agent start a sub-agent
SUBAGENTS = {"langgraph": "Ask the specialist", "strands": "Ask the expert"}
LATE = "Which orders are late?"
HELLO = "Hello, I look after the orders of the shop."
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 20

cards = ComponentRegistry()


@cards.tool("list_orders")
def orders(result: dict[str, Any]) -> Card:
    """Show the orders as a table."""
    return Card(widgets=[Table.from_records(result["orders"])])


@cards.state("/notes")
def notes(value: list[str]) -> Card:
    """Show the notes of the shared state."""
    return Card(widgets=[Text(text=f"Notes: {', '.join(value)}")])


@frontend_tool
def open_page(page: str) -> str:
    """Open a page of the shop."""
    return f"The page {page} is open."


def _free_port() -> int:
    """Return a port that no program uses."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@contextmanager
def _serve(command: list[str], folder: Path, env: dict[str, str]) -> Iterator[str]:
    """Run a uvicorn server until the block ends, and return its address."""
    port = _free_port()
    log = Path(env["LOGS"]) / f"{port}.log"
    with open(log, "w") as output:
        server = subprocess.Popen(
            [*command, "--host", "127.0.0.1", "--port", str(port)],
            cwd=folder,
            env=env,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        try:
            for _ in range(2400):
                if server.poll() is not None:
                    raise AssertionError(log.read_text()[-3000:])
                try:
                    httpx.get(f"http://127.0.0.1:{port}/none", timeout=5)
                    break
                except httpx.TransportError:
                    time.sleep(0.25)
            yield f"http://127.0.0.1:{port}"
        finally:
            server.terminate()
            server.wait(30)


@contextmanager
def _agent(name: str, folder: Path, logs: Path) -> Iterator[str]:
    """Serve the agent of a framework with the scripted model."""
    env = {**os.environ, "LOGS": str(logs)}
    # The environment of the docs tests must not stand in for the isolated one
    env.pop("VIRTUAL_ENV", None)
    uvicorn = ["python", "-m", "uvicorn"]
    model = [sys.executable, *uvicorn[1:], "scripted_model:app"]
    with _serve(model, AGENTS, env) as address:
        env |= {
            "OPENAI_API_KEY": "scripted",
            "OPENAI_BASE_URL": f"{address}/v1",
            "OPENAI_API_BASE": f"{address}/v1",
            "GOOGLE_API_KEY": "scripted",
            "GOOGLE_GEMINI_BASE_URL": address,
            # No framework sends usage data or traces, or asks for a price list
            "LANGSMITH_TRACING": "false",
            "OPENAI_AGENTS_DISABLE_TRACING": "true",
            "OTEL_SDK_DISABLED": "true",
            "CREWAI_DISABLE_TELEMETRY": "true",
            "CREWAI_TRACING_ENABLED": "false",
            "LITELLM_LOCAL_MODEL_COST_MAP": "True",
            "CREWAI_STORAGE_DIR": str(logs / "crewai"),
        }
        module = f"{name}_agent:app"
        if name == "pydantic_ai":
            command = [sys.executable, *uvicorn[1:], module]
        else:
            uv = shutil.which("uv")
            if uv is None:
                pytest.skip("uv is not on PATH")
            command = [uv, "run", "--project", str(REPO), *FRAMEWORKS[name]]
            command += [*uvicorn, module]
        with _serve(command, folder, env) as agent:
            yield f"{agent}/"


@asynccontextmanager
async def _chat(address: str) -> AsyncIterator[ChatSession]:
    """Open a conversation with every feature of the page's table."""
    session = ChatSession(address, cards=cards, tools=[open_page])
    await session.start()
    yield session
    errors = [i for i in session.items if isinstance(i, NoticeItem)]
    assert errors == []
    await session.close()


def _all(session: ChatSession, kind: type[Any]) -> list[Any]:
    """List the items of a kind."""
    return [item for item in session.items if isinstance(item, kind)]


async def _check_text(address: str) -> None:
    """Two questions get an answer each."""
    async with _chat(address) as session:
        await session.send("Hello")
        await session.send("Hello again")
        texts = [item.text for item in _all(session, MessageItem)]
        assert texts == ["Hello", HELLO, "Hello again", HELLO]


async def _check_tool_and_reasoning(address: str) -> None:
    """The result of a tool becomes a card, below the thoughts of the model."""
    async with _chat(address) as session:
        await session.send(LATE)
        (tool,) = _all(session, ToolItem)
        assert (tool.name, tool.arguments) == ("list_orders", {"status": "late"})
        assert tool.data == {"orders": [{"id": 1041, "status": "late"}]}
        assert tool.status == "done" and tool.card is not None
        assert _all(session, MessageItem)[-1].text.startswith("The tool answered:")
        (thought,) = _all(session, ReasoningItem)
        assert thought.done and thought.text.startswith("The user wants to know")
        # The history with the call and its result is one the framework takes again
        await session.send("Hello")
        assert _all(session, MessageItem)[-1].text == HELLO


async def _check_frontend_tool(address: str) -> None:
    """The chat runs its own tool, and the agent reads the result."""
    async with _chat(address) as session:
        await session.send("Please open the returns")
        (tool,) = _all(session, ToolItem)
        assert (tool.name, tool.status) == ("open_page", "done")
        assert "The page returns is open." in _all(session, MessageItem)[-1].text


async def _check_state(address: str) -> None:
    """The agent changes the state, and gets it back with the next message."""
    async with _chat(address) as session:
        await session.send("Take a note")
        assert session.state["notes"] == ["Call Ana Souza"]
        await session.send("Take a note")
        assert session.state["notes"] == ["Call Ana Souza"] * 2
        (item,) = _all(session, StateItem)
        assert item.card is not None


async def _check_approval(address: str, button: str) -> None:
    """The tool runs when the user approves, and not when the user denies."""
    async with _chat(address) as session:
        await session.send("Cancel 1041")
        assert session.status == "waiting"
        (question,) = _all(session, ApprovalItem)
        await session.interact(Interaction(item_id=question.id, widget_id=button))
        assert session.status == "idle"
        (tool,) = _all(session, ToolItem)
        assert (tool.name, tool.arguments) == ("cancel_order", {"order_id": 1041})
        ran = "Order 1041 is cancelled." in tool.text
        assert ran == (button == "approve")
        assert ran == ("is cancelled" in _all(session, MessageItem)[-1].text)
        await session.send("Hello")
        assert _all(session, MessageItem)[-1].text == HELLO


async def _check_subagent(address: str, question: str) -> None:
    """The work of a sub-agent stands under its name, also after the next message."""
    async with _chat(address) as session:
        await session.send(question)
        (expert,) = _all(session, SubagentItem)
        assert (expert.name, expert.status) in [
            ("Expert", "done"),
            # Strands has the name of the tool
            ("ask_expert", "done"),
        ]
        inside = [item for item in session.items if item.subagent == expert.id]
        (tool,) = [item for item in inside if isinstance(item, ToolItem)]
        assert (tool.name, tool.status) == ("list_orders", "done")
        texts = [item.text for item in inside if isinstance(item, MessageItem)]
        assert len(texts) == 1 and texts[0].startswith("The tool answered:")
        assert _all(session, MessageItem)[-1].subagent == ""
        shown = [item.id for item in inside]
        await session.send("Hello")
        assert _all(session, MessageItem)[-1].text == HELLO
        assert [
            item.id for item in session.items if item.subagent == expert.id
        ] == shown


async def _check_files(address: str, name: str) -> None:
    """A picture and a PDF file reach the model, also without a text."""
    picture = Attachment(name="a.png", media_type="image/png", data=PNG)
    paper = Attachment(name="a.pdf", media_type="application/pdf", data=b"%PDF-1.4")
    session = ChatSession(address, attachments=Attachments())
    await session.send("Hello", [picture])
    await session.send("", [paper])
    answers = [i.text for i in _all(session, MessageItem) if i.role == "assistant"]
    # The integration of CrewAI passes every file on as an image
    kinds = [("image", "inlineData"), ("image" if name == "crewai" else "file",)]
    if name == "adk":
        kinds = [("inlineData",)] * 2
    for answer, expected in zip(answers, kinds, strict=True):
        assert any(kind in answer for kind in expected), answer
    sent = [i.attachments for i in _all(session, MessageItem) if i.role == "user"]
    assert sent == [(picture,), (paper,)]


def _check_stream(address: str, folder: Path) -> None:
    """`ag-ui-kit check` finds no broken rule in what the agent sends."""
    body = {
        "threadId": str(uuid4()),
        "runId": str(uuid4()),
        "state": {},
        "messages": [{"id": "1", "role": "user", "content": LATE}],
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }
    accept = {"Accept": "text/event-stream"}
    reply = httpx.post(address, json=body, headers=accept, timeout=60)
    file = folder / "answer.sse"
    file.write_bytes(reply.content)
    command = Path(sys.executable).with_name("ag-ui-kit")
    done = subprocess.run(
        [str(command), "check", str(file)], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stdout + done.stderr


async def _check_channels(address: str) -> None:
    """The table of the orders is in the terminal and on the page."""
    agent = HttpAgent(address)
    app = ChatApp(agent, cards=cards, suggestions=[LATE])
    (shown,) = await screens(app, [LATE])
    assert re.search(r"1041\s+late", shown), shown
    async with user_simulation(lambda: web.chat(address, cards=cards)) as user:
        await user.open("/")
        user.find(ui.textarea).type(LATE).trigger("keydown.enter.exact.prevent")
        await user.should_see(ui.table, retries=100)
        await user.should_see(content="The tool answered:", retries=100)


@pytest.mark.parametrize("name", ["pydantic_ai", *FRAMEWORKS])
def test_a_framework_does_what_the_table_says(name: str, tmp_path: Path) -> None:
    """Text, a tool, a front-end tool, shared state, approvals and reasoning."""

    async def check(address: str) -> None:
        await _check_text(address)
        await _check_tool_and_reasoning(address)
        await _check_frontend_tool(address)
        await _check_state(address)
        await _check_approval(address, "approve")
        await _check_approval(address, "deny")
        if name in SUBAGENTS:
            await _check_subagent(address, SUBAGENTS[name])
        await _check_files(address, name)
        await _check_channels(address)

    with _agent(name, AGENTS, tmp_path) as address:
        asyncio.run(check(address))
        _check_stream(address, tmp_path)


@pytest.mark.parametrize("name", FRAMEWORKS)
def test_the_agent_of_the_page_answers(name: str, tmp_path: Path) -> None:
    """The short agent streams an answer, after its tool when it has one."""

    async def check(address: str) -> None:
        async with _chat(address) as session:
            await session.send("Hello")
            assert _all(session, MessageItem)[-1].text == HELLO
        if name != "crewai":
            session = ChatSession(address)
            await session.send(LATE)
            (tool,) = _all(session, ToolItem)
            assert (tool.name, tool.status) == ("list_orders", "done")
            assert "1041" in _all(session, MessageItem)[-1].text

    with _agent(name, PAGE_AGENTS, tmp_path) as address:
        asyncio.run(check(address))
