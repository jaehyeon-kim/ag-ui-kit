"""Puts SQLite in the place of PostgreSQL, so that the Support Desk runs without a server.

The SQL of the example keeps to what both understand. The orders come from the run of
desflow that fills the real database.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from docs_helpers import REPO, example_app
from example_data import records

SHOP = REPO / "examples" / "support_desk" / "shop.yaml"
NOW = datetime(2026, 12, 10, 12)
"""The moment at which the orders of a test are loaded."""
_TABLES = """
DROP TABLE IF EXISTS support_desk.orders;
DROP TABLE IF EXISTS support_desk.steps;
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
        if query.startswith(
            ("SELECT pg_advisory", "SELECT to_regclass", "CREATE SCHEMA")
        ):
            query = "SELECT 1 AS orders"
        # SQLite takes one statement at a time
        first, _, rest = query.partition(";\n")
        if rest.strip():
            self.execute(first)
            return self.execute(rest)
        query = query.replace(" FOR UPDATE", "").replace("%s", "?")
        return self.connection.execute(query, values)


def _by_name(cursor: sqlite3.Cursor, row: tuple[Any, ...]) -> dict[str, Any]:
    names = [column[0] for column in cursor.description]
    return dict(zip(names, row, strict=True))


def filled(file: Path, now: datetime = NOW) -> Any:
    """
    Make a database with the orders and the steps of the shop.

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
            connection.execute(
                "ATTACH DATABASE ? AS support_desk", [str(file.with_suffix(".desk"))]
            )
            with connection:
                yield Connection(connection)

    write(opened, example_app("support_desk").load.start_of(now))
    return opened


def write(opened: Any, start: datetime) -> None:
    """
    Write the rows of a run, in place of those of an earlier one.

    Args:
        opened (Any): Opens the database.
        start (datetime): The moment at which the simulation begins.
    """
    with opened() as db:
        db.execute(_TABLES)
        for record in records(SHOP, start):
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
