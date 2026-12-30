"""Serves the pages, and opens them in Google Chrome without a window."""

import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import BrowserContext, Page, Route

# A picture of one pixel, in place of each one from the network
PIXEL = bytes.fromhex(
    "47494638396101000100800000000000ffffff21f90401000000002c000000000100010000020144003b"
)


@pytest.fixture(scope="session")
def browser_type_launch_args(
    browser_type_launch_args: dict[str, Any],
) -> dict[str, Any]:
    """Use the Chrome of the computer, so that no browser has to be downloaded."""
    return {**browser_type_launch_args, "channel": "chrome"}


@pytest.fixture(scope="session")
def server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """Serve `pages.py`, and return its address."""
    folder = tmp_path_factory.mktemp("pages")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    program = Path(__file__).with_name("pages.py")
    address = f"http://127.0.0.1:{port}"
    # NiceGUI starts another kind of server when it sees the variables of pytest
    names = ("PYTEST_", "NICEGUI_")
    plain = {k: v for k, v in os.environ.items() if not k.startswith(names)}
    with (folder / "log").open("w") as log:
        process = subprocess.Popen(
            [sys.executable, program, str(port), folder],
            stdout=log,
            stderr=subprocess.STDOUT,
            cwd=folder,
            env=plain,
        )
        try:
            _wait_for(address, process, folder / "log")
            yield address
        finally:
            process.terminate()
            process.wait(timeout=20)
    # Starlette reports this error for a request that Chrome drops when a page closes
    dropped = "RuntimeError: No response returned."
    reports = (folder / "log").read_text().split("ERROR:    ")
    faults = [one for one in reports if not one.rstrip().endswith(dropped)]
    assert "Traceback" not in "".join(faults), "".join(faults)


def _wait_for(address: str, process: subprocess.Popen[bytes], log: Path) -> None:
    """Wait until the server answers."""
    for _ in range(300):
        assert process.poll() is None, log.read_text()
        try:
            urllib.request.urlopen(f"{address}/widget/text", timeout=5)
        except urllib.error.URLError:
            time.sleep(0.1)
        else:
            return
    raise AssertionError(f"the server does not start: {log.read_text()}")


@pytest.fixture(autouse=True)
def _errors(context: BrowserContext, server: str) -> Iterator[None]:
    """Fail when a page reports an error, and keep every request on this computer."""
    found: list[str] = []

    def answer(route: Route) -> None:
        if route.request.url.startswith(server):
            route.continue_()
        else:
            route.fulfill(body=PIXEL, content_type="image/gif")

    def watch(page: Page) -> None:
        page.on("pageerror", lambda error: found.append(str(error)))
        page.on(
            "console",
            lambda message: (
                found.append(message.text) if message.type == "error" else None
            ),
        )

    context.route("**/*", answer)
    context.on("page", watch)
    yield
    assert found == []
