"""The PostgreSQL database of the vans, which the agent and the page of the dispatcher both open.

desflow writes the tables `stops`, `deliveries`, `breakdowns` and `past_deliveries`. The table
`changes` belongs to the dispatcher. To take back every change: python database.py
"""

import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Any

import psycopg
from psycopg.rows import dict_row

from routes import START, YARD, clock, minutes_of, plan, position, route

# The PostgreSQL that `odctl up desflow-lite` starts
ADDRESS = os.environ.get(
    "DISPATCH_DB", "postgresql://user:password@127.0.0.1:5432/odctl"
)
OPENING, CLOSING = "08:00", "18:00"
"""Between these times a customer can get a parcel."""
DAYS_AHEAD = 14
"""So many days after today a customer can still choose."""
_NO_NAMES = {
    "the",
    "delivery",
    "deliveries",
    "stop",
    "parcel",
    "for",
    "and",
    "customer",
}


class NoRoutes(Exception):
    """The simulation has not written the routes yet."""


@contextmanager
def _opened() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """Open the database for one piece of work, which is written whole or not at all."""
    with psycopg.connect(ADDRESS, row_factory=dict_row, connect_timeout=3) as opened:
        yield opened


# --8<-- [start:prepare]
_CHANGES = """
CREATE TABLE IF NOT EXISTS dispatch.changes (
    stop TEXT PRIMARY KEY, van INTEGER, day TEXT, due TEXT, note TEXT
)
"""


def prepare() -> None:
    """
    Make the table of the dispatcher, if the other program has not made it yet.

    Raises:
        SystemExit: PostgreSQL does not answer.
    """
    try:
        with _opened() as db:
            # The agent and the page can start at the same moment, and one waits here
            _lock(db)
            db.execute("CREATE SCHEMA IF NOT EXISTS dispatch")
            db.execute(_CHANGES)
    except psycopg.OperationalError as error:
        raise SystemExit(
            f"PostgreSQL does not answer. Start it: odctl up desflow-lite\n{error}"
        ) from error


def _lock(db: Any) -> None:
    """Let one program at a time change the routes, until its work is written."""
    db.execute("SELECT pg_advisory_xact_lock(1002)")


# --8<-- [end:prepare]


def forget_changes() -> None:
    """
    Take back every change of the dispatcher.

    Raises:
        SystemExit: PostgreSQL does not answer.
    """
    prepare()
    with _opened() as db:
        db.execute("DELETE FROM dispatch.changes")


_STOPS = """
SELECT s.event_id AS id, s.customer, s.street, s.lat, s.lon, s.video,
    COALESCE(c.van, s.van) AS van, COALESCE(c.due, s.due) AS due, c.day AS day,
    COALESCE(c.note, s.note) AS note, d.timestamp AS delivered, d.left_at, d.message, d.words
FROM dispatch.stops s
LEFT JOIN dispatch.deliveries d ON d.event_id = s.event_id
LEFT JOIN dispatch.changes c ON c.stop = s.event_id
ORDER BY s.event_id
"""
_DRIVERS = """
SELECT van, driver, COUNT(*) AS parcels,
    SUM(CASE WHEN minutes_late = 0 THEN 1 ELSE 0 END) AS on_time,
    SUM(first_try) AS first_try, SUM(photo) AS photos, SUM(stars) AS stars
FROM dispatch.past_deliveries GROUP BY van, driver ORDER BY van
"""


# --8<-- [start:day]
def _day(db: Any) -> dict[str, Any]:
    """Read the routes as they are now, with every time in minutes after midnight."""
    stops = _rows(db, _STOPS)
    drivers = _rows(db, _DRIVERS)
    broken = _rows(db, "SELECT * FROM dispatch.breakdowns")
    times = [stop["delivered"] for stop in stops if stop["delivered"]]
    if not times:
        raise NoRoutes("There are no routes. Wait for the end of the simulation.")
    # The newest delivery of the simulation is the present
    present = _minutes(max(times)) or 0
    for stop in stops:
        stop["due"] = minutes_of(stop["due"])
        stop["delivered"] = _minutes(stop["delivered"])
        stop["expected"] = None
        # A delivery of another day waits in the depot
        stop["is_open"] = stop["delivered"] is None and stop["day"] is None
    vans = [_van(driver, stops, broken, present) for driver in drivers]
    today = datetime.fromisoformat(max(times)).date()
    return {"now": present, "date": today, "vans": vans, "stops": stops}


def _rows(db: Any, query: str) -> list[dict[str, Any]]:
    try:
        rows: list[dict[str, Any]] = db.execute(query).fetchall()
    except psycopg.errors.UndefinedTable as error:
        if "dispatch.changes" in str(error):
            text = "The table of the changes is missing. Start the agent again."
            raise NoRoutes(text) from error
        raise NoRoutes("There are no routes. Load them: python load.py") from error
    return rows


def _van(
    driver: dict[str, Any],
    stops: list[dict[str, Any]],
    broken: list[dict[str, Any]],
    now: int,
) -> dict[str, Any]:
    """Put a van together with its stops, and expect a time for each one that is open."""
    number = driver["van"]
    done = [s for s in stops if s["van"] == number and s["delivered"] is not None]
    last = max(done, key=lambda stop: stop["delivered"], default=None)
    van = {
        "van": number,
        "driver": driver["driver"],
        "lat": last["lat"] if last else YARD[0],
        "lon": last["lon"] if last else YARD[1],
        "last_stop": f"{last['customer']}, {last['street']}" if last else "the yard",
        "since": last["delivered"] if last else START,
        "breakdown": next((b for b in broken if b["van"] == number), None),
        "stops": [s for s in stops if s["van"] == number and s["is_open"]],
        "done": len(done),
    }
    if van["breakdown"] is None:
        ordered = route(van, van["stops"], now)
        van["stops"] = [stop for stop, _ in ordered]
        for stop, time in ordered:
            stop["expected"] = time
    return van


# --8<-- [end:day]


def _today() -> dict[str, Any]:
    with _opened() as db:
        return _day(db)


def _minutes(timestamp: str | None) -> int | None:
    if timestamp is None:
        return None
    time = datetime.fromisoformat(timestamp)
    return time.hour * 60 + time.minute


def _written(stop: dict[str, Any]) -> dict[str, Any]:
    """Turn a stop into what the agent, the cards and the page read."""
    delivered, expected = stop["delivered"], stop["expected"]
    end = expected if delivered is None else delivered
    late = 0 if end is None else max(0, end - stop["due"])
    if delivered is not None:
        status = "delivered late" if late else "delivered"
    elif stop["day"] is not None:
        status = "another day"
    elif expected is None:
        status = "no van"
    else:
        status = "late" if late else "on time"
    kept = ("id", "customer", "street", "van", "lat", "lon", "day", "left_at")
    return {key: stop[key] for key in (*kept, "message", "words", "note", "video")} | {
        "due": clock(stop["due"]),
        "delivered": None if delivered is None else clock(delivered),
        "expected": None if expected is None else clock(expected),
        "minutes_late": late,
        "status": status,
    }


def read_day() -> dict[str, Any]:
    """
    Read what the page of the dispatcher shows.

    Returns:
        dict[str, Any]: The present as `now` and `date`, the `vans` and the `stops`.

    Raises:
        NoRoutes: The simulation has not run.
    """
    today = _today()
    stops = [_written(stop) for stop in today["stops"]]
    vans = []
    for van in today["vans"]:
        mine = [s for s in stops if s["van"] == van["van"] and s["day"] is None]
        broken = van["breakdown"]
        vans.append(
            {
                "van": van["van"],
                "driver": van["driver"],
                "last_stop": van["last_stop"],
                "place": position(van, van["stops"], today["now"]),
                "done": van["done"],
                "stops": len(mine),
                "late": sum(stop["status"] == "late" for stop in mine),
                "next": van["stops"][0]["customer"]
                if van["stops"] and not broken
                else None,
                "breakdown": None
                if broken is None
                else {
                    "time": clock(_minutes(broken["timestamp"]) or 0),
                    "reason": broken["reason"],
                },
            }
        )
    return {
        "now": clock(today["now"]),
        "date": today["date"].isoformat(),
        "vans": vans,
        "stops": stops,
    }


def read_van(number: int) -> dict[str, Any]:
    """
    Read one van with the stops of its day.

    Args:
        number (int): The number of the van.

    Returns:
        dict[str, Any]: The van, with `route`, its stops in the order of the day.

    Raises:
        ValueError: There is no such van.
    """
    day = read_day()
    for van in day["vans"]:
        if van["van"] == number:
            stops = [s for s in day["stops"] if s["van"] == number and not s["day"]]
            stops.sort(
                key=lambda s: (s["delivered"] or "99", s["expected"] or s["due"])
            )
            return van | {"now": day["now"], "route": stops}
    raise ValueError(f"There is no van {number}. The vans are 1 to {len(day['vans'])}.")


# --8<-- [start:find]
def find_stop(name: str) -> dict[str, Any]:
    """
    Find a stop by what the dispatcher calls its customer, such as `bakery`.

    Args:
        name (str): A part of the customer's name.

    Returns:
        dict[str, Any]: The stop.

    Raises:
        ValueError: No customer has this name, or more than one.
    """
    return _written(_found(_today()["stops"], name))


def _found(stops: list[dict[str, Any]], name: str) -> dict[str, Any]:
    words = _words(name) - _NO_NAMES
    # Every word has to fit, because Nora Miller is not Rosa Miller
    found = [stop for stop in stops if words and words <= _words(stop["customer"])]
    if not found:
        raise ValueError(f"No customer of today is called {name}.")
    if len(found) > 1:
        names = ", ".join(stop["customer"] for stop in found)
        raise ValueError(f"More than one customer fits {name}: {names}.")
    return found[0]


def _words(text: str) -> set[str]:
    # Without the s of "the bakery's"
    return set(re.findall(r"\w{2,}", text.lower()))


# --8<-- [end:find]


# --8<-- [start:move_stops]
def propose(number: int, to_van: int | None = None) -> dict[str, Any]:
    """
    Work out who takes the open stops of a van. Nothing changes.

    Args:
        number (int): The van that gives its stops away.
        to_van (int | None): The van that takes all of them, or None for a plan.

    Returns:
        dict[str, Any]: The `moves`, each with the van and the time that is expected.

    Raises:
        ValueError: A van does not exist or does not drive, or no stop is open.
    """
    return _proposal(_today(), number, to_van)


def move_stops(
    number: int, to_van: int | None, approved: dict[str, int]
) -> dict[str, Any] | None:
    """
    Give the open stops of a van to the vans that the dispatcher has approved.

    Args:
        number (int): The van that gives its stops away.
        to_van (int | None): The van that takes all of them, or None for a plan.
        approved (dict[str, int]): The van for the id of each stop.

    Returns:
        dict[str, Any] | None: The proposal, which is now the plan. None when the routes
            have changed since the approval, and then nothing moves.

    Raises:
        ValueError: A van does not exist or does not drive, or no stop is open.
    """
    with _opened() as db:
        _lock(db)
        proposal = _proposal(_day(db), number, to_van)
        if van_of_each(proposal) != approved:
            return None
        for move in proposal["moves"]:
            db.execute(
                "INSERT INTO dispatch.changes (stop, van) VALUES (%s, %s) "
                "ON CONFLICT (stop) DO UPDATE SET van = excluded.van",
                [move["id"], move["to_van"]],
            )
    return proposal


def van_of_each(proposal: dict[str, Any]) -> dict[str, int]:
    """
    Say which van takes which stop.

    Args:
        proposal (dict[str, Any]): What `propose` returns.

    Returns:
        dict[str, int]: The van for the id of each stop.
    """
    return {move["id"]: move["to_van"] for move in proposal["moves"]}


# --8<-- [end:move_stops]


def _proposal(today: dict[str, Any], number: int, to_van: int | None) -> dict[str, Any]:
    vans = {van["van"]: van for van in today["vans"]}
    for asked in (number, to_van):
        if asked is not None and asked not in vans:
            raise ValueError(f"There is no van {asked}. The vans are 1 to {len(vans)}.")
    stops = vans[number]["stops"]
    if not stops:
        raise ValueError(f"Van {number} has no open stops.")
    driving = [v for v in vans.values() if v["van"] != number and not v["breakdown"]]
    if to_van is None:
        chosen = plan(driving, stops, today["now"])
    elif any(van["van"] == to_van for van in driving):
        chosen = {stop["id"]: to_van for stop in stops}
    else:
        raise ValueError(f"Van {to_van} cannot take the stops of van {number}.")

    times: dict[str, int] = {}
    for van in driving:
        taken = [stop for stop in stops if chosen[stop["id"]] == van["van"]]
        ordered = route(van, [*van["stops"], *taken], today["now"])
        times |= {stop["id"]: time for stop, time in ordered}
    broken = vans[number]["breakdown"]
    return {
        "van": number,
        "driver": vans[number]["driver"],
        "reason": broken["reason"] if broken else None,
        "can_take": [{"van": v["van"], "driver": v["driver"]} for v in driving],
        "moves": [
            {
                "id": stop["id"],
                "customer": stop["customer"],
                "to_van": chosen[stop["id"]],
                "driver": vans[chosen[stop["id"]]]["driver"],
                "due": clock(stop["due"]),
                "expected": clock(times[stop["id"]]),
            }
            for stop in stops
        ],
    }


# --8<-- [start:move_delivery]
def move_delivery(
    name: str, day: str, time: str, note: str | None = None
) -> dict[str, Any]:
    """
    Promise a customer another day or another time.

    Args:
        name (str): A part of the customer's name.
        day (str): The new day, such as 2026-12-04.
        time (str): The new time, such as 14:30.
        note (str | None): What the driver has to know, or None for the note as it is.

    Returns:
        dict[str, Any]: The stop as it is now.

    Raises:
        ValueError: There is no such stop, it is delivered, or the time is not possible.
    """
    with _opened() as db:
        _lock(db)
        today = _day(db)
        stop = _found(today["stops"], name)
        if problem := _move_problem(stop, today, day, time):
            raise ValueError(problem)
        other_day = None if day == today["date"].isoformat() else day
        db.execute(
            "INSERT INTO dispatch.changes (stop, day, due, note) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (stop) DO UPDATE SET day = excluded.day, due = excluded.due, "
            "note = COALESCE(excluded.note, changes.note)",
            [stop["id"], other_day, clock(minutes_of(time)), note],
        )
        return _written(_found(_day(db)["stops"], name))


def _move_problem(
    stop: dict[str, Any], today: dict[str, Any], day: str, time: str
) -> str:
    """Say why a delivery cannot be moved, or nothing when it can."""
    if stop["delivered"] is not None:
        return f"{stop['customer']} got the parcel at {clock(stop['delivered'])}."
    try:
        chosen, minutes = date.fromisoformat(day), minutes_of(time)
    except ValueError:
        return "Write the day as 2026-12-04 and the time as 14:30."
    if not minutes_of(OPENING) <= minutes <= minutes_of(CLOSING):
        return f"The vans drive from {OPENING} to {CLOSING}."
    if not today["date"] <= chosen <= today["date"] + timedelta(days=DAYS_AHEAD):
        return f"The day has to be one of the next {DAYS_AHEAD} days."
    if chosen == today["date"] and minutes <= today["now"]:
        return f"It is {clock(today['now'])} already."
    return ""


# --8<-- [end:move_delivery]


# --8<-- [start:figures]
def drivers_of_three_days() -> list[dict[str, Any]]:
    """
    Compare the drivers in the three days before today.

    Returns:
        list[dict[str, Any]]: One record for each driver, with shares in percent.
    """
    with _opened() as db:
        rows = _rows(db, _DRIVERS)
    most = max((row["parcels"] for row in rows), default=0)
    return [
        {
            "driver": row["driver"],
            "van": row["van"],
            "parcels": row["parcels"],
            "on_time": round(100 * row["on_time"] / row["parcels"]),
            "first_try": round(100 * row["first_try"] / row["parcels"]),
            "with_photo": round(100 * row["photos"] / row["parcels"]),
            "stars": round(row["stars"] / row["parcels"], 1),
            "share_of_most": round(100 * row["parcels"] / most),
        }
        for row in rows
    ]


def delays_of_the_day() -> dict[str, Any]:
    """
    Work out how late the parcels were in each half hour, and how late the next ones will be.

    Returns:
        dict[str, Any]: The `hours`, each with the mean minutes, and the sums of the day.
    """
    stops = [stop for stop in read_day()["stops"] if not stop["day"]]
    hours: dict[str, dict[str, list[int]]] = {}
    for stop in stops:
        if (time := stop["delivered"] or stop["expected"]) is None:
            continue
        half_hour = clock(minutes_of(time) // 30 * 30)
        kind = "delivered" if stop["delivered"] else "expected"
        hours.setdefault(half_hour, {}).setdefault(kind, []).append(
            stop["minutes_late"]
        )
    means = [
        {"time": time}
        | {kind: round(sum(late) / len(late), 1) for kind, late in kinds.items()}
        for time, kinds in sorted(hours.items())
    ]
    return {
        "hours": means,
        "delivered": sum(stop["delivered"] is not None for stop in stops),
        "stops": len(stops),
        "late": sum(stop["status"] == "late" for stop in stops),
        "without_van": sum(stop["status"] == "no van" for stop in stops),
    }


# --8<-- [end:figures]

if __name__ == "__main__":
    forget_changes()
    print("Every change is taken back.")
