"""Warehouse Operations, on a stand-in for its server and with fixed answers for its model."""

import asyncio
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from ag_ui.core import TextMessageContentEvent
from docs_helpers import app_folder, example_app, load
from example_chat import click, session_of, tools, widgets
from nicegui.testing.user_simulation import user_simulation
from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, UserPromptPart
from pydantic_ai.models.function import DeltaToolCall, FunctionModel
from scripted_model import Call, scripted_model
from snippet_runs import screens, served
from warehouse_database import Warehouse

from ag_ui_kit import (
    Alert,
    Badges,
    BarChart,
    Button,
    Carousel,
    Code,
    Collapsible,
    ComponentRegistry,
    Diagram,
    Fields,
    GaugeChart,
    HeatmapChart,
    LineChart,
    Links,
    Metrics,
    NumberInput,
    PieChart,
    Progress,
    ScatterChart,
    Slider,
    Table,
    Tasks,
    Tree,
    web,
)
from ag_ui_kit.client.items import ToolItem
from ag_ui_kit.models.card import walk
from ag_ui_kit.terminal import ChatApp

APP = example_app("warehouse_operations")
agent, cards, database, simulation = APP.agent, APP.cards, APP.database, APP.simulation
FOLDER = Path(agent.__file__).parent
OPENED = database._opened
THIRD = "Orders wait too long. Would a third packer help?"


@pytest.fixture(autouse=True)
def warehouse(monkeypatch, tmp_path):
    """Give each test a server and a database of its own."""
    found = Warehouse(tmp_path / "warehouse.db")
    monkeypatch.setattr(database, "_opened", found.opened)
    monkeypatch.setattr(simulation, "_server", found.client)
    return found


def _in(card, kind):
    return [p.widget for p in walk(card.widgets) if isinstance(p.widget, kind)]


def _one(card, kind):
    (widget,) = _in(card, kind)
    return widget


def _answer(session):
    return session.messages[-1].content


def _client(answer):
    """A client whose server answers each request with a function."""
    transport = httpx.MockTransport(answer)
    return lambda: httpx.AsyncClient(transport=transport, base_url="http://desflow")


async def test_a_third_packer_is_compared_with_today(warehouse):
    session = session_of(agent, cards)
    await session.send(THIRD)
    assert list(warehouse.runs.values()) == [(2, 30), (3, 30)]
    assert "an order waits 2.4 minutes in all" in _answer(session)
    assert "Compared with today, the wait is 10.2 minutes shorter" in _answer(session)
    assert "(2.4 instead of 12.6 minutes)" in _answer(session)
    card = cards.experiment(session.state)
    table = _one(card, Table)
    assert table.columns == ["", "Today", "3 packers"]
    assert ["Packers in use (%)", 93, 64] in table.rows
    chart = _one(card, BarChart)
    assert chart.labels == ["Today", "3 packers"]
    # The terminal writes the sum of the parts, which the table names too
    sums = [sum(parts) for parts in zip(*(s.values for s in chart.series), strict=True)]
    waits = ["Wait of an order (min)", *(round(wait, 1) for wait in sums)]
    assert waits in table.rows
    assert _one(card, GaugeChart).value == 64
    changes = [figure.change for figure in _one(card, Metrics).items]
    assert changes == ["-10.2 min", "-29 points", None, None]
    assert not _in(card, Alert)
    assert [badge.style for badge in _one(card, Badges).items] == ["success"] * 3
    assert _one(card, Collapsible).title == "About this run"
    assert {"Packers", "Run"} <= {field.label for field in _one(card, Fields).fields}
    assert _one(card, Links).items[0].url.endswith("/runs/run-2")


async def test_the_chat_shows_the_work_of_the_simulation_agent():
    session = session_of(agent, cards)
    await session.send(THIRD)
    (helper,) = [i for i in session.items if i.kind == "subagent"]
    assert (helper.name, helper.status) == ("Simulation agent", "done")
    assert tools(session) == [("try_numbers", "done")]
    assert tools(session, helper.id) == [("try_packers", "done")]
    (progress,) = [i for i in session.items if i.kind == "activity"]
    assert progress.subagent == helper.id
    assert _one(progress.card, Progress).text == "2 of 2"
    tasks = [(task.title, task.status) for task in _one(progress.card, Tasks).items]
    assert tasks == [("Today", "done"), ("3 packers", "done")]


async def test_a_fourth_packer_is_compared_with_the_third(warehouse):
    session = session_of(agent, cards)
    await session.send(THIRD)
    await session.send("And a fourth?")
    assert list(warehouse.runs.values())[2:] == [(4, 30)]
    assert "No real help compared with 3 packers" in _answer(session)
    assert "(2.1 instead of 2.4 minutes)" in _answer(session)
    # One comparison, because a small model mixes the figures of two
    assert "Compared with today" not in _answer(session)
    table = _one(cards.experiment(session.state), Table)
    assert table.columns == ["", "Today", "3 packers", "4 packers"]
    # The same setting again takes the place of its earlier day
    await session.send(THIRD)
    assert _one(cards.experiment(session.state), Table).columns == table.columns


async def test_an_overload_has_a_warning():
    session = session_of(agent, cards)
    await session.send("What if only 1 packer comes?")
    card = cards.experiment(session.state)
    assert _one(card, Alert).title == "The packers are in use 99 % of the day"
    assert _one(card, Badges).items[1].text == "Packers: overloaded"
    assert "minutes longer" in _answer(session)
    assert "Too much work for the packers" in _answer(session)
    assert _one(card, GaugeChart).label == "1 packer"
    (progress,) = [i for i in session.items if i.kind == "activity"]
    assert _one(progress.card, Tasks).items[1].text == "1 packer, 30 orders an hour"


async def test_a_change_of_one_point_has_no_plural():
    days = [await simulation.run_day(2, orders) for orders in (30, 29)]
    found = simulation.Found(days=days).model_dump()
    # 93 % today, and 91 % with 29 orders an hour
    assert _one(cards.experiment(found), Metrics).items[1].change == "-2 points"
    packers = found["days"][1]["stations"][1]
    packers["used"] += 1
    assert _one(cards.experiment(found), Metrics).items[1].change == "-1 point"


async def test_the_chat_and_the_card_agree_on_an_overload():
    session = session_of(agent, cards)
    await session.send("Can 3 packers handle 45 orders an hour?")
    badges = _one(cards.experiment(session.state), Badges).items
    assert badges[1].text == "Packers: busy"
    assert "packers and loaders, who are busy with more than 75 %" in _answer(session)
    assert badges[0].text == "Pickers: overloaded"
    # First, because a small model takes its conclusion from the first sentence
    assert _answer(session).startswith(
        "Too much work for the pickers, who are overloaded with more than 90 %"
    )
    assert [simulation.load_of(used) for used in (75, 76, 90, 91)] == [
        "fine",
        "busy",
        "busy",
        "overloaded",
    ]


async def test_a_day_that_ends_after_midnight_names_the_next_day():
    session = session_of(agent, cards)
    await session.send("What if only 1 packer comes?")
    day = session.state["days"][-1]
    assert day["last_out"] == "03:44, next day"
    starts = [hour["start"] for hour in day["hours"]]
    assert starts[15:17] == ["23:00", "00:00, next day"]
    assert len(set(starts)) == len(starts)
    # A slow day with 60 orders an hour can go on for more than 24 hours
    assert database.clock(24 * 3600) == "08:00, next day"
    assert database.clock(41 * 3600) == "01:00, day 3"


async def test_the_busy_hours_add_up():
    session = session_of(agent, cards)
    await session.send("When is it busiest?")
    assert session.state["view"] == "Busy hours"
    assert "in the hour from 15:00: 45." in _answer(session)
    card = cards.busy_hours(session.state)
    orders = _one(card, LineChart).series[0].values
    assert sum(orders) == session.state["days"][-1]["orders"] == 316
    heat = _one(card, HeatmapChart)
    assert (heat.rows, heat.columns[0]) == (["Pick", "Pack", "Load"], "08:00")
    assert max(value for value in heat.values[1] if value) > 30


async def test_the_parts_of_an_order_add_up():
    session = session_of(agent, cards)
    await session.send("Where does the time go?")
    assert "The largest part is: wait for packers." in _answer(session)
    card = cards.order_time(session.state)
    pie = _one(card, PieChart)
    assert pie.labels[:2] == ["Wait for packers", "Other waits"]
    whole = sum(part["minutes"] for part in session.state["days"][-1]["parts"])
    assert sum(pie.values) == pytest.approx(whole, abs=0.3)
    day = session.state["days"][-1]
    waits = sum(p["minutes"] for p in day["parts"] if p["name"].startswith("Wait"))
    assert waits == pytest.approx(day["wait"])
    assert len(_one(card, ScatterChart).series[0].points) == day["orders"]


async def test_the_model_is_the_one_of_the_server():
    session = session_of(agent, cards)
    await session.send("How does the simulation work?")
    assert "4 pickers, 2 packers, 2 loaders" in _answer(session)
    card = cards.model(session.state)
    assert "sim_id: Warehouse" in _one(card, Code).text
    assert {"Pick", "Pack", "Load"} <= {n.label for n in _one(card, Diagram).nodes}
    people = _one(card, Tree).nodes[2]
    assert [(n.label, n.value) for n in people.nodes] == [
        ("Pickers", 4),
        ("Packers", 2),
        ("Loaders", 2),
    ]


def test_there_is_no_card_before_the_first_day():
    empty = simulation.Found().model_dump()
    assert [draw(empty) for draw in cards.VIEWS.values()] == [None] * 4


async def test_the_form_and_the_ideas_send_a_question(warehouse):
    session = session_of(agent, cards)
    await session.send("Let me choose the numbers myself.")
    (form,) = [i for i in session.items if isinstance(i, ToolItem)]
    assert widgets(form, Slider)
    assert widgets(form, NumberInput)
    await click(session, form, "Simulate the day", {"packers": 5, "orders": 40})
    assert list(warehouse.runs.values())[-1] == (5, 40)
    asked = [m.content for m in session.messages if m.role == "user"]
    assert asked[-1] == "Try 5 packers with 40 orders an hour."
    (carousel,) = widgets(form, Carousel)
    third = carousel.slides[1][1]
    assert isinstance(third, Button)
    await session.send(third.value)
    assert list(warehouse.runs.values())[-1] == (3, 30)


@pytest.mark.parametrize(
    ("question", "words"),
    [
        ("Would 12 packers help?", "8 packing tables"),
        ("What if 90 orders come an hour?", "10 to 60 orders an hour"),
        ("What if 0 packers come?", "at least 1 packer"),
    ],
)
async def test_a_day_outside_the_model_is_not_simulated(warehouse, question, words):
    session = session_of(agent, cards)
    await session.send(question)
    assert words in _answer(session)
    assert not warehouse.runs


@pytest.mark.parametrize(
    "question",
    [
        THIRD,
        "When is it busiest?",
        "Where does the time go?",
        "How does the simulation work?",
    ],
)
async def test_a_missing_simulation_says_what_to_do(warehouse, question):
    warehouse.is_uploaded = False
    session = session_of(agent, cards)
    await session.send(question)
    assert "python load.py" in _answer(session)


def test_the_model_is_uploaded_and_the_earlier_days_are_removed(warehouse):
    asyncio.run(simulation.run_day(2, 30))
    warehouse.is_uploaded = False
    APP.load.main()
    assert warehouse.is_uploaded
    with database._opened() as db:
        assert db.execute("SELECT * FROM warehouse.steps").fetchall() == []
    # The day of a run is today, from the hour at which the warehouse opens
    (start,) = warehouse.starts
    assert start.hour == database.OPENS_AT
    assert abs(datetime.now() - start) < timedelta(days=1, hours=1)


@pytest.mark.parametrize(
    ("status", "words"), [("error", "cannot read"), ("pending", "did not read")]
)
def test_a_model_that_the_server_does_not_read_is_told(
    monkeypatch, warehouse, status, words
):
    monkeypatch.setattr(simulation, "LONGEST_RUN", 0.3)
    warehouse.parse_status = status
    with pytest.raises(SystemExit, match=words):
        APP.load.main()


def test_the_gallery_has_no_link_to_the_server(monkeypatch):
    day = asyncio.run(simulation.run_day(2, 30)).model_dump()
    assert [part.type for part in cards._about(day)] == ["fields", "links"]
    monkeypatch.setattr(cards, "IN_GALLERY", True)
    assert [part.type for part in cards._about(day)] == ["fields"]


async def test_a_failed_run_is_told(warehouse, capsys):
    warehouse.fails = True
    session = session_of(agent, cards)
    await session.send("When is it busiest?")
    assert "The simulated day failed on the desflow server" in _answer(session)
    assert "disk" not in _answer(session)
    assert "the disk is full" in capsys.readouterr().out
    (progress,) = [i for i in session.items if i.kind == "activity"]
    assert _one(progress.card, Tasks).items[0].status == "failed"


@pytest.mark.parametrize(
    ("status", "words"),
    [(401, "refuses the login"), (422, "could not do this. Please try again")],
)
async def test_a_refusal_of_the_server_is_told(monkeypatch, capsys, status, words):
    detail = {"detail": "9, above its max_cap of 8"}
    refuse = _client(lambda request: httpx.Response(status, json=detail))
    monkeypatch.setattr(simulation, "_server", refuse)
    with pytest.raises(simulation.ServerError, match=words) as raised:
        await simulation.run_day(9, 30)
    assert "max_cap" not in str(raised.value)
    assert ("above its max_cap" in capsys.readouterr().out) == (status == 422)


@pytest.mark.parametrize("missing", ["flows.orders.finished", "tasks.pack.wait_mean"])
async def test_a_day_without_a_figure_is_told(warehouse, missing):
    warehouse.missing = missing
    with pytest.raises(simulation.ServerError, match="gave no figures"):
        await simulation.run_day(2, 30)


async def test_a_run_that_stays_queued_is_stopped(monkeypatch, warehouse):
    monkeypatch.setattr(simulation, "LONGEST_RUN", 0.3)
    warehouse.is_stuck = True
    async with asyncio.timeout(5):
        with pytest.raises(simulation.ServerError, match="did not end within"):
            await simulation.run_day(2, 30)
    assert warehouse.stopped == ["run-1"]


async def test_stop_in_the_chat_stops_the_run(warehouse):
    warehouse.is_stuck = True
    session = session_of(agent, cards)
    asked = asyncio.create_task(session.send("When is it busiest?"))
    async with asyncio.timeout(10):
        while not warehouse.looks:
            await asyncio.sleep(0.05)
        await session.stop()
        await asked
        while not warehouse.stopped:
            await asyncio.sleep(0.05)
    assert warehouse.stopped == ["run-1"]


async def test_a_run_that_has_ended_is_not_stopped(warehouse):
    await simulation.run_day(2, 30)
    assert not warehouse.stopped


def test_a_database_that_never_answers_is_not_awaited_for_long(monkeypatch):
    given = {}

    def connect(address, **options):
        given.update(options)
        raise database.psycopg.OperationalError("timeout expired")

    monkeypatch.setattr(database.psycopg, "connect", connect)
    with pytest.raises(database.psycopg.OperationalError), OPENED():
        pass
    assert given["connect_timeout"] == 3


async def test_a_server_that_is_off_says_how_to_start_it(monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(simulation, "_server", _client(refuse))
    with pytest.raises(simulation.ServerError, match="odctl up desflow-lite"):
        await simulation.read_model()


async def test_a_day_that_postgresql_does_not_give_is_told(monkeypatch):
    def unreachable(run_id):
        raise database.psycopg.OperationalError("connection refused")

    monkeypatch.setattr(database, "last_out", unreachable)
    with pytest.raises(simulation.ServerError, match="PostgreSQL does not give"):
        await simulation.run_day(2, 30)


def test_a_database_that_is_off_says_how_to_start_it(monkeypatch):
    def unreachable():
        raise database.psycopg.OperationalError("connection refused")

    database.prepare()
    monkeypatch.setattr(database, "_opened", unreachable)
    with pytest.raises(SystemExit, match="odctl up desflow-lite"):
        database.prepare()


@pytest.mark.parametrize(
    ("deltas", "kept"),
    [
        (["Yes", ", it helps.", "\n</think>\n", "Yes, it helps."], "Yes, it helps.\n"),
        (["</think>", "Yes."], "Yes."),
        (["</think>Yes."], "Yes."),
        (["Yes.</think>Yes."], "Yes."),
    ],
)
async def test_an_answer_ends_at_the_mark_of_a_thought(deltas, kept):
    async def events():
        for delta in deltas:
            yield TextMessageContentEvent(message_id="1", delta=delta)

    words = [event.delta async for event in agent.without_marks(events())]
    assert "".join(words) == kept


async def test_the_simulation_agent_has_only_the_tool_of_its_topic():
    offered = []

    def script(turn):
        offered.append(sorted(turn.tools))
        return "Yes."

    with agent.simulation_agent.override(model=scripted_model(script)):
        for topic in ("try_packers", "busy_hours", "order_time", "show_model"):
            await agent.simulation_agent.run(
                f"{topic}: 2 packers, 30 orders an hour",
                deps=agent.Shared(simulation.Found()),
            )
    assert offered == [["try_packers"], ["busy_hours"], ["order_time"], ["show_model"]]


async def test_the_coordinator_reads_only_the_last_two_questions():
    asked = []

    def script(turn):
        asked.append(turn.question)
        return "Yes."

    session = session_of(agent, cards)
    with agent.agent.override(model=scripted_model(script)):
        await session.send("Can 3 packers handle 45 orders an hour?")
        await session.send("One packer is ill.")
    assert asked[-1] == "One packer is ill."
    question = ModelRequest(parts=[UserPromptPart("Why?")])
    said = ModelResponse(parts=[TextPart("So.")])
    talk = [question, said, question, said, question]
    assert agent.last_questions(talk) == talk[2:]
    assert agent.last_questions(talk[:1]) == talk[:1]


@pytest.mark.parametrize("failures", [1, 2])
async def test_a_refused_answer_of_the_model_is_tried_again(failures):
    calls = []

    def script(turn):
        calls.append(turn.question)
        if len(calls) <= failures:
            raise RuntimeError("element <function> closed by </parameter>")
        return [Call("busy_hours", {"day_name": "today"})]

    session = session_of(agent, cards)
    with agent.simulation_agent.override(model=scripted_model(script)):
        await session.send("When is it busiest?")
    (helper,) = [i for i in session.items if i.kind == "subagent"]
    assert helper.status == ("done" if failures == 1 else "failed")
    assert ("45" in _answer(session)) == (failures == 1)
    assert not [i for i in session.items if "</parameter>" in str(vars(i))]


def _say(answers):
    """A model that says each answer in turn, or calls the tools of it."""
    left = iter(answers)

    async def stream(messages, info):
        answer = next(left)
        if isinstance(answer, str):
            yield answer
        else:
            yield {0: DeltaToolCall(answer.tool, json.dumps(answer.args))}

    return FunctionModel(stream_function=stream)


async def test_figures_without_a_tool_do_not_reach_the_user(warehouse):
    call = Call("try_numbers", {"packers": 3})
    answers = ["4 packers handled 30 orders.", call, "An order waits 2.4 minutes."]
    session = session_of(agent, cards)
    with agent.agent.override(model=_say(answers)):
        await session.send("Is it better with 3 or with 4 packers?")
    said = [m.content for m in session.messages if m.role == "assistant" and m.content]
    assert said == ["An order waits 2.4 minutes."]
    assert list(warehouse.runs.values()) == [(2, 30), (3, 30)]


async def test_a_model_that_only_invents_figures_gives_no_answer():
    session = session_of(agent, cards)
    with agent.agent.override(model=_say(["4 packers handled 30 orders."] * 9)):
        await session.send("Is it better with 3 or with 4 packers?")
    assert not [i for i in session.items if "handled" in str(vars(i))]
    assert "Please try again" in session.items[-1].text


async def test_words_without_figures_need_no_tool():
    session = session_of(agent, cards)
    with agent.agent.override(model=_say(["You are welcome."])):
        await session.send("Thank you!")
    assert _answer(session) == "You are welcome."


async def test_words_without_a_tool_are_no_result(warehouse):
    session = session_of(agent, cards)
    invented = scripted_model(lambda turn: "An order waits 5 minutes.")
    with agent.simulation_agent.override(model=invented):
        await session.send(THIRD)
    (helper,) = [i for i in session.items if i.kind == "subagent"]
    assert helper.status == "failed"
    assert "No day was simulated" in _answer(session)
    assert not [i for i in session.items if "5 minutes" in str(vars(i))]
    assert not warehouse.runs


@pytest.mark.parametrize(
    "wrong", [{"packers": 3}, {"packers": 3, "orders_per_hour": 30}]
)
async def test_only_the_numbers_of_the_question_are_simulated(warehouse, wrong):
    calls = []

    def script(turn):
        calls.append(turn.question)
        right = {"packers": 3, "orders_per_hour": 45}
        return [Call("try_packers", wrong if len(calls) == 1 else right)]

    session = session_of(agent, cards)
    with agent.simulation_agent.override(model=scripted_model(script)):
        await session.send("Can 3 packers handle 45 orders an hour?")
    assert list(warehouse.runs.values()) == [(2, 30), (3, 45)]
    assert "With 3 packers and 45 orders an hour" in _answer(session)


async def test_the_answer_names_the_orders_of_today():
    session = session_of(agent, cards)
    await session.send("Can 3 packers handle 45 orders an hour?")
    await session.send("And a fourth?")
    assert "With 4 packers and 30 orders an hour" in _answer(session)


async def test_two_numbers_of_packers_are_compared(warehouse):
    def script(turn):
        if len(turn.results) >= 2:
            return " ".join(str(part.content) for part in turn.results)
        return [Call("try_numbers", {"packers": number}) for number in (3, 4)]

    session = session_of(agent, cards)
    with agent.agent.override(model=scripted_model(script)):
        await session.send("Is it better with 3 or with 4 packers?")
    assert list(warehouse.runs.values()) == [(2, 30), (3, 30), (4, 30)]
    assert "With 3 packers" in _answer(session)
    assert "With 4 packers" in _answer(session)


async def test_a_model_cannot_simulate_more_than_two_days_for_a_message(warehouse):
    def script(turn):
        if len(turn.results) == 3:
            return str(turn.results[-1].content)
        return [Call("try_numbers", {"packers": 3 + len(turn.results)})]

    session = session_of(agent, cards)
    with agent.agent.override(model=scripted_model(script)):
        await session.send(THIRD)
    assert list(warehouse.runs.values()) == [(2, 30), (3, 30), (4, 30)]
    assert "You have the results already" in _answer(session)


async def test_a_failed_call_may_be_made_again(warehouse):
    warehouse.is_uploaded = False

    def script(turn):
        if len(turn.results) == 2:
            return str(turn.results[-1].content)
        warehouse.is_uploaded = bool(turn.results)
        return [Call("look_at_today", {"topic": "busy_hours"})]

    session = session_of(agent, cards)
    with agent.agent.override(model=scripted_model(script)):
        await session.send("When is it busiest?")
    assert "in the hour from 15:00: 45." in _answer(session)


async def test_a_model_that_never_stops_calling_tools_is_stopped(warehouse, capsys):
    call = Call("look_at_today", {"topic": "busy_hours"})
    session = session_of(agent, cards)
    await session.send("When is it busiest?")
    # The script of the simulation agent calls its tool every time
    assert len(warehouse.runs) == 1
    with agent.agent.override(model=scripted_model(lambda turn: [call])):
        await session.send("When is it busiest?")
    # One day for each question, and then the limit
    assert len(warehouse.runs) == 2
    assert "Something went wrong on our side" in session.items[-1].text
    assert "request_limit" not in session.items[-1].text
    assert "request_limit" in capsys.readouterr().out


async def test_a_long_conversation_is_not_stopped(monkeypatch):
    monkeypatch.setattr(agent, "MOST_REQUESTS", 3)
    session = session_of(agent, cards)
    for _ in range(6):
        await session.send("How does the simulation work?")
        assert "The page shows the model" in _answer(session)
    assert not [item for item in session.items if item.kind == "notice"]


async def test_a_question_about_today_forgets_the_numbers_before(warehouse):
    session = session_of(agent, cards)
    await session.send("And a fourth?")
    await session.send("When is it busiest?")
    assert list(warehouse.runs.values())[-1] == (2, 30)


def _page(monkeypatch):
    with app_folder(FOLDER):
        for name in ("database", "simulation", "cards"):
            monkeypatch.setitem(sys.modules, name, getattr(APP, name))
        return load("warehouse_web", FOLDER / "web.py")


def test_an_empty_box_says_that_it_needs_a_number():
    (orders,) = [w for column in cards.form()[0].columns for w in column][1:]
    assert orders.problem("")
    assert not orders.problem("40")


async def test_a_failed_first_day_does_not_cover_an_answer(monkeypatch, warehouse):
    page = _page(monkeypatch)
    session = session_of(agent, cards)
    filled = []
    views = SimpleNamespace(fill=lambda name, card: filled.append(name), today={})
    warehouse.is_uploaded = False
    await page.open_today(session, views)
    assert filled == list(cards.VIEWS)
    filled.clear()
    warehouse.is_uploaded = True
    await session.send("When is it busiest?")
    warehouse.is_uploaded = False
    await page.open_today(session, views)
    assert not filled


async def test_a_question_before_the_first_day_keeps_the_model(monkeypatch):
    page = _page(monkeypatch)
    session = session_of(agent, cards)
    await session.send("When is it busiest?")
    assert session.state["model"] is None
    filled = {}
    views = page.Views.__new__(page.Views)
    views.shown, views.today = {}, {}
    views.tabs = SimpleNamespace(set_value=lambda view: None)
    monkeypatch.setattr(views, "fill", filled.__setitem__)
    views.refresh(session.state)
    assert filled["Model"] is None
    await page.open_today(session, views)
    views.refresh(session.state)
    assert _one(filled["Model"], Diagram)
    assert _one(filled["Busy hours"], HeatmapChart)


async def _open_page(monkeypatch, user, words):
    with app_folder(FOLDER):
        page = _page(monkeypatch)
        monkeypatch.setattr(page, "AGENT", served(agent))
        await user.open("/")
        await user.should_see("Try a day")
        drawn = user.client.elements.values()
        assert sum("agk-mode-button" in e.classes for e in drawn) == 1
        await user.should_see(words, retries=200)


async def test_the_page_says_why_there_is_no_day(monkeypatch, warehouse):
    warehouse.is_uploaded = False
    async with user_simulation() as user:
        await _open_page(monkeypatch, user, "No day was simulated")


async def test_the_page_opens_with_today_and_every_view(monkeypatch):
    drawn = []
    draw = web.draw_card

    def note(card, *arguments):
        drawn.append(card)
        draw(card, *arguments)

    monkeypatch.setattr(web, "draw_card", note)
    async with user_simulation() as user:
        await _open_page(monkeypatch, user, "Last order out")
    shown = {type(p.widget) for card in drawn for p in walk(card.widgets)}
    assert {GaugeChart, HeatmapChart, PieChart, Diagram, Slider, Carousel} <= shown


async def test_each_answer_in_the_terminal_has_its_own_card(monkeypatch):
    monkeypatch.setattr(cards, "cards", ComponentRegistry())
    cards.show_answers()
    session = session_of(agent, cards)
    for question in (THIRD, "When is it busiest?", "Would 12 packers help?"):
        await session.send(question)
    drawn = [
        item.card for item in session.items if item.kind == "tool" and not item.subagent
    ]
    assert _one(drawn[0], GaugeChart)
    assert _one(drawn[1], HeatmapChart)
    assert drawn[2] is None
    assert not [item for item in session.items if item.kind == "state"]


async def test_the_terminal_compares_a_third_packer_with_today():
    cards.show_answers()
    app = ChatApp(
        served(agent),
        title="Warehouse Operations",
        cards=cards.cards,
        actions=cards.actions,
        labels=cards.labels,
        suggestions=[THIRD],
    )
    output = (await screens(app, [THIRD]))[-1]
    for text in ("Compared with today: 2 packers", "↓ 10.2 min", "Wait of an order"):
        assert text in output
