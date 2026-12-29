"""The Local Services Agent and Shop Operations, on a stand-in for odctl's MCP server."""

from types import SimpleNamespace

import pytest
from example_chat import answer, rows, session_of, tools, widgets
from fastmcp.client.transports import StdioTransport
from odctl_stand_in import Odctl
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.messages import ModelResponse, TextPart, ToolReturnPart
from pydantic_ai.models.function import FunctionModel
from snippet_runs import assert_on_page, screens, served

from ag_ui_kit import Metrics, Progress, Table, Tabs, Tasks
from ag_ui_kit.client.items import ActivityItem, StateItem, SubagentItem
from ag_ui_kit.terminal import ChatApp
from examples.local_services_agent import agent as services
from examples.local_services_agent import cards as services_cards
from examples.local_services_agent.scripted import answer as services_answer
from examples.local_services_agent.scripted import kafka_port
from examples.models import Turn
from examples.shop_operations import agent as operations
from examples.shop_operations import cards as operations_cards
from examples.shop_operations.scripted import coordinator

KAFKA_QUESTION = "Is Kafka running? Start it if not."
ORDERS_QUESTION = (
    "Send an hour of orders with 3 packers to Kafka, and start Kafka if it is not "
    "running."
)


def _use(monkeypatch, stand_in):
    """Put the stand-in in place of the processes that both examples start."""
    for toolset in (services.odctl, services.watcher, operations.odctl):
        client = MCPToolset(stand_in.server).client
        monkeypatch.setattr(toolset, "client", client)
    return stand_in


@pytest.fixture
def odctl(monkeypatch):
    """The stand-in of odctl."""
    return _use(monkeypatch, Odctl())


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


def _steps(session):
    """How many services are ready, and the steps, of the only start."""
    (item,) = (i for i in session.items if isinstance(i, ActivityItem))
    (bar,), (steps,) = widgets(item, Progress), widgets(item, Tasks)
    return bar.value, [(step.title, step.status) for step in steps.items]


async def test_the_card_follows_the_start(monkeypatch):
    _use(monkeypatch, Odctl(seconds=0.05))
    monkeypatch.setattr(services, "SECONDS_BETWEEN_LOOKS", 0.01)
    session = session_of(services, services_cards)
    seen = []

    async def look(*_):
        if any(isinstance(item, ActivityItem) for item in session.items):
            seen.append(_steps(session))

    session.add_listener(
        SimpleNamespace(
            item_added=look,
            item_changed=look,
            text_added=look,
            item_removed=look,
            status_changed=look,
        )
    )
    await session.send(KAFKA_QUESTION)
    await answer(session, approve=True)
    assert list(dict.fromkeys(ready for ready, _ in seen)) == [0, 1, 2, 3, 4]
    half = next(dict(steps) for ready, steps in seen if ready == 2)
    assert half["kafka"] == "done"
    assert half["karapace"] == "waiting"
    assert _steps(session)[1][-1] == ("karapace", "done")


async def test_a_start_that_fails_names_the_service(monkeypatch):
    _use(monkeypatch, Odctl(broken="kafka"))
    session = session_of(services, services_cards)
    await session.send(KAFKA_QUESTION)
    await answer(session, approve=True)
    assert _steps(session) == (
        1,
        [
            ("connect", "done"),
            ("kafka", "failed"),
            ("kafka-ui", "skipped"),
            ("karapace", "skipped"),
        ],
    )


async def test_a_look_that_fails_does_not_end_the_start(monkeypatch):
    """The answer of `up` counts, and the card only follows it."""
    stand_in = _use(monkeypatch, Odctl(is_blind=True))

    async def call_tool(name, args):
        return await services.odctl.direct_call_tool(name, args)

    async with services.odctl:
        done = await services.report_start(
            SimpleNamespace(), call_tool, "up", {"profiles": ["kafka-lite"]}
        )
    assert "successfully started" in done
    assert stand_in.started == [["kafka-lite"]]


def test_the_status_of_a_service():
    ready = {"state": "running", "health": "healthy"}
    ended = {"state": "exited", "health": None}
    assert services.status_of(ready) == "done"
    assert services.status_of(ready | {"health": "starting"}) == "running"
    assert services.status_of(ended) == "running"
    assert services.status_of(ended, "done") == "done"
    assert services.status_of(ended, "failed") == "failed"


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


def test_a_kafka_without_a_port_is_not_started_again():
    """A changed Compose file may publish no port."""
    kafka = {"service": "kafka", "state": "running", "ports": []}
    look = ToolReturnPart("ps", {"containers": [kafka]}, "1")
    answer = services_answer(Turn(KAFKA_QUESTION, [look]))
    assert answer == "Kafka is running, but it has no port on this computer."
    report = ToolReturnPart("ask_services", SimpleNamespace(containers=[kafka]), "1")
    answer = coordinator(Turn(ORDERS_QUESTION, [report]))
    assert "did not send" in answer


async def test_the_agent_cannot_call_down(odctl):
    offered = set()

    def look(messages, info):
        offered.update(tool.name for tool in info.function_tools)
        return ModelResponse(parts=[TextPart("Nothing to do.")])

    async with services.odctl:
        names = [tool.name for tool in await services.odctl.list_tools()]
    assert "down" in names
    with services.agent.override(model=FunctionModel(look)):
        await services.agent.run("Remove Kafka.")
    assert offered == services.TOOLS
    assert "down" not in offered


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
    report = next(
        item for item in session.items if getattr(item, "name", "") == "ask_simulation"
    )
    (card,) = (item for item in session.items if isinstance(item, StateItem))
    (tabs,) = widgets(card, Tabs)
    assert [tab.label for tab in tabs.tabs] == ["Services", "Simulation"]
    assert len(widgets(card, Metrics)) == 1
    containers, runs = widgets(card, Table)
    assert ["kafka", "running", "", "9092"] in containers.rows
    ((packers, packed, wait, utilisation),) = runs.rows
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
    output = (await screens(app, [ORDERS_QUESTION, "Approve", "Simulation"]))[-1]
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
