"""The simulated days of the warehouse, which the desflow server runs.

The agent and the page both use it, and both get the same `Found`.
"""

import asyncio
import os
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import datetime, time
from pathlib import Path
from typing import Any, Literal

import anyio
import httpx
import psycopg
from pydantic import BaseModel

import database

# The desflow server that `odctl up desflow-lite` starts
URL = os.environ.get("DESFLOW_URL", "http://127.0.0.1:8090").rstrip("/")
LOGIN = (
    os.environ.get("DESFLOW_USER", "user"),
    os.environ.get("DESFLOW_PASSWORD", "password"),
)
MODEL = Path(__file__).with_name("warehouse.yaml")
NAME = "warehouse"
"""The name of the simulation on the server."""
PACKERS = 2
"""The packers of today."""
ORDERS = 30
"""The orders of a mean hour of today."""
BUSY, OVERLOADED = 75, 90
"""The percent of the day from which on people are busy, and overloaded."""
LONGEST_RUN = 60
"""The seconds after which a run is stopped. One day takes about two."""
_ENDED = ("finished", "failed", "stopped", "cancelled", "lost")


class ServerError(Exception):
    """The desflow server or PostgreSQL gives no result. Its text is for the user."""


def load_of(used: float) -> Literal["fine", "busy", "overloaded"]:
    """
    Say how much people have to do.

    Args:
        used (float): The percent of the day in which they work.

    Returns:
        Literal["fine", "busy", "overloaded"]: The word for it.
    """
    if used > OVERLOADED:
        return "overloaded"
    return "busy" if used > BUSY else "fine"


def packers_of(count: int) -> str:
    """
    Write a number of packers.

    Args:
        count (int): The number.

    Returns:
        str: The words, such as "1 packer" or "3 packers".
    """
    return f"{count} packer{'' if count == 1 else 's'}"


# --8<-- [start:state]
class Station(BaseModel):
    """The people of one step, such as the packers."""

    name: str
    people: int
    used: float  # percent of the day
    wait: float  # mean minutes that an order waits for them


class Day(BaseModel):
    """One simulated day of the warehouse."""

    run_id: str
    packers: int
    orders_per_hour: int
    orders: int
    wait: float  # mean minutes that an order waits, over all steps
    last_out: str
    stations: list[Station]
    hours: list[database.Hour]
    parts: list[database.Part]
    sizes: list[database.Size]


class Model(BaseModel):
    """The model as the server runs it."""

    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    text: str


class Found(BaseModel):
    """What the agents and the page share. The newest day is the last one."""

    days: list[Day] = []
    model: Model | None = None
    view: str = "Experiments"
    """The part of the page that answers the last question."""
    questions: int = 0


# --8<-- [end:state]


async def _ask(api: httpx.AsyncClient, method: str, path: str, **body: Any) -> Any:
    """Send one request. The user gets a sentence, and the terminal the reason."""
    try:
        answer = await api.request(method, path, **body)
    except httpx.HTTPError as error:
        print(f"The desflow server does not answer: {error!r}")
        raise ServerError(
            f"The desflow server does not answer at {URL}. "
            "Start it: odctl up desflow-lite"
        ) from error
    if answer.status_code == 401:
        raise ServerError("The desflow server refuses the login.")
    if answer.status_code == 404:
        raise ServerError(
            "The desflow server has no such simulation. Upload it: python load.py"
        )
    if answer.is_error:
        print(f"The desflow server refuses {method} {path}: {answer.text}")
        raise ServerError("The desflow server could not do this. Please try again.")
    if "json" in answer.headers.get("content-type", ""):
        return answer.json()
    return answer.text


def _server() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=f"{URL}/api/v1", auth=LOGIN, timeout=30)


async def _nothing(status: str) -> None:
    """Take the status of a run that nobody follows."""


async def _follow(
    api: httpx.AsyncClient,
    run: dict[str, Any],
    report: Callable[[str], Awaitable[None]],
) -> dict[str, Any]:
    """Wait for the end of a run, and stop one for which nobody waits any more."""
    path = f"/runs/{run['run_id']}"
    try:
        async with asyncio.timeout(LONGEST_RUN):
            while run["status"] not in _ENDED:
                await report(run["status"])
                await asyncio.sleep(0.2)
                run = await _ask(api, "GET", path)
    except TimeoutError as error:
        raise ServerError(
            f"The day did not end within {LONGEST_RUN} seconds, so it was stopped. "
            "Please try again."
        ) from error
    finally:
        if run["status"] not in _ENDED:
            # The shield lets this request go out after Stop in the chat
            with anyio.move_on_after(5, shield=True), suppress(ServerError):
                await _ask(api, "POST", f"{path}/stop")
    return run


# --8<-- [start:run]
async def run_day(
    packers: int,
    orders_per_hour: int,
    report: Callable[[str], Awaitable[None]] = _nothing,
) -> Day:
    """
    Run one day on the server, and read what it wrote.

    Args:
        packers (int): The people who pack, from 1 to 8.
        orders_per_hour (int): The orders of a mean hour.
        report (Callable[[str], Awaitable[None]]): Gets the status of the run, such as
            `running`, until it ends.

    Returns:
        Day: The figures of the day.

    Raises:
        ServerError: The server or PostgreSQL does not answer, or the run failed
            or took too long.
    """
    opening = datetime.combine(datetime.now(), time(database.OPENS_AT))
    order = {
        "simulation": NAME,
        "logical_start_time": opening.isoformat(),
        "params": {
            "Warehouse.resources.packers.current_cap": packers,
            "Warehouse.variables.orders_per_hour": orders_per_hour,
        },
        "reason": f"{packers_of(packers)}, {orders_per_hour} orders an hour",
    }
    async with _server() as api:
        run = await _follow(api, await _ask(api, "POST", "/runs", json=order), report)
        if run["status"] != "finished":
            print(f"The run {run['run_id']} {run['status']}: {run['error']}")
            raise ServerError("The simulated day failed on the desflow server.")
        telemetry = await _ask(api, "GET", f"/runs/{run['run_id']}/telemetry")
    try:
        # The last point of a series is the figure of the whole day
        figures = {
            name.removeprefix("Warehouse.stats."): series["points"][-1][1]
            for name, series in telemetry["series"].items()
        }
        return await asyncio.to_thread(
            _read_day, run["run_id"], packers, orders_per_hour, figures
        )
    except (KeyError, IndexError) as error:
        print(f"The run {run['run_id']} has no figure {error}")
        raise ServerError("The desflow server gave no figures for the day.") from error
    except psycopg.Error as error:
        print(f"PostgreSQL failed: {error}")
        raise ServerError(
            "PostgreSQL does not give the day. Start it: odctl up desflow-lite"
        ) from error


# --8<-- [end:run]


def _read_day(
    run_id: str, packers: int, orders_per_hour: int, figures: dict[str, float]
) -> Day:
    """Join the figures of the server with the rows that the run wrote to PostgreSQL."""
    stations = [
        Station(
            name=people,
            people=int(figures[f"resources.{people}.capacity"]),
            used=figures[f"resources.{people}.utilization_avg"],
            wait=figures[f"tasks.{step}.wait_mean"] / 60,
        )
        for step, people in database.STEPS.items()
    ]
    return Day(
        run_id=run_id,
        packers=packers,
        orders_per_hour=orders_per_hour,
        orders=int(figures["flows.orders.finished"]),
        wait=sum(station.wait for station in stations),
        last_out=database.last_out(run_id),
        stations=stations,
        hours=database.hours(run_id),
        parts=database.parts(run_id),
        sizes=database.sizes(run_id),
    )


async def upload() -> None:
    """
    Give the model to the server, in place of an earlier one.

    Raises:
        ServerError: The server does not answer, or it cannot read the model.
    """
    path = f"/sims/{NAME}"
    files = [("files", (MODEL.name, MODEL.read_bytes()))]
    try:
        async with _server() as api, asyncio.timeout(LONGEST_RUN):
            await _ask(api, "PUT", path, files=files)
            while (sim := await _ask(api, "GET", path))["parse_status"] == "pending":
                await asyncio.sleep(0.2)
    except TimeoutError as error:
        raise ServerError(
            f"The desflow server did not read {MODEL.name} within {LONGEST_RUN} seconds."
        ) from error
    if sim["parse_status"] != "ok":
        print(f"The desflow server cannot read {MODEL.name}: {sim}")
        raise ServerError(f"The desflow server cannot read {MODEL.name}.")


async def read_model() -> Model:
    """
    Read the model that the server runs, as a graph and as its file.

    Returns:
        Model: The boxes, the arrows and the text.

    Raises:
        ServerError: The server does not answer, or it has no such simulation.
    """
    async with _server() as api:
        found = await _ask(api, "GET", f"/sims/{NAME}")
        graph = (await _ask(api, "GET", f"/sims/{NAME}/graph"))["graph"]
        text = await _ask(api, "GET", f"/sims/{NAME}/files/{found['entry_file']}")
    # The documentation marks its excerpts in the file
    lines = [line for line in text.splitlines() if "--8<--" not in line]
    return Model(nodes=graph["nodes"], edges=graph["edges"], text="\n".join(lines))


def is_today(day: Day) -> bool:
    """
    Tell whether a day has the setting of today, which the others are compared with.

    Args:
        day (Day): The day.

    Returns:
        bool: True for today's packers and orders.
    """
    return (day.packers, day.orders_per_hour) == (PACKERS, ORDERS)


def keep(found: Found, day: Day) -> None:
    """
    Add a day to what was found, in place of an earlier one with the same setting.

    Args:
        found (Found): What the agents and the page share.
        day (Day): The new day.
    """
    setting = (day.packers, day.orders_per_hour)
    found.days = [
        d for d in found.days if (d.packers, d.orders_per_hour) != setting
    ] + [day]


async def open_today() -> Found:
    """
    Run today's setting and read the model, for a page that has just opened.

    Returns:
        Found: The day and the model.

    Raises:
        ServerError: The server or PostgreSQL gives no result.
    """
    model, day = await asyncio.gather(read_model(), run_day(PACKERS, ORDERS))
    return Found(days=[day], model=model)
