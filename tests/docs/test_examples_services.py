"""The Local Services Agent and Shop Operations, on a stand-in for odctl's MCP server."""

import pytest
from example_chat import answer, rows, session_of, tools
from fastmcp.client.transports import StdioTransport
from odctl_stand_in import Odctl
from pydantic_ai.mcp import MCPToolset
from snippet_runs import assert_on_page, screens, served

from ag_ui_kit.client.items import SubagentItem
from ag_ui_kit.terminal import ChatApp
from examples.local_services_agent import agent as services
from examples.local_services_agent import cards as services_cards
from examples.local_services_agent.scripted import kafka_port
from examples.shop_operations import agent as operations
from examples.shop_operations import cards as operations_cards

KAFKA_QUESTION = "Is Kafka running? Start it if not."
ORDERS_QUESTION = (
    "Send an hour of orders with 3 packers to Kafka, and start Kafka if it is not "
    "running."
)


@pytest.fixture
def odctl(monkeypatch):
    """The stand-in, in place of the process that both examples start."""
    stand_in = Odctl()
    for example in (services, operations):
        client = MCPToolset(stand_in.server).client
        monkeypatch.setattr(example.odctl, "client", client)
    return stand_in


@pytest.fixture
def desflow(monkeypatch, tmp_path):
    """The real `desflow mcp`, on the shop without its Kafka sink."""
    text = (services.FOLDER.parent / "shop_operations" / "shop_kafka.yaml").read_text()
    (tmp_path / "shop_kafka.yaml").write_text(text.split("egress:")[0])
    transport = StdioTransport(
        "desflow", ["mcp", "--allow-changes"], cwd=str(tmp_path), keep_alive=False
    )
    client = MCPToolset(transport, init_timeout=60).client
    monkeypatch.setattr(operations.desflow, "client", client)


async def test_the_stand_in_has_the_tools_of_odctl(tmp_path):
    """The real server lists its tools without Docker."""
    transport = StdioTransport(
        "odctl", ["mcp", "--allow-changes"], cwd=str(tmp_path), keep_alive=False
    )
    shapes = []
    for toolset in (
        MCPToolset(transport, init_timeout=60),
        MCPToolset(Odctl().server),
    ):
        async with toolset:
            shapes.append(
                {
                    tool.name: (
                        sorted(tool.input_schema["properties"]),
                        sorted(tool.input_schema.get("required", [])),
                    )
                    for tool in await toolset.list_tools()
                }
            )
    real, stand_in = shapes
    assert stand_in == real


async def test_kafka_starts_after_approve(odctl):
    session = session_of(services, services_cards)
    await session.send(KAFKA_QUESTION)
    assert session.status == "waiting"
    assert odctl.started == []

    await answer(session, approve=True)
    assert session.status == "idle"
    assert odctl.started == [["kafka-lite"]]
    assert tools(session) == [("ps", "done"), ("up", "done"), ("ps", "done")]
    last = [item for item in session.items if item.name == "ps"][-1]
    assert ["kafka", "running", "", "9092"] in rows(last)
    assert "9092" in session.messages[-1].content


async def test_nothing_starts_after_deny(odctl):
    session = session_of(services, services_cards)
    await session.send(KAFKA_QUESTION)
    await answer(session, approve=False)
    assert session.status == "idle"
    assert odctl.started == []
    assert ("up", "denied") in tools(session)


def test_the_approval_shows_every_argument():
    card = services_cards.up({"profiles": ["kafka-lite"], "pull": True})
    fields = next(w for w in card.widgets if w.type == "fields").fields
    assert [(field.label, field.value) for field in fields] == [
        ("Profiles", "kafka-lite"),
        ("Pull", "True"),
    ]


def test_a_stopped_kafka_does_not_run():
    kafka = {"service": "kafka", "state": "exited", "ports": []}
    assert kafka_port([kafka]) is None
    running = {"state": "running", "ports": [{"host": 9092}]}
    assert kafka_port([kafka | running]) == 9092


async def test_the_agent_cannot_call_down(odctl):
    toolset = services.with_approval(services.odctl)
    async with services.odctl:
        names = [tool.name for tool in await services.odctl.list_tools()]
    assert "down" in names
    assert "down" not in services.TOOLS
    assert toolset is not None


async def test_operations_start_kafka_and_run_the_shop(odctl, desflow):
    session = session_of(operations, operations_cards)
    await session.send(ORDERS_QUESTION)
    assert session.status == "waiting"
    await answer(session, approve=True)

    assert odctl.started == [["kafka-lite"]]
    assert tools(session) == [
        ("ask_services", "done"),
        ("start_services", "done"),
        ("ask_services", "done"),
        ("ask_simulation", "done"),
    ]
    delegates = [item for item in session.items if isinstance(item, SubagentItem)]
    assert [(item.name, item.status) for item in delegates] == [
        ("services_agent", "done"),
        ("services_agent", "done"),
        ("simulation_agent", "done"),
    ]
    assert tools(session, delegates[0].id)[0] == ("ps", "done")
    assert ("run", "done") in tools(session, delegates[2].id)
    report = next(item for item in session.items if item.name == "ask_simulation")
    ((packers, packed, wait, utilisation),) = rows(report)
    run = report.data["runs"][0]
    assert packers == 3
    assert packed == run["packed"]
    assert wait == round(run["mean_wait"], 2)
    assert utilisation == round(run["utilisation"], 1)
    assert "sim-events" in session.messages[-1].content


async def test_a_delegate_that_fails_ends_the_run(odctl, monkeypatch):
    async def broken(*args, **options):
        raise RuntimeError("odctl is not installed")

    monkeypatch.setattr(operations.odctl, "process_tool_call", broken)
    session = session_of(operations, operations_cards)
    await session.send(ORDERS_QUESTION)
    assert session.status == "idle"
    (delegate,) = (i for i in session.items if isinstance(i, SubagentItem))
    assert delegate.status == "failed"
    assert "odctl is not installed" in session.items[-1].text


async def test_operations_do_nothing_after_deny(odctl, desflow):
    session = session_of(operations, operations_cards)
    await session.send(ORDERS_QUESTION)
    await answer(session, approve=False)
    assert odctl.started == []
    assert "ask_simulation" not in dict(tools(session))
    assert "did not send" in session.messages[-1].content


async def test_the_page_shows_the_start_of_kafka(odctl):
    app = ChatApp(
        served(services),
        cards=services_cards.cards,
        labels=services_cards.labels,
        suggestions=[KAFKA_QUESTION],
    )
    output = (await screens(app, [KAFKA_QUESTION, "Approve"]))[-1]
    assert_on_page("examples/local-services-agent.md", "local-services-agent", output)


async def test_the_page_shows_the_operations(odctl, desflow):
    cards = operations_cards.cards
    app = ChatApp(served(operations), cards=cards, suggestions=[ORDERS_QUESTION])
    output = (await screens(app, [ORDERS_QUESTION, "Approve"]))[-1]
    assert_on_page("examples/shop-operations.md", "shop-operations", output)


def test_the_two_blueprints_describe_one_shop():
    """Shop Operations runs the shop of the Simulation Agent, plus the sink."""
    import yaml

    folder = services.FOLDER.parent
    shop = yaml.safe_load((folder / "simulation_agent" / "shop.yaml").read_text())
    path = folder / "shop_operations" / "shop_kafka.yaml"
    with_sink = yaml.safe_load(path.read_text())
    (sink,) = with_sink.pop("egress")
    assert with_sink == shop
    assert sink["type"] == "Kafka"
    assert sink["config"]["event_topic"] == "sim-events"
