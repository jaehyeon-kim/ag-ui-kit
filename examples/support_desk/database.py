"""The PostgreSQL database of the Support Desk, which the agent and the chat both open.

desflow writes the tables `orders` and `steps`. The other tables belong to the desk.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row

# The PostgreSQL that `odctl up desflow-lite` starts
ADDRESS = os.environ.get(
    "SUPPORT_DESK_DB", "postgresql://user:password@127.0.0.1:5432/odctl"
)
PROMISED_DAYS = 2
"""An order that waits longer is late."""

# --8<-- [start:tables]
_TABLES = """
CREATE TABLE IF NOT EXISTS support_desk.refunds (
    order_id TEXT NOT NULL, cents INTEGER NOT NULL CHECK (cents > 0),
    reason TEXT NOT NULL, paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS support_desk.photos (
    order_id TEXT PRIMARY KEY, type TEXT NOT NULL, data BYTEA NOT NULL
);
CREATE TABLE IF NOT EXISTS support_desk.ratings (
    message_id TEXT PRIMARY KEY, run_id TEXT, username TEXT, rating TEXT, comment TEXT
);
CREATE TABLE IF NOT EXISTS support_desk.usage (
    username TEXT PRIMARY KEY, tokens INTEGER NOT NULL
);
"""
# --8<-- [end:tables]
# The newest second of the simulation is the present of the desk
_NOW = """(SELECT MAX(sim_ts) FROM (SELECT sim_ts FROM support_desk.orders
    UNION ALL SELECT sim_ts FROM support_desk.steps) AS every_record)"""
_ORDERS = f"""
SELECT o.event_id, o.customer, o.email, o.item, o.cents,
    ({_NOW} - o.sim_ts) / 86400 AS days,
    (SELECT s.status FROM support_desk.steps s
        WHERE s.event_id = o.event_id AND s.status IN ('packed', 'delivered', 'cancelled')
        ORDER BY s.sim_ts DESC LIMIT 1) AS step,
    (SELECT SUM(r.cents) FROM support_desk.refunds r
        WHERE r.order_id = o.event_id) AS refunded
FROM support_desk.orders o
"""


@contextmanager
def _opened() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """Open the database for one piece of work, which is written whole or not at all."""
    with psycopg.connect(ADDRESS, row_factory=dict_row) as connection:
        yield connection


def prepare() -> None:
    """Make the tables of the desk that do not exist yet."""
    with _opened() as db:
        db.execute("CREATE SCHEMA IF NOT EXISTS support_desk")
        for table in _TABLES.split(";\n"):
            if table.strip():
                db.execute(table)


def _read(row: dict[str, Any]) -> dict[str, Any]:
    """Turn a row into what the agent and the cards read."""
    status = row["step"] or "placed"
    days = round(float(row["days"]), 1)
    if status in ("placed", "packed") and days > PROMISED_DAYS:
        status = "late"
    return {
        "id": int(row["event_id"]),
        "customer": row["customer"],
        "email": row["email"],
        "item": row["item"],
        "price": row["cents"] / 100,
        "status": status,
        "days_since_order": days,
        "refunded": int(row["refunded"] or 0) / 100,
    }


# --8<-- [start:late]
def late_orders() -> list[dict[str, Any]]:
    """
    Read the late orders.

    Returns:
        list[dict[str, Any]]: The orders, the one that waits longest first.
    """
    with _opened() as db:
        rows = db.execute(_ORDERS + " ORDER BY o.sim_ts").fetchall()
    return [order for order in map(_read, rows) if order["status"] == "late"]


# --8<-- [end:late]


def orders_of(name: str) -> list[dict[str, Any]]:
    """
    Read the orders of a customer.

    Args:
        name (str): The name, or a part of it.

    Returns:
        list[dict[str, Any]]: The orders, the newest first.
    """
    query = _ORDERS + " WHERE LOWER(o.customer) LIKE %s ORDER BY o.sim_ts DESC"
    with _opened() as db:
        return [_read(row) for row in db.execute(query, [f"%{name.lower()}%"])]


def read_order(order_id: int) -> dict[str, Any] | None:
    """
    Read one order.

    Args:
        order_id (int): The number of the order.

    Returns:
        dict[str, Any] | None: The order, or None when there is none.
    """
    with _opened() as db:
        return _order(db, order_id)


def _order(db: Any, order_id: int) -> dict[str, Any] | None:
    row = db.execute(_ORDERS + " WHERE o.event_id = %s", [str(order_id)]).fetchone()
    return _read(row) if row else None


def _locked(db: Any, order_id: int) -> dict[str, Any]:
    """Read an order that no other program can change before this work is written."""
    query = "SELECT 1 FROM support_desk.orders WHERE event_id = %s FOR UPDATE"
    db.execute(query, [str(order_id)])
    order = _order(db, order_id)
    if order is None:
        raise ValueError(f"There is no order {order_id}.")
    return order


def cancel(order_id: int) -> dict[str, Any]:
    """
    Cancel an order that has not been delivered.

    Args:
        order_id (int): The number of the order.

    Returns:
        dict[str, Any]: The order as it is now.

    Raises:
        ValueError: There is no such order, or it cannot be cancelled any more.
    """
    with _opened() as db:
        order = _locked(db, order_id)
        if order["status"] in ("delivered", "cancelled"):
            raise ValueError(f"Order {order_id} is {order['status']}.")
        db.execute(
            "INSERT INTO support_desk.steps (event_id, status, sim_ts) "
            f"VALUES (%s, 'cancelled', {_NOW} + 1)",
            [str(order_id)],
        )
        return order | {"status": "cancelled"}


# --8<-- [start:refund]
def refund(order_id: int, amount: float, reason: str) -> dict[str, Any]:
    """
    Pay back a part of the price or all of it.

    Args:
        order_id (int): The number of the order.
        amount (float): The amount in euros.
        reason (str): Why the customer gets it.

    Returns:
        dict[str, Any]: The order as it is now.

    Raises:
        ValueError: There is no such order, or less than the amount is left.
    """
    with _opened() as db:
        order = _locked(db, order_id)
        if problem := refund_problem(order, amount):
            raise ValueError(problem)
        db.execute(
            "INSERT INTO support_desk.refunds (order_id, cents, reason) "
            "VALUES (%s, %s, %s)",
            [str(order_id), round(amount * 100), reason],
        )
        return order | {"refunded": round(order["refunded"] + amount, 2)}


def refund_problem(order: dict[str, Any] | None, amount: float) -> str:
    """
    Say why an amount cannot be paid back.

    Args:
        order (dict[str, Any] | None): The order, or None when there is none.
        amount (float): The amount in euros.

    Returns:
        str: The reason, or an empty text when it can.
    """
    if order is None:
        return "There is no such order."
    left = round((order["price"] - order["refunded"]) * 100)
    if left == 0:
        return "The whole price is paid back."
    if not 1 <= round(amount * 100) <= left:
        return f"The refund has to be from 0.01 to {left / 100:.2f} €."
    return ""


# --8<-- [end:refund]


def keep_photo(order_id: int, type_: str, data: bytes) -> dict[str, Any]:
    """
    Keep the photo of a customer with an order, in place of an earlier one.

    Args:
        order_id (int): The number of the order.
        type_ (str): The type of the picture, such as `image/png`.
        data (bytes): The content of the file.

    Returns:
        dict[str, Any]: The order.

    Raises:
        ValueError: There is no such order.
    """
    with _opened() as db:
        order = _locked(db, order_id)
        db.execute(
            "INSERT INTO support_desk.photos VALUES (%s, %s, %s) ON CONFLICT (order_id) "
            "DO UPDATE SET type = excluded.type, data = excluded.data",
            [str(order_id), type_, data],
        )
        return order


def read_photo(order_id: int) -> tuple[str, bytes] | None:
    """
    Read the photo of an order.

    Args:
        order_id (int): The number of the order.

    Returns:
        tuple[str, bytes] | None: The type and the content, or None without a photo.
    """
    query = "SELECT type, data FROM support_desk.photos WHERE order_id = %s"
    with _opened() as db:
        found = db.execute(query, [str(order_id)]).fetchone()
        return (found["type"], bytes(found["data"])) if found else None


def rate(
    message_id: str, run_id: str | None, user: str, rating: str | None, comment: str
) -> None:
    """
    Keep what a user thinks of an answer. A rating that is taken back goes.

    Args:
        message_id (str): The id of the answer.
        run_id (str | None): The run that wrote it.
        user (str): The name of the user.
        rating (str | None): `up`, `down` or None.
        comment (str): What was wrong, or an empty text.
    """
    with _opened() as db:
        db.execute(
            "DELETE FROM support_desk.ratings WHERE message_id = %s", [message_id]
        )
        if rating is not None:
            db.execute(
                "INSERT INTO support_desk.ratings VALUES (%s, %s, %s, %s, %s)",
                [message_id, run_id, user, rating, comment],
            )


def count_tokens(user: str, tokens: int) -> None:
    """
    Add the tokens of a run to those of its user.

    Args:
        user (str): The name of the user.
        tokens (int): The tokens of the run.
    """
    with _opened() as db:
        db.execute(
            "INSERT INTO support_desk.usage VALUES (%s, %s) ON CONFLICT (username) "
            "DO UPDATE SET tokens = usage.tokens + excluded.tokens",
            [user, tokens],
        )
