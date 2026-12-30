"""Puts SQLite in the place of PostgreSQL, so that the Support Desk runs without a server.

The SQL of the example keeps to what both understand. The orders come from the run of
desflow that fills the real database.
"""

import json
import os
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from contextlib import closing, contextmanager
from functools import cache
from pathlib import Path
from typing import Any

from docs_helpers import REPO

SHOP = REPO / "examples" / "support_desk" / "shop.yaml"
_TABLES = """
CREATE TABLE support_desk.orders (event_id TEXT PRIMARY KEY, sim_ts REAL,
    timestamp TEXT, customer TEXT, email TEXT, item TEXT, cents INTEGER);
CREATE TABLE support_desk.steps (event_id TEXT, status TEXT, sim_ts REAL,
    timestamp TEXT, PRIMARY KEY (event_id, status));
"""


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
        if query.startswith(("SELECT pg_advisory", "SELECT to_regclass")):
            query = "SELECT 1 AS orders"
        query = query.replace(" FOR UPDATE", "").replace("%s", "?")
        return self.connection.execute(query, values)


def _by_name(cursor: sqlite3.Cursor, row: tuple[Any, ...]) -> dict[str, Any]:
    names = [column[0] for column in cursor.description]
    return dict(zip(names, row, strict=True))


@cache
def _records() -> list[dict[str, Any]]:
    """Run the shop of the example, and keep what desflow would send to PostgreSQL."""
    command = Path(sys.executable).with_name("desflow")
    done = subprocess.run(
        [str(command), "run", str(SHOP), "--stdout", "--log-level", "error"],
        env=os.environ | {"POSTGRES_DSN": "postgresql://unused"},
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return [json.loads(line) for line in done.stdout.splitlines() if line[:1] == "{"]


def filled(file: Path) -> Any:
    """
    Make a database with the orders and the steps of the shop.

    Args:
        file (Path): The new file.

    Returns:
        Any: What takes the place of `_opened` in `database.py` of the example.
    """

    @contextmanager
    def opened() -> Iterator[Connection]:
        with closing(sqlite3.connect(file)) as connection:
            connection.row_factory = _by_name
            connection.execute(
                "ATTACH DATABASE ? AS support_desk", [str(file.with_suffix(".desk"))]
            )
            with connection:
                yield Connection(connection)

    with opened() as db:
        for table in _TABLES.split(";\n"):
            db.execute(table)
        for record in _records():
            row = [record.get("key"), record["sim_ts"], record["timestamp"]]
            value = record["value"]
            if record.get("task") == "place":
                row += [value[name] for name in ("customer", "email", "item", "cents")]
                db.execute(
                    "INSERT INTO support_desk.orders VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    row,
                )
            elif record.get("task") in ("pack", "deliver"):
                db.execute(
                    "INSERT OR IGNORE INTO support_desk.steps "
                    "(event_id, sim_ts, timestamp, status) VALUES (%s, %s, %s, %s)",
                    [*row, value["status"]],
                )
    return opened
