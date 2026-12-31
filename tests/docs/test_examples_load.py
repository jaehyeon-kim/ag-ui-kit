"""What the examples share: the start of their data, `load.py`, `app.yaml` and the ports."""

import re
import runpy
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import dispatch_database
import httpx
import pytest
import support_desk_database
import uvicorn
import yaml
from docs_helpers import REPO, app_folder, example_app
from example_data import Server, records
from nicegui import ui
from pydantic_ai import messages

from ag_ui_kit import terminal

NAMES = ("support_desk", "warehouse_operations", "delivery_dispatch")
FIELDS = ["title", "description", "icon", "agent", "web", "data", "env", "gallery"]
FROM_THE_GALLERY = {
    "AGENT_PORT",
    "WEB_PORT",
    "AGENT_URL",
    "AG_UI_KIT_GALLERY",
}
OF_THE_LOGIN = {"SUPPORT_DESK_PASSWORD", "STORAGE_SECRET"}
"""The gallery has a login of its own, so the page of the Support Desk needs neither."""
DATA = {"support_desk": support_desk_database, "delivery_dispatch": dispatch_database}
MODELS = {
    "support_desk": support_desk_database.SHOP,
    "delivery_dispatch": dispatch_database.MODEL,
}
A_WEEK = [datetime(2026, 12, day, 12) for day in range(3, 10)]


@pytest.mark.parametrize(
    ("now", "start"),
    [
        (datetime(2027, 1, 1, 0, 5), datetime(2026, 12, 23, 8)),
        (datetime(2028, 2, 29, 23, 59), datetime(2028, 2, 20, 8)),
        (datetime(2028, 3, 5, 12), datetime(2028, 2, 25, 8)),
        *((now, now.replace(hour=8) - timedelta(days=9)) for now in A_WEEK),
    ],
)
def test_the_last_orders_of_the_shop_are_of_today(now, start):
    assert example_app("support_desk").load.start_of(now) == start


@pytest.mark.parametrize(
    ("now", "start"),
    [
        (datetime(2027, 1, 1, 0, 5), datetime(2026, 12, 28, 8)),
        (datetime(2027, 1, 1, 12), datetime(2026, 12, 29, 8)),
        (datetime(2028, 3, 1, 12), datetime(2028, 2, 27, 8)),
        # The routes stand still at 10:52, so before that they are of yesterday
        (datetime(2026, 12, 3, 10, 51, 59), datetime(2026, 11, 29, 8)),
        (datetime(2026, 12, 3, 10, 52), datetime(2026, 11, 30, 8)),
        *((now, now.replace(hour=8) - timedelta(days=3)) for now in A_WEEK),
    ],
)
def test_the_vans_drive_on_the_newest_day(now, start):
    found = example_app("delivery_dispatch").load.start_of(now)
    assert found == start
    present = found + timedelta(days=3, hours=2, minutes=52)
    assert f"{present:%H:%M}" == "10:52"
    assert timedelta(0) <= now - present < timedelta(days=1)


@pytest.mark.parametrize("name", MODELS)
def test_another_start_moves_every_date_and_nothing_else(name):
    """Over the 29 February and a new year, the order and the distances stay."""
    start_of = example_app(name).load.start_of
    runs = []
    for now in (DATA[name].NOW, datetime(2028, 3, 2, 12), datetime(2027, 1, 1, 12)):
        start = start_of(now)
        # desflow reads a start without an offset as UTC
        zero = start.replace(tzinfo=UTC)
        runs.append(
            [
                record
                | {"timestamp": datetime.fromisoformat(record["timestamp"]) - zero}
                for record in records(MODELS[name], start)
            ]
        )
    assert runs[0]
    assert runs[0] == runs[1] == runs[2]


def _change(name, database):
    """Do what a user of the example does."""
    if name == "support_desk":
        database.refund("ana@example.com", 1008, "keep", "Damaged")
        database.cancel("ana@example.com", 1021)
        database.redeem("ana@example.com", "WELCOME10")
        return
    database.move_stops(3, None, database.van_of_each(database.propose(3)))
    day = database.read_day()["date"]
    database.move_delivery("Miller", day, "14:30", "Ring twice")


def _tables(name, opened):
    """Every row of every table, also of those that belong to the application."""
    schema = {"support_desk": "support_desk", "delivery_dispatch": "dispatch"}[name]
    with opened() as db:
        query = f"SELECT name FROM {schema}.sqlite_master WHERE type = 'table'"
        tables = sorted(row["name"] for row in db.execute(query).fetchall())
        return {
            table: db.execute(f"SELECT * FROM {schema}.{table}").fetchall()
            for table in tables
        }


@pytest.fixture(params=MODELS)
def loaded(request, monkeypatch, tmp_path):
    """An example whose data is loaded, with the stand-in for its server."""
    name = request.param
    app = example_app(name)
    opened = DATA[name].filled(tmp_path / "example.db")
    monkeypatch.setattr(app.database, "_opened", opened)
    server = Server(MODELS[name], lambda start: DATA[name].write(opened, start))
    monkeypatch.setattr(httpx, "Client", server.client)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    app.load.load(DATA[name].NOW)
    return SimpleNamespace(name=name, app=app, opened=opened, server=server)


def test_a_second_start_gives_the_first_data_again(loaded):
    first = _tables(loaded.name, loaded.opened)
    now = DATA[loaded.name].NOW
    _change(loaded.name, loaded.app.database)
    assert _tables(loaded.name, loaded.opened) != first
    loaded.app.load.load(now)
    assert _tables(loaded.name, loaded.opened) == first
    # A week later, the same rows have newer dates
    loaded.app.load.load(now + timedelta(days=7))
    later = _tables(loaded.name, loaded.opened)
    assert later != first
    for table, rows in later.items():
        for row, before in zip(rows, first[table], strict=True):
            if before.get("timestamp"):
                moved = datetime.fromisoformat(before["timestamp"]) + timedelta(days=7)
                assert datetime.fromisoformat(row["timestamp"]) == moved
            assert row | {"timestamp": ""} == before | {"timestamp": ""}


def test_a_start_that_fails_says_why(loaded, monkeypatch):
    loaded.server.run_status = "failed"
    with pytest.raises(SystemExit, match="The run failed: the disk is full"):
        loaded.app.load.load(DATA[loaded.name].NOW)
    loaded.server.parse_status = "error"
    with pytest.raises(SystemExit, match="cannot read"):
        loaded.app.load.load(DATA[loaded.name].NOW)
    loaded.server.parse_status = "ok"
    assert loaded.server.stopped == []
    # Of the upload first, then of the run, which must not write beside the next one
    monkeypatch.setattr(loaded.app.load, "LONGEST", -1)
    with pytest.raises(SystemExit, match="did not end within"):
        loaded.app.load.load(DATA[loaded.name].NOW)
    assert loaded.server.stopped == []
    wait = loaded.app.load._wait

    def only_the_run(api, path, field, going_on):
        if "/sims/" in path:
            return {"parse_status": "ok"}
        loaded.server.is_going_on = True
        return wait(api, path, field, going_on)

    monkeypatch.setattr(loaded.app.load, "_wait", only_the_run)
    with pytest.raises(SystemExit, match="did not end within"):
        loaded.app.load.load(DATA[loaded.name].NOW)
    assert loaded.server.stopped == ["/api/v1/runs/run-1/stop"]


@pytest.mark.parametrize("name", MODELS)
def test_a_server_that_is_off_says_how_to_start_it(name, monkeypatch, tmp_path):
    app = example_app(name)
    opened = DATA[name].filled(tmp_path / "example.db")
    monkeypatch.setattr(app.database, "_opened", opened)

    def refuse(**options):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "Client", refuse)
    folder = REPO / "examples" / name
    with app_folder(folder):
        monkeypatch.setitem(sys.modules, "database", app.database)
        with pytest.raises(SystemExit, match="odctl up desflow-lite"):
            runpy.run_path(str(folder / "load.py"), run_name="__main__")


@pytest.mark.parametrize("name", NAMES)
def test_the_file_of_the_gallery_agrees_with_the_example(name):
    folder = REPO / "examples" / name
    app = yaml.safe_load((folder / "app.yaml").read_text(encoding="utf-8"))
    assert list(app) == FIELDS
    assert app["title"].lower().replace(" ", "_") == name
    assert app["env"]["llm_model"] == "ollama:qwen3.5:4b"
    for field in ("icon", "agent", "web", "data"):
        assert (folder / app[field]).is_file(), app[field]
    code = "".join(p.read_text(encoding="utf-8") for p in folder.glob("*.py"))
    read = set(re.findall(r'environ(?:\.get\(|\[)\s*"(\w+)"', code))
    # The gallery gives the key to the client of the provider
    given = {entry.upper() for entry in app["env"]} - {"LLM_API_KEY"}
    assert given == read - FROM_THE_GALLERY - OF_THE_LOGIN


def _start(name, program, monkeypatch):
    """Run a program of an example, and return how it starts its server or its chat."""
    folder = Path(REPO / "examples" / name)
    started = []

    def note(*arguments, **options):
        started.append(SimpleNamespace(arguments=arguments, options=options))

    for place, function in ((uvicorn, "run"), (ui, "run"), (terminal, "run")):
        monkeypatch.setattr(place, function, note)
    database = SimpleNamespace(**vars(example_app(name).database))
    database.prepare = lambda: None
    # Pydantic AI knows the event of the agent from the line above, and takes it once
    monkeypatch.delitem(messages.CUSTOM_EVENT_TYPES, "shown", raising=False)
    with app_folder(folder):
        monkeypatch.setitem(sys.modules, "database", database)
        found = runpy.run_path(str(folder / program), run_name="__main__")
    (one,) = started
    return found, one


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("is_given", [False, True])
def test_the_ports_and_the_address_come_from_the_variables(name, is_given, monkeypatch):
    given = {
        "AGENT_PORT": "9001",
        "WEB_PORT": "9002",
        "AGENT_URL": "http://127.0.0.1:9001",
    }
    for variable, value in given.items():
        if is_given:
            monkeypatch.setenv(variable, value)
        else:
            monkeypatch.delenv(variable, raising=False)
    address = given["AGENT_URL"] if is_given else "http://127.0.0.1:8000"
    _, agent = _start(name, "agent.py", monkeypatch)
    assert agent.options["port"] == (9001 if is_given else 8000)
    page, web = _start(name, "web.py", monkeypatch)
    assert web.options["port"] == (9002 if is_given else 8080)
    assert page["AGENT"] == address
    _, chat = _start(name, "terminal.py", monkeypatch)
    assert chat.arguments == (address,)
