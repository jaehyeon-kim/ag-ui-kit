"""Runs the model of an example with desflow, from the start that its `load.py` chooses.

The records take the place of the rows that desflow would write to PostgreSQL. `Server`
takes the requests of `load.py`, as the desflow server does.
"""

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any

import httpx

_CLIENT = httpx.Client


@cache
def records(model: Path, start: datetime) -> list[dict[str, Any]]:
    """
    Run a model, and keep what desflow would send to PostgreSQL.

    Args:
        model (Path): The YAML file of the example, which names no start.
        start (datetime): The moment at which the simulation begins.

    Returns:
        list[dict[str, Any]]: The records, in their order.
    """
    text = model.read_text(encoding="utf-8")
    assert "logical_start_time" not in text, "load.py chooses the start"
    line = f"\nsimulation:\n  logical_start_time: {start.isoformat()}\n"
    text = text.replace("\nsimulation:\n", line)
    assert line in text
    command = Path(sys.executable).with_name("desflow")
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder, model.name)
        file.write_text(text, encoding="utf-8")
        done = subprocess.run(
            [str(command), "run", str(file), "--stdout", "--log-level", "error"],
            env=os.environ | {"POSTGRES_DSN": "postgresql://unused"},
            capture_output=True,
            encoding="utf-8",
            check=True,
        )
    return [json.loads(line) for line in done.stdout.splitlines() if line[:1] == "{"]


class Server:
    """The desflow server, for an example that uploads its model and runs it once."""

    def __init__(self, model: Path, write: Callable[[datetime], None]) -> None:
        """
        Start without a model.

        Args:
            model (Path): The YAML file that the example has to upload.
            write (Callable[[datetime], None]): Writes the rows of a run with this start.
        """
        self.model = model
        self.write = write
        self.parse_status = "ok"
        self.run_status = "finished"
        self.is_going_on = False
        self.stopped: list[str] = []

    def client(self, **options: Any) -> httpx.Client:
        """
        Take the place of `httpx.Client`.

        Args:
            **options (Any): The options of the example.

        Returns:
            httpx.Client: A client whose requests stay in this process.
        """
        return _CLIENT(transport=httpx.MockTransport(self._answer), **options)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        if request.method == "PUT":
            assert self.model.read_bytes() in request.content
            self.is_going_on = True
            return httpx.Response(201, json={"parse_status": "pending"})
        if request.url.path.endswith("/stop"):
            self.stopped.append(request.url.path)
            return httpx.Response(200, json={})
        if request.method == "POST":
            order = json.loads(request.content)
            self.write(datetime.fromisoformat(order["logical_start_time"]))
            self.is_going_on = True
            return httpx.Response(201, json={"run_id": "run-1", "status": "queued"})
        # The first look at a model or at a run comes before its end
        going_on, self.is_going_on = self.is_going_on, False
        if "/sims/" in request.url.path:
            status = "pending" if going_on else self.parse_status
            return httpx.Response(200, json={"parse_status": status})
        status = "running" if going_on else self.run_status
        return httpx.Response(200, json={"status": status, "error": "the disk is full"})
