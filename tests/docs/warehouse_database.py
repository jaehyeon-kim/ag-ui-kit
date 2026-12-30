"""Stands in for the desflow server and PostgreSQL, so that the warehouse needs neither.

The server takes the same requests as the real one, and runs the model of the example with
the real desflow. The rows that a run would write to PostgreSQL go to SQLite.
"""

import json
import math
import os
import sqlite3
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any

import httpx
from docs_helpers import REPO

MODEL = REPO / "examples" / "warehouse_operations" / "warehouse.yaml"
_COLUMNS = ("run", "event_id", "task", "items", "ready", "waited", "worked")
_PACKERS = "Warehouse.resources.packers.current_cap"
_ORDERS = "Warehouse.variables.orders_per_hour"


class Connection:
    """Runs a query written for PostgreSQL on SQLite."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        """
        Take the connection.

        Args:
            connection (sqlite3.Connection): The open file.
        """
        self.connection = connection

    def execute(self, query: str, values: Any = ()) -> sqlite3.Cursor:
        """
        Run one query.

        Args:
            query (str): The query, with `%s` for each value.
            values (Any): The values.

        Returns:
            sqlite3.Cursor: The rows, each as a dictionary.
        """
        if query.startswith("SELECT to_regclass"):
            query = "SELECT 1 AS steps"
        return self.connection.execute(query.replace("%s", "?"), values)


def _by_name(cursor: sqlite3.Cursor, row: tuple[Any, ...]) -> dict[str, Any]:
    names = [column[0] for column in cursor.description]
    return dict(zip(names, row, strict=True))


def _desflow(*arguments: str) -> str:
    """Run a command of desflow, and return what it prints."""
    done = subprocess.run(
        [str(Path(sys.executable).with_name("desflow")), *arguments],
        env=os.environ | {"POSTGRES_DSN": "postgresql://unused"},
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return done.stdout


@cache
def _simulated(packers: int, orders: int) -> tuple[dict[str, float], list[Any]]:
    """Run a day with desflow, and return its statistics and its rows without the run."""
    text = MODEL.read_text(encoding="utf-8")
    for old, new in (
        ("orders_per_hour: 30}", f"orders_per_hour: {orders}}}"),
        ("packers: {current_cap: 2,", f"packers: {{current_cap: {packers},"),
    ):
        assert text.count(old) == 1
        text = text.replace(old, new)
    with tempfile.TemporaryDirectory() as folder:
        file, summary = Path(folder, "main.yaml"), Path(folder, "summary.json")
        file.write_text(text, encoding="utf-8")
        options = ["--stdout", "--summary", str(summary), "--log-level", "error"]
        printed = _desflow("run", str(file), *options)
        found = json.loads(summary.read_text(encoding="utf-8"))["statistics"]
    records = (json.loads(line) for line in printed.splitlines() if '"run"' in line)
    rows = [
        (r["key"], r["task"], *(r["value"][name] for name in _COLUMNS[3:]))
        for r in records
    ]
    return {row["statistic"]: row["value"] for row in found}, rows


@cache
def _graph() -> dict[str, Any]:
    """Read the graph of the model with desflow, as the server gives it."""
    # `explain` loads the sinks, and the one of PostgreSQL needs a package that tests lack
    text = MODEL.read_text(encoding="utf-8").partition("\negress:")[0]
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder, "main.yaml")
        file.write_text(text, encoding="utf-8")
        graph: dict[str, Any] = json.loads(_desflow("explain", str(file), "--json"))
    return graph


class Warehouse:
    """The desflow server with the uploaded simulation, and the database it fills."""

    def __init__(self, file: Path) -> None:
        """
        Make an empty database.

        Args:
            file (Path): The new file.
        """
        self.file = file
        self.runs: dict[str, tuple[int, int]] = {}
        self.looks: dict[str, int] = {}
        self.is_uploaded = True
        self.parse_status = "ok"
        self.starts: list[datetime] = []
        self.fails = False
        self.is_stuck = False
        self.stopped: list[str] = []
        self.missing = ""
        with self.opened() as db:
            db.execute(
                "CREATE TABLE warehouse.steps (run TEXT, event_id TEXT, task TEXT, "
                "items INTEGER, ready REAL, waited REAL, worked REAL, "
                "PRIMARY KEY (run, event_id, task))"
            )

    @contextmanager
    def opened(self) -> Iterator[Connection]:
        """
        Take the place of `_opened` in `database.py` of the example.

        Yields:
            Connection: The open database.
        """
        with closing(sqlite3.connect(self.file)) as connection:
            connection.row_factory = _by_name
            connection.create_function("FLOOR", 1, math.floor)
            schema = str(self.file.with_suffix(".steps"))
            connection.execute("ATTACH DATABASE ? AS warehouse", [schema])
            with connection:
                yield Connection(connection)

    def client(self) -> httpx.AsyncClient:
        """
        Take the place of `_server` in `simulation.py` of the example.

        Returns:
            httpx.AsyncClient: A client whose requests stay in this process.
        """
        transport = httpx.MockTransport(self._answer)
        return httpx.AsyncClient(transport=transport, base_url="http://desflow/api/v1")

    def _answer(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api/v1")
        if path == "/runs":
            return self._start(json.loads(request.content))
        kind, name, *rest = path.strip("/").split("/")
        if request.method == "PUT":
            assert MODEL.read_bytes() in request.content
            self.is_uploaded = True
            return httpx.Response(201, json={"parse_status": "pending"})
        if kind == "sims" and not self.is_uploaded:
            return _missing(name)
        if kind == "sims" and rest[:1] == ["graph"]:
            return httpx.Response(200, json=_graph())
        if kind == "sims" and rest[:1] == ["files"]:
            return httpx.Response(200, text=MODEL.read_text(encoding="utf-8"))
        if kind == "sims":
            found = {"entry_file": "main.yaml", "parse_status": self.parse_status}
            return httpx.Response(200, json={"name": name} | found)
        if rest == ["stop"]:
            self.stopped.append(name)
            return httpx.Response(200, json={"run_id": name, "status": "cancelled"})
        if rest == ["telemetry"]:
            figures, _ = _simulated(*self.runs[name])
            series = {
                f"Warehouse.stats.{statistic}": {"points": [[36000.0, value]]}
                for statistic, value in figures.items()
                if statistic != self.missing
            }
            return httpx.Response(200, json={"series": series})
        return httpx.Response(200, json=self._look(name))

    def _start(self, order: dict[str, Any]) -> httpx.Response:
        if not self.is_uploaded:
            return _missing(order["simulation"])
        self.starts.append(datetime.fromisoformat(order["logical_start_time"]))
        given = order["params"]
        assert set(given) == {_PACKERS, _ORDERS}
        run_id = f"run-{len(self.runs) + 1}"
        self.runs[run_id] = (given[_PACKERS], given[_ORDERS])
        return httpx.Response(201, json={"run_id": run_id, "status": "queued"})

    def _look(self, run_id: str) -> dict[str, Any]:
        """Let a run come further with each look, and write its rows at the end."""
        self.looks[run_id] = self.looks.get(run_id, 0) + 1
        if self.is_stuck:
            return {"run_id": run_id, "status": "queued", "error": None}
        if self.looks[run_id] == 1:
            return {"run_id": run_id, "status": "running", "error": None}
        if self.fails:
            return {"run_id": run_id, "status": "failed", "error": "the disk is full"}
        _, rows = _simulated(*self.runs[run_id])
        with self.opened() as db:
            db.connection.executemany(
                "INSERT INTO warehouse.steps VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(run_id, *row) for row in rows],
            )
        return {"run_id": run_id, "status": "finished", "error": None}


def _missing(name: str) -> httpx.Response:
    return httpx.Response(404, json={"detail": f"there is no simulation '{name}'"})
