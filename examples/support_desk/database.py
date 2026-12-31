"""The PostgreSQL database of the shop, which the agent and the page of the customer both open.

desflow writes the tables `orders` and `steps`. The other tables belong to the Support Desk.
"""

import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row

# The PostgreSQL that `odctl up desflow-lite` starts
ADDRESS = os.environ.get(
    "SUPPORT_DESK_DB", "postgresql://user:password@127.0.0.1:5432/odctl"
)
PROMISED_DAYS = 2
"""An order that takes longer is late."""
RETURN_DAYS = 30
"""How long after the order a customer can ask for money back."""
VOUCHERS = {"WELCOME10": 1000}
"""The cents behind each voucher code. A shop keeps them in a table."""

# --8<-- [start:tables]
_TABLES = """
CREATE TABLE IF NOT EXISTS support_desk.refunds (
    order_id TEXT PRIMARY KEY, cents INTEGER NOT NULL CHECK (cents > 0),
    reason TEXT NOT NULL, paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS support_desk.cancellations (
    order_id TEXT PRIMARY KEY, cancelled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS support_desk.swaps (
    order_id TEXT PRIMARY KEY, item TEXT NOT NULL, cents INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS support_desk.photos (
    order_id TEXT, number INTEGER, type TEXT NOT NULL, data BYTEA NOT NULL,
    PRIMARY KEY (order_id, number)
);
CREATE TABLE IF NOT EXISTS support_desk.reviews (
    order_id TEXT PRIMARY KEY, stars INTEGER NOT NULL, words TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS support_desk.credits (
    email TEXT, code TEXT, cents INTEGER NOT NULL, PRIMARY KEY (email, code)
);
CREATE TABLE IF NOT EXISTS support_desk.ratings (
    message_id TEXT PRIMARY KEY, run_id TEXT, username TEXT, rating TEXT, comment TEXT
);
CREATE TABLE IF NOT EXISTS support_desk.usage (
    username TEXT PRIMARY KEY, tokens INTEGER NOT NULL
);
"""
# --8<-- [end:tables]
# The newest second of the simulation is the present of the shop
_NOW = """(SELECT MAX(sim_ts) FROM (SELECT sim_ts FROM support_desk.orders
    UNION ALL SELECT sim_ts FROM support_desk.steps) AS every_record)"""
_ORDERS = f"""
SELECT o.event_id, o.customer, o.item, o.cents, o.timestamp AS ordered,
    ({_NOW} - o.sim_ts) / 86400 AS days,
    (SELECT s.timestamp FROM support_desk.steps s
        WHERE s.event_id = o.event_id AND s.status = 'packed') AS packed,
    (SELECT s.timestamp FROM support_desk.steps s
        WHERE s.event_id = o.event_id AND s.status = 'delivered') AS delivered,
    (SELECT COUNT(*) FROM support_desk.cancellations c
        WHERE c.order_id = o.event_id) AS cancelled,
    (SELECT r.cents FROM support_desk.refunds r
        WHERE r.order_id = o.event_id) AS refunded,
    (SELECT w.item FROM support_desk.swaps w
        WHERE w.order_id = o.event_id) AS swapped_for,
    (SELECT w.cents FROM support_desk.swaps w
        WHERE w.order_id = o.event_id) AS swapped_cents
FROM support_desk.orders o WHERE o.email = %s
"""


@contextmanager
def _opened() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """Open the database for one piece of work, which is written whole or not at all."""
    with psycopg.connect(ADDRESS, row_factory=dict_row, connect_timeout=3) as opened:
        yield opened


def _one(db: Any, query: str, values: Any = ()) -> dict[str, Any]:
    """Read the one row of a query that always has one."""
    row: dict[str, Any] = db.execute(query, values).fetchone()
    return row


def prepare() -> None:
    """
    Make the tables of the Support Desk that do not exist yet.

    Raises:
        SystemExit: PostgreSQL does not answer, or the shop has not run yet.
    """
    try:
        _make_tables()
    except psycopg.OperationalError as error:
        raise SystemExit(
            f"PostgreSQL does not answer. Start it: odctl up desflow-lite\n{error}"
        ) from error


def _lock(db: Any) -> None:
    """Let one program at a time make the tables, until its work is written."""
    db.execute("SELECT pg_advisory_xact_lock(1001)")


def _make_tables() -> None:
    with _opened() as db:
        # The agent and the page can start at the same moment, and one waits here
        _lock(db)
        query = "SELECT to_regclass('support_desk.orders') AS orders"
        if _one(db, query)["orders"] is None:
            raise SystemExit("There are no orders yet. Load them first: python load.py")
        db.execute(_TABLES)


def forget_changes() -> None:
    """
    Empty the tables of the Support Desk, such as the refunds.

    Raises:
        SystemExit: PostgreSQL does not answer.
    """
    try:
        with _opened() as db:
            _lock(db)
            db.execute("CREATE SCHEMA IF NOT EXISTS support_desk")
            db.execute(_TABLES)
            for name in re.findall(r"EXISTS (\S+)", _TABLES):
                db.execute(f"DELETE FROM {name}")
    except psycopg.OperationalError as error:
        raise SystemExit(
            f"PostgreSQL does not answer. Start it: odctl up desflow-lite\n{error}"
        ) from error


# --8<-- [start:orders]
def _read(row: dict[str, Any]) -> dict[str, Any]:
    """Turn a row into what the agent, the cards and the page read."""
    status = "being packed"
    if row["cancelled"]:
        status = "cancelled"
    elif row["delivered"]:
        status = "delivered"
    elif row["packed"]:
        status = "on its way"
    is_open = status in ("being packed", "on its way")
    # After a swap, the order costs what the new item costs
    cents = row["swapped_cents"] or row["cents"]
    return {
        "id": int(row["event_id"]),
        "customer": row["customer"],
        "item": row["item"],
        "price": cents / 100,
        "status": status,
        "is_late": is_open and row["days"] > PROMISED_DAYS,
        "ordered": _day(row["ordered"]),
        "packed": _day(row["packed"]),
        "delivered": _day(row["delivered"]),
        "days_since_order": round(float(row["days"]), 1),
        "refunded": (row["refunded"] or 0) / 100,
        "swapped_for": row["swapped_for"],
        "swap_costs": (cents - row["cents"]) / 100,
    }


def orders_of(email: str) -> list[dict[str, Any]]:
    """
    Read the orders of one customer.

    Args:
        email (str): The address that the customer has logged in with.

    Returns:
        list[dict[str, Any]]: The orders, the newest first.
    """
    with _opened() as db:
        rows = db.execute(_ORDERS + " ORDER BY o.sim_ts DESC", [email]).fetchall()
    return [_read(row) for row in rows]


def read_order(email: str, order_id: int) -> dict[str, Any]:
    """
    Read an order of one customer.

    Args:
        email (str): The address that the customer has logged in with.
        order_id (int): The number of the order.

    Returns:
        dict[str, Any]: The order.

    Raises:
        ValueError: This customer has no such order.
    """
    with _opened() as db:
        return _order(db, email, order_id)


def _order(db: Any, email: str, order_id: int) -> dict[str, Any]:
    query = _ORDERS + " AND o.event_id = %s"
    row = db.execute(query, [email, str(order_id)]).fetchone()
    if row is None:
        raise ValueError(f"This customer has no order {order_id}.")
    return _read(row)


# --8<-- [end:orders]


def item_of(order_id: int) -> str:
    """
    Read what was ordered.

    Args:
        order_id (int): The number of an order that the agent has checked.

    Returns:
        str: The name of the item.
    """
    query = "SELECT item FROM support_desk.orders WHERE event_id = %s"
    with _opened() as db:
        return str(_one(db, query, [str(order_id)])["item"])


def _day(timestamp: str | None) -> str | None:
    """Write a time of the simulation as a day, such as Mon 7 Dec."""
    if timestamp is None:
        return None
    day = datetime.fromisoformat(timestamp)
    return f"{day:%a} {day.day} {day:%b}"


def _locked(db: Any, email: str, order_id: int) -> dict[str, Any]:
    """Read an order that no other program can change before this work is written."""
    query = "SELECT 1 FROM support_desk.orders WHERE event_id = %s FOR UPDATE"
    db.execute(query, [str(order_id)])
    return _order(db, email, order_id)


# --8<-- [start:change]
def cancel_problem(order: dict[str, Any]) -> str:
    """
    Say why an order cannot be cancelled.

    Args:
        order (dict[str, Any]): The order.

    Returns:
        str: The reason, or an empty text when it can.
    """
    if order["status"] == "being packed":
        return ""
    return f"Order {order['id']} is {order['status']}, so it cannot be cancelled."


def cancel(email: str, order_id: int) -> dict[str, Any]:
    """
    Cancel an order that is not packed yet, and pay the price back.

    Args:
        email (str): The address that the customer has logged in with.
        order_id (int): The number of the order.

    Returns:
        dict[str, Any]: The order as it is now.

    Raises:
        ValueError: This customer has no such order, or it has left the shop.
    """
    with _opened() as db:
        order = _locked(db, email, order_id)
        if problem := cancel_problem(order):
            raise ValueError(problem)
        db.execute(
            "INSERT INTO support_desk.cancellations (order_id) VALUES (%s)",
            [str(order_id)],
        )
        _pay_back(db, order_id, order["price"], "Cancelled")
        return _order(db, email, order_id)


# --8<-- [end:change]


# --8<-- [start:refund]
SHARES = {"return": 1.0, "keep": 0.5}
"""What a customer gets back, who returns an item or keeps it."""


def refund_problem(order: dict[str, Any]) -> str:
    """
    Say why nothing can be paid back for an order.

    Args:
        order (dict[str, Any]): The order.

    Returns:
        str: The reason, or an empty text when it can.
    """
    if order["refunded"]:
        return f"${order['refunded']:.2f} of order {order['id']} is already paid back."
    if order["swapped_for"]:
        return f"Order {order['id']} is already swapped."
    if order["status"] != "delivered":
        return f"Order {order['id']} is {order['status']}, and not delivered."
    if order["days_since_order"] > RETURN_DAYS:
        return f"Order {order['id']} is older than {RETURN_DAYS} days."
    return ""


def refund(email: str, order_id: int, choice: str, reason: str) -> dict[str, Any]:
    """
    Pay back the price of an item that comes back, or a half of one that is kept.

    Args:
        email (str): The address that the customer has logged in with.
        order_id (int): The number of the order.
        choice (str): `return` or `keep`.
        reason (str): What is wrong with the item.

    Returns:
        dict[str, Any]: The order as it is now.

    Raises:
        ValueError: This customer has no such order, or nothing can be paid back.
    """
    with _opened() as db:
        order = _locked(db, email, order_id)
        if problem := refund_problem(order):
            raise ValueError(problem)
        _pay_back(db, order_id, order["price"] * SHARES[choice], reason)
        return _order(db, email, order_id)


# --8<-- [end:refund]


# --8<-- [start:swap]
def products() -> list[dict[str, Any]]:
    """
    List what the shop sells, by what its customers have ordered.

    Returns:
        list[dict[str, Any]]: The name and the price of each item.
    """
    query = "SELECT DISTINCT item, cents FROM support_desk.orders ORDER BY item"
    with _opened() as db:
        rows = db.execute(query).fetchall()
    return [{"item": row["item"], "price": row["cents"] / 100} for row in rows]


def find_product(name: str) -> dict[str, Any] | None:
    """
    Find an item of the shop by its name, in capital or small letters.

    Args:
        name (str): The name, as the customer or the model writes it.

    Returns:
        dict[str, Any] | None: The name and the price, or None when there is none.
    """
    wanted = name.strip().casefold()
    return next((p for p in products() if p["item"].casefold() == wanted), None)


def swap_problem(order: dict[str, Any], item: str) -> str:
    """
    Say why an order cannot be swapped for an item.

    Args:
        order (dict[str, Any]): The order.
        item (str): The name of the new item.

    Returns:
        str: The reason, or an empty text when it can.
    """
    if problem := refund_problem(order):
        return problem
    found = find_product(item)
    if found is None or found["item"] == order["item"]:
        return f"{item} is not one of the other items of the shop."
    return ""


def swap(email: str, order_id: int, item: str) -> dict[str, Any]:
    """
    Send another item in place of a delivered one.

    Args:
        email (str): The address that the customer has logged in with.
        order_id (int): The number of the order.
        item (str): The name of the new item.

    Returns:
        dict[str, Any]: The order as it is now.

    Raises:
        ValueError: This customer has no such order, or it cannot be swapped.
    """
    with _opened() as db:
        order = _locked(db, email, order_id)
        product = find_product(item)
        problem = swap_problem(order, item)
        if problem or product is None:
            raise ValueError(problem)
        db.execute(
            "INSERT INTO support_desk.swaps (order_id, item, cents) VALUES (%s, %s, %s)",
            [str(order_id), product["item"], round(product["price"] * 100)],
        )
        return _order(db, email, order_id)


# --8<-- [end:swap]


def _pay_back(db: Any, order_id: int, amount: float, reason: str) -> None:
    db.execute(
        "INSERT INTO support_desk.refunds (order_id, cents, reason) VALUES (%s, %s, %s)",
        [str(order_id), round(amount * 100), reason],
    )


def keep_photos(
    email: str, order_id: int, photos: list[tuple[str, bytes]]
) -> dict[str, Any]:
    """
    Keep the photos of a customer with an order, in place of earlier ones.

    Args:
        email (str): The address that the customer has logged in with.
        order_id (int): The number of the order.
        photos (list[tuple[str, bytes]]): The type of each, such as `image/png`, and its
            content.

    Returns:
        dict[str, Any]: The order.

    Raises:
        ValueError: This customer has no such order.
    """
    with _opened() as db:
        order = _locked(db, email, order_id)
        db.execute(
            "DELETE FROM support_desk.photos WHERE order_id = %s", [str(order_id)]
        )
        for number, (type_, data) in enumerate(photos):
            db.execute(
                "INSERT INTO support_desk.photos VALUES (%s, %s, %s, %s)",
                [str(order_id), number, type_, data],
            )
        return order


def read_photos(order_id: int) -> list[tuple[str, bytes]]:
    """
    Read the photos of an order.

    Args:
        order_id (int): The number of an order that the agent has checked.

    Returns:
        list[tuple[str, bytes]]: The type and the content of each.
    """
    query = (
        "SELECT type, data FROM support_desk.photos WHERE order_id = %s ORDER BY number"
    )
    with _opened() as db:
        rows = db.execute(query, [str(order_id)]).fetchall()
    return [(row["type"], bytes(row["data"])) for row in rows]


def review(email: str, order_id: int, stars: int, words: list[str]) -> None:
    """
    Keep what a customer thinks of a delivery, in place of an earlier review.

    Args:
        email (str): The address that the customer has logged in with.
        order_id (int): The number of the order.
        stars (int): From 1 to 5.
        words (list[str]): What stood out.
    """
    with _opened() as db:
        _locked(db, email, order_id)
        db.execute(
            "INSERT INTO support_desk.reviews VALUES (%s, %s, %s) ON CONFLICT (order_id) "
            "DO UPDATE SET stars = excluded.stars, words = excluded.words",
            [str(order_id), stars, ", ".join(words)],
        )


# --8<-- [start:voucher]
def redeem(email: str, code: str) -> float:
    """
    Add the value of a voucher to the credit of a customer. Each code counts once.

    Args:
        email (str): The address that the customer has logged in with.
        code (str): The code of the voucher.

    Returns:
        float: The dollars that the voucher is worth.

    Raises:
        ValueError: There is no such code, or the customer has used it.
    """
    code = code.strip().upper()
    if code not in VOUCHERS:
        raise ValueError("This code is not valid.")
    with _opened() as db:
        added = db.execute(
            "INSERT INTO support_desk.credits VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
            [email, code, VOUCHERS[code]],
        )
        if added.rowcount == 0:
            raise ValueError("This code is used already.")
    return VOUCHERS[code] / 100


# --8<-- [end:voucher]


def credit(email: str) -> float:
    """
    Read what a customer has left from vouchers.

    Args:
        email (str): The address that the customer has logged in with.

    Returns:
        float: The dollars.
    """
    query = "SELECT SUM(cents) AS cents FROM support_desk.credits WHERE email = %s"
    with _opened() as db:
        return int(_one(db, query, [email])["cents"] or 0) / 100


def rate(
    message_id: str, run_id: str | None, user: str, rating: str | None, comment: str
) -> None:
    """
    Keep what a customer thinks of an answer. A rating that is taken back goes.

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
