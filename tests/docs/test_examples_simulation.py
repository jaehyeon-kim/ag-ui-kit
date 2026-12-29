"""The Simulation Agent, on the real `desflow mcp`, which needs no service."""

import json
from pathlib import Path

import pytest
from example_chat import rows, session_of, tools, widgets
from fastmcp.client.transports import StdioTransport
from pydantic_ai.exceptions import ModelRetry
from pydantic_ai.mcp import MCPToolset
from snippet_runs import assert_on_page, screens, served

from ag_ui_kit import BarChart, Diagram, Metrics
from ag_ui_kit.client.items import StateItem
from ag_ui_kit.terminal import ChatApp
from examples.simulation_agent import agent as simulation
from examples.simulation_agent import cards
from examples.simulation_agent.scripted import packers_in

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


async def test_the_cards_hold_the_figures_of_desflow(desflow):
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
    (chart,) = widgets(states["/runs"], BarChart)
    assert chart.labels == ["2", "3", "4"]
    assert chart.series[0].values == [round(wait, 2) for wait in waits]
    (figures,) = widgets(states["/runs"], Metrics)
    assert [figure.value for figure in figures.items] == [
        round(waits[-1], 2),
        round(results[-1]["utilisation"], 1),
        results[-1]["packed"],
    ]
    assert figures.items[0].is_good
    (diagram,) = widgets(states["/model"], Diagram)
    assert diagram.lines({"warning": "! "}) == [
        "orders → pack: spawn",
        "pack → ! packers: uses",
        "pack → exit: next",
    ]


def test_the_change_of_a_short_wait_is_not_rounded_twice():
    """From 0.014 to 0.016 is 14 percent, and from 0.01 to 0.02 would be 100."""
    run = {"packers": 3, "packed": 2086, "utilisation": 19.7}
    (wait, *_) = cards.runs_metrics(
        [run | {"mean_wait": 0.014}, run | {"mean_wait": 0.016}]
    ).items
    assert wait.change == "+14 %"


def test_a_run_after_one_without_a_wait_has_no_change():
    """With enough packers no order waits, and nothing can be divided by zero."""
    run = {"packers": 9, "packed": 2086, "mean_wait": 0.0, "utilisation": 19.7}
    (wait, *_) = cards.runs_metrics([run, run | {"packers": 10}]).items
    assert wait.value == 0
    assert wait.change is None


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


@pytest.mark.parametrize(
    ("question", "packers"),
    [
        (QUESTION, ["2", "3", "4"]),
        ("How long in 1 hour with 2, 3, and 4 packers?", ["2", "3", "4"]),
        ("Send 1 hour of orders with 3 packers to Kafka", ["3"]),
        ("And with 1 packer or 12 packers?", ["1", "12"]),
        ("How long is the wait after 2 hours?", []),
    ],
)
def test_only_the_numbers_of_the_packers_count(question, packers):
    assert packers_in(question) == packers


async def test_a_second_question_runs_the_shop_again(desflow):
    """The runs of the first question belong to that question."""
    session = session_of(simulation, cards)
    await session.send("How long with 2 packers?")
    await session.send("And with 5 packers?")
    results = [
        json.loads(m.content)["packers"]
        for m in session.messages
        if m.role == "tool" and "mean_wait" in m.content
    ]
    assert results == [2, 5]
    assert session.messages[-1].content.endswith("with 5 packers.")
