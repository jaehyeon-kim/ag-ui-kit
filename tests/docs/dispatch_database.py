"""Puts SQLite in the place of PostgreSQL, so that Delivery Dispatch runs without a server.

The SQL of the example keeps to what both understand. The routes come from the run of
desflow that fills the real database.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any

import yaml
from docs_helpers import REPO, example_app
from example_data import records

MODEL = REPO / "examples" / "delivery_dispatch" / "dispatch.yaml"
NOW = datetime(2026, 12, 3, 12)
"""The moment at which the routes of a test are loaded, on a Thursday."""
_KEYS = {"event_id": "key", "sim_ts": "sim_ts", "timestamp": "timestamp"}
_TASKS = {
    "plan": "stops",
    "delivered": "deliveries",
    "report_breakdown": "breakdowns",
    "past_delivery": "past_deliveries",
}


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
        if query.startswith(("SELECT pg_advisory", "CREATE SCHEMA")):
            query = "SELECT 1 AS done"
        return self.connection.execute(query.replace("%s", "?"), values)


def _by_name(cursor: sqlite3.Cursor, row: tuple[Any, ...]) -> dict[str, Any]:
    names = [column[0] for column in cursor.description]
    return dict(zip(names, row, strict=True))


@cache
def _tables() -> dict[str, dict[str, str]]:
    """Read the columns of each table from the sinks of the model."""
    model = yaml.safe_load(MODEL.read_text(encoding="utf-8"))
    return {
        name.partition(".")[2]: table["columns"]
        for sink in model["egress"]
        for name, table in sink["config"]["tables"].items()
    }


def filled(file: Path, now: datetime = NOW) -> Any:
    """
    Make a database with the stops and the deliveries of the simulated days.

    Args:
        file (Path): The new file.
        now (datetime): The moment at which `load.py` of the example runs.

    Returns:
        Any: What takes the place of `_opened` in `database.py` of the example.
    """

    @contextmanager
    def opened() -> Iterator[Connection]:
        with closing(sqlite3.connect(file)) as connection:
            connection.row_factory = _by_name
            name = str(file.with_suffix(".dispatch"))
            connection.execute("ATTACH DATABASE ? AS dispatch", [name])
            with connection:
                yield Connection(connection)

    write(opened, example_app("delivery_dispatch").load.start_of(now))
    return opened


def write(opened: Any, start: datetime) -> None:
    """
    Write the rows of a run, in place of those of an earlier one.

    Args:
        opened (Any): Opens the database.
        start (datetime): The moment at which the simulation begins.
    """
    with opened() as db:
        for table, columns in _tables().items():
            db.execute(f"DROP TABLE IF EXISTS dispatch.{table}")
            db.execute(f"CREATE TABLE dispatch.{table} ({', '.join(columns)})")
        for record in records(MODEL, start):
            table = _TASKS.get(record.get("task", ""), "")
            value = record.get("value")
            if not table or not isinstance(value, dict):
                continue
            known = {name: record.get(key) for name, key in _KEYS.items()} | value
            row = [known.get(name) for name in _tables()[table]]
            marks = ", ".join(["%s"] * len(row))
            db.execute(f"INSERT INTO dispatch.{table} VALUES ({marks})", row)
