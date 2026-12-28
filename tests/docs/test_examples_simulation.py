"""The Simulation Agent, on the real `desflow mcp`, which needs no service."""

import json
from pathlib import Path

import pytest
from example_chat import rows, session_of, tools
from fastmcp.client.transports import StdioTransport
from pydantic_ai.exceptions import ModelRetry
from pydantic_ai.mcp import MCPToolset
from snippet_runs import assert_on_page, screens, served

from ag_ui_kit.client.items import StateItem
from ag_ui_kit.terminal import ChatApp
from examples.simulation_agent import agent as simulation
from examples.simulation_agent import cards

QUESTION = "How long does an order wait with 2, 3 and 4 packers?"


@pytest.fixture
def desflow(monkeypatch):
    """The server of the example, in a process that ends with the test."""
    transport = StdioTransport(
        "desflow",
        ["mcp", "--allow-changes"],
        cwd=str(Path(simulation.__file__).parent),
        keep_alive=False,
    )
    client = MCPToolset(transport, init_timeout=60).client
    monkeypatch.setattr(simulation.desflow, "client", client)


async def test_the_table_holds_the_figures_of_desflow(desflow):
    session = session_of(simulation, cards)
    await session.send(QUESTION)
    assert session.status == "idle"
    assert tools(session) == [
        ("check", "done"),
        ("explain", "done"),
        ("run", "done"),
        ("run", "done"),
        ("run", "done"),
    ]
    results = [
        json.loads(m.content)
        for m in session.messages
        if m.role == "tool" and "mean_wait" in m.content
    ]
    assert [result["packers"] for result in results] == [2, 3, 4]
    waits = [result["mean_wait"] for result in results]
    assert waits == sorted(waits, reverse=True)

    states = {i.name: i for i in session.items if isinstance(i, StateItem)}
    assert rows(states["/runs"]) == [
        [
            result["packers"],
            result["packed"],
            round(result["mean_wait"], 2),
            round(result["utilisation"], 1),
        ]
        for result in results
    ]
    assert "packers" in states["/bottleneck"].card.model_dump_json()


@pytest.mark.parametrize("choice", [{"replications": 3}, {"until": "1"}])
async def test_a_run_without_the_figures_tells_the_model_what_to_use(desflow, choice):
    arguments = {
        "file": "shop.yaml",
        "until": "3600",
        "seed": 7,
        "variables": {"PACKERS": "3"},
    }
    async with simulation.desflow as server:
        summary = await server.direct_call_tool("run", arguments | choice)
    with pytest.raises(ModelRetry, match="no replications"):
        simulation.read_run(summary)


async def test_the_page_shows_the_chat(desflow):
    app = ChatApp(
        served(simulation),
        cards=cards.cards,
        labels=cards.labels,
        suggestions=[QUESTION],
    )
    (output,) = await screens(app, [QUESTION])
    assert_on_page("examples/simulation-agent.md", "simulation-agent", output)
