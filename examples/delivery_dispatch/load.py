"""Loads the routes of the vans, as if today were a Thursday, or the days after it.

It takes back every change of the dispatcher, so a second start gives the first routes again.
desflow and PostgreSQL have to run: python load.py
"""

import os
import time
from datetime import datetime, timedelta
from datetime import time as clock_time
from pathlib import Path
from typing import Any

import httpx

import database

# The desflow server that `odctl up desflow-lite` starts
URL = os.environ.get("DESFLOW_URL", "http://127.0.0.1:8090").rstrip("/")
LOGIN = (
    os.environ.get("DESFLOW_USER", "user"),
    os.environ.get("DESFLOW_PASSWORD", "password"),
)
MODEL = Path(__file__).with_name("dispatch.yaml")
NAME = "delivery-dispatch"
"""The name of the simulation on the server."""
LONGEST = 60
"""The seconds after which the server has failed. The run takes about two."""

_ACTIVE = {"queued", "starting", "running", "stopping"}


# --8<-- [start:start_of]
def start_of(now: datetime) -> datetime:
    """
    Choose the start of the simulation, a Monday whose Thursday is the day on the page.

    Args:
        now (datetime): The present.

    Returns:
        datetime: 08:00 on the Monday before the newest Thursday.
    """
    # The routes stand still at 10:52, and that is never in the future
    day = now.date() - timedelta(days=now.time() < clock_time(10, 52))
    thursday = day - timedelta(days=(day.weekday() - 3) % 7)
    return datetime.combine(thursday - timedelta(days=3), clock_time(8))


# --8<-- [end:start_of]


def _ask(api: httpx.Client, method: str, path: str, **body: Any) -> Any:
    answer = api.request(method, path, **body)
    if answer.is_error:
        raise SystemExit(f"The desflow server refuses {method} {path}: {answer.text}")
    return answer.json()


def _wait(api: httpx.Client, path: str, field: str, going_on: set[str]) -> Any:
    """Ask again until the field has another value than those of work that goes on."""
    end = time.monotonic() + LONGEST
    while (found := _ask(api, "GET", path))[field] in going_on:
        if time.monotonic() > end:
            raise SystemExit(
                f"The desflow server did not end within {LONGEST} seconds."
            )
        time.sleep(0.2)
    return found


def load(now: datetime) -> None:
    """
    Upload the model to the desflow server, run it, and wait until the routes are written.

    Args:
        now (datetime): The present.

    Raises:
        SystemExit: PostgreSQL or the server does not answer, or the run failed.
    """
    database.forget_changes()
    with httpx.Client(base_url=f"{URL}/api/v1", auth=LOGIN, timeout=30) as api:
        files = [("files", (MODEL.name, MODEL.read_bytes()))]
        _ask(api, "PUT", f"/sims/{NAME}", files=files)
        sim = _wait(api, f"/sims/{NAME}", "parse_status", {"pending"})
        if sim["parse_status"] != "ok":
            raise SystemExit(f"The server cannot read {MODEL.name}: {sim}")
        order = {"simulation": NAME, "logical_start_time": start_of(now).isoformat()}
        run = _ask(api, "POST", "/runs", json=order)
        path = f"/runs/{run['run_id']}"
        try:
            run = _wait(api, path, "status", _ACTIVE)
        except SystemExit:
            # It would write its rows between those of the next run
            api.post(f"{path}/stop")
            raise
        if run["status"] != "finished":
            raise SystemExit(f"The run {run['status']}: {run['error']}")


if __name__ == "__main__":
    try:
        load(datetime.now())
    except httpx.HTTPError as error:
        raise SystemExit(
            f"The desflow server does not answer at {URL}. "
            f"Start it: odctl up desflow-lite\n{error}"
        ) from error
    print("The routes are loaded.")
