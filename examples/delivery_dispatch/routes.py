"""When a van reaches its next stops, and which vans can take the stops of a broken one."""

import math
from datetime import date, time
from typing import Any

# The yard of the vans, where each route starts at 08:00
YARD = (-33.9635, 151.1505)
START = 8 * 60
# The drives in dispatch.yaml take 3.0 minutes for each straight kilometre between two
# stops, and 1.8 times as long since 09:15
MINUTES_PER_KM = 3.0 * 1.8
AT_THE_DOOR = 15
"""Minutes from the parking space to the signature."""


def clock(minutes: float) -> str:
    """
    Write minutes after midnight as a time.

    Args:
        minutes (float): The minutes.

    Returns:
        str: The time, such as 10:45.
    """
    return f"{int(minutes) // 60:02d}:{int(minutes) % 60:02d}"


def minutes_of(text: str) -> int:
    """
    Read a time as minutes after midnight.

    Args:
        text (str): The time, such as 10:45.

    Returns:
        int: The minutes.

    Raises:
        ValueError: There is no such time.
    """
    given = time.fromisoformat(text)
    return given.hour * 60 + given.minute


def name_of_day(text: str) -> str:
    """
    Write a day as people say it.

    Args:
        text (str): The day, such as 2026-12-04.

    Returns:
        str: The day, such as Friday 4 December.
    """
    day = date.fromisoformat(text)
    return f"{day:%A} {day.day} {day:%B}"


# --8<-- [start:route]
def route(
    van: dict[str, Any], stops: list[dict[str, Any]], now: int
) -> list[tuple[dict[str, Any], int]]:
    """
    Put the open stops of a van in order, and work out when it finishes each of them.

    Args:
        van (dict[str, Any]): The van, with the place and the time of its last stop.
        stops (list[dict[str, Any]]): The open stops.
        now (int): The present, in minutes after midnight.

    Returns:
        list[tuple[dict[str, Any], int]]: Each stop with its time.
    """
    place, time, left = (van["lat"], van["lon"]), van["since"], list(stops)
    ordered = []
    while left:
        # A stop that is near or due soon comes first
        stop = min(left, key=lambda s: _drive(place, s) + s["due"] / 3)
        left.remove(stop)
        # A van that should be there by now is at the door, and none comes hours too early
        arrival = max(time + _drive(place, stop), now - 10, stop["due"] - 60)
        place, time = (stop["lat"], stop["lon"]), round(arrival + AT_THE_DOOR)
        ordered.append((stop, time))
    return ordered


def _drive(place: tuple[float, float], stop: dict[str, Any]) -> float:
    """Estimate the minutes to a stop from the straight line."""
    north = (stop["lat"] - place[0]) * 111.2
    east = (stop["lon"] - place[1]) * 111.2 * math.cos(math.radians(place[0]))
    return math.hypot(north, east) * MINUTES_PER_KM


# --8<-- [end:route]


# --8<-- [start:plan]
def plan(
    vans: list[dict[str, Any]], stops: list[dict[str, Any]], now: int
) -> dict[str, int]:
    """
    Find the van for each stop that makes the customers wait least.

    Args:
        vans (list[dict[str, Any]]): The vans that drive, each with its open `stops`.
        stops (list[dict[str, Any]]): The stops that need another van.
        now (int): The present, in minutes after midnight.

    Returns:
        dict[str, int]: The number of the van for the id of each stop.
    """
    routes = {van["van"]: list(van["stops"]) for van in vans}
    chosen = {}
    for stop in stops:
        costs = {}
        for van in vans:
            before = _cost(van, routes[van["van"]], now)
            after = _cost(van, [*routes[van["van"]], stop], now)
            costs[van["van"]] = after - before
        best = min(costs, key=lambda number: costs[number])
        chosen[stop["id"]] = best
        routes[best].append(stop)
    return chosen


def _cost(van: dict[str, Any], stops: list[dict[str, Any]], now: int) -> float:
    """Add up the minutes that the customers wait, and a little for a longer route."""
    times = route(van, stops, now)
    waits = sum(max(0, time - stop["due"]) for stop, time in times)
    return waits + (0.2 * times[-1][1] if times else 0)


# --8<-- [end:plan]


def position(van: dict[str, Any], stops: list[dict[str, Any]], now: int) -> list[float]:
    """
    Estimate where a van is, between its last stop and its next one.

    Args:
        van (dict[str, Any]): The van, with the place and the time of its last stop.
        stops (list[dict[str, Any]]): The open stops, the next one first.
        now (int): The present, in minutes after midnight.

    Returns:
        list[float]: The latitude and the longitude.
    """
    if not stops or van["breakdown"]:
        return [van["lat"], van["lon"]]
    north, east = stops[0]["lat"] - van["lat"], stops[0]["lon"] - van["lon"]
    drive = _drive((van["lat"], van["lon"]), stops[0])
    share = min(0.8, (now - van["since"]) / max(1.0, drive))
    return [van["lat"] + north * share, van["lon"] + east * share]
