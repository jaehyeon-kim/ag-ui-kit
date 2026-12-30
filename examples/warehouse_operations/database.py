"""The PostgreSQL database to which each simulated day writes its steps.

All runs share the table `warehouse.steps`, and its column `run` holds the id of the run.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row
from pydantic import BaseModel

# The PostgreSQL that `odctl up desflow-lite` starts
ADDRESS = os.environ.get(
    "WAREHOUSE_DB", "postgresql://user:password@127.0.0.1:5432/odctl"
)
STEPS = {"pick": "pickers", "pack": "packers", "load": "loaders"}
"""The steps of an order, each with the people who do it."""
OPENS_AT = 8
"""The hour at which the simulated day starts."""


class Hour(BaseModel):
    """One hour of the day."""

    start: str
    orders: int
    waits: dict[str, float | None]  # mean minutes by step, None when nothing came


class Part(BaseModel):
    """One part of the time that an order takes."""

    name: str
    minutes: float


class Size(BaseModel):
    """One order, by its items and how long it waited in all."""

    items: int
    wait: float


@contextmanager
def _opened() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """Open the database for one piece of work."""
    with psycopg.connect(
        ADDRESS, row_factory=dict_row, connect_timeout=3
    ) as connection:
        yield connection


def prepare() -> None:
    """
    Check that PostgreSQL answers, before the agent or the page starts.

    Raises:
        SystemExit: It does not.
    """
    try:
        with _opened() as db:
            db.execute("SELECT 1")
    except psycopg.OperationalError as error:
        raise SystemExit(
            f"PostgreSQL does not answer. Start it: odctl up desflow-lite\n{error}"
        ) from error


def forget_days() -> None:
    """
    Remove every simulated day.

    Raises:
        SystemExit: PostgreSQL does not answer.
    """
    prepare()
    with _opened() as db:
        query = "SELECT to_regclass('warehouse.steps') AS steps"
        row = db.execute(query).fetchone()
        if row and row["steps"]:
            db.execute("DELETE FROM warehouse.steps")


# --8<-- [start:hours]
def clock(seconds: float) -> str:
    """
    Name a time of the simulated day, which can end after midnight.

    Args:
        seconds (float): The time since the warehouse opened.

    Returns:
        str: The time, such as "18:14" or "03:44, next day".
    """
    hours, minutes = divmod(OPENS_AT * 60 + int(seconds // 60), 60)
    days, hour = divmod(hours, 24)
    later = {0: "", 1: ", next day"}.get(days, f", day {days + 1}")
    return f"{hour:02}:{minutes:02}{later}"


def hours(run_id: str) -> list[Hour]:
    """
    Count the orders of each hour, and how long they waited at each step.

    Args:
        run_id (str): The run.

    Returns:
        list[Hour]: The hours, from the first to the last one with an order.
    """
    query = """
SELECT CAST(FLOOR(ready / 3600) AS INTEGER) AS hour, task, COUNT(*) AS orders,
    AVG(waited) / 60 AS wait
FROM warehouse.steps WHERE run = %s GROUP BY 1, 2
"""
    with _opened() as db:
        rows = db.execute(query, [run_id]).fetchall()
    found = {(row["hour"], row["task"]): row for row in rows}
    last = max((hour for hour, _ in found), default=-1)
    return [
        Hour(
            start=clock(hour * 3600),
            orders=found.get((hour, "pick"), {}).get("orders", 0),
            waits={step: found.get((hour, step), {}).get("wait") for step in STEPS},
        )
        for hour in range(last + 1)
    ]


# --8<-- [end:hours]


def parts(run_id: str) -> list[Part]:
    """
    Divide the mean time of an order into waits and work.

    Args:
        run_id (str): The run.

    Returns:
        list[Part]: The wait and the work of each step, in minutes.
    """
    query = """
SELECT task, AVG(waited) / 60 AS wait, AVG(worked) / 60 AS work
FROM warehouse.steps WHERE run = %s GROUP BY task
"""
    names = {"pick": "Picking", "pack": "Packing", "load": "Loading"}
    with _opened() as db:
        rows = {row["task"]: row for row in db.execute(query, [run_id]).fetchall()}
    return [
        part
        for step, people in STEPS.items()
        if step in rows
        for part in (
            Part(name=f"Wait for {people}", minutes=rows[step]["wait"]),
            Part(name=names[step], minutes=rows[step]["work"]),
        )
    ]


def sizes(run_id: str) -> list[Size]:
    """
    List the orders by their size and their wait.

    Args:
        run_id (str): The run.

    Returns:
        list[Size]: One entry for each order.
    """
    query = """
SELECT MAX(items) AS items, SUM(waited) / 60 AS wait
FROM warehouse.steps WHERE run = %s GROUP BY event_id
"""
    with _opened() as db:
        rows = db.execute(query, [run_id]).fetchall()
    return [Size(items=row["items"], wait=round(row["wait"], 1)) for row in rows]


def last_out(run_id: str) -> str:
    """
    Find when the last order left the warehouse.

    Args:
        run_id (str): The run.

    Returns:
        str: The time, or an empty text for a day without orders.
    """
    query = """
SELECT MAX(ready + waited + worked) AS ended FROM warehouse.steps WHERE run = %s
"""
    with _opened() as db:
        row = db.execute(query, [run_id]).fetchone()
    if row is None or row["ended"] is None:
        return ""
    return clock(row["ended"])
