"""Runs a chat in the terminal, and compares what it shows with the output on a page.

With `DOCS_OUTPUTS=<folder>` in the environment, each output is also written there, so
that a page can be brought up to date.
"""

import asyncio
import os
import re
import runpy
import sys
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import patch

import httpx
import pytest
from docs_helpers import FENCE, REPO, load
from nicegui import app as nicegui_app
from textual.widgets import Button, Tab
from textual.worker import Worker

from ag_ui_kit import HttpAgent
from ag_ui_kit.terminal import ChatApp

SNIPPETS = REPO / "docs" / "snippets"
SCREEN = (76, 70)


def example(topic: str, name: str = "example") -> ModuleType:
    """
    Import a file of a guide.

    Args:
        topic (str): The folder in docs/snippets.
        name (str): The name of the file, without `.py`.

    Returns:
        ModuleType: The module.
    """
    path = SNIPPETS / topic / f"{name}.py"
    return load(f"{topic}_{name}".replace("-", "_"), path)


def served(module: ModuleType, headers: dict[str, str] | None = None) -> HttpAgent:
    """
    Reach the agent of a file without a network.

    Args:
        module (ModuleType): The file, which holds the Starlette app as `app`.
        headers (dict[str, str] | None): Headers of each request.

    Returns:
        HttpAgent: The agent.
    """
    transport = httpx.ASGITransport(module.app)
    return HttpAgent("http://127.0.0.1:8000", headers=headers, transport=transport)


def run_file(path: Path, *arguments: str, monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """
    Run a file as a reader does, up to the call that opens the window or the page.

    Args:
        path (Path): The file.
        *arguments (str): What stands behind it on the command line.
        monkeypatch (pytest.MonkeyPatch): The fixture of the test.

    Returns:
        list[Any]: What the file opened: the options of a page, or the app of a terminal.
    """
    opened: list[Any] = []
    # An earlier test may have started the application, which then takes no middleware
    monkeypatch.setattr(nicegui_app, "middleware_stack", None)
    monkeypatch.setattr("nicegui.ui.run", lambda *_, **options: opened.append(options))
    monkeypatch.setattr(ChatApp, "run", lambda self: opened.append(self))
    monkeypatch.setattr(sys, "argv", [str(path), *arguments])
    if path.is_relative_to(SNIPPETS):
        # Python adds the folder of a script, and run_path does not
        monkeypatch.syspath_prepend(path.parent)
        runpy.run_path(str(path), run_name="__main__")
    else:
        module = ".".join(path.relative_to(REPO).with_suffix("").parts)
        runpy.run_module(module, run_name="__main__")
    return opened


def conversation(app: ChatApp) -> str:
    """
    Read the conversation on the screen of a chat.

    Args:
        app (ChatApp): The running chat.

    Returns:
        str: The text, without the empty lines around it and with single empty lines.
    """
    region = app.query_one("#conversation").region
    strips = app.screen._compositor.render_strips(app.size)
    # The last columns hold the scroll bar
    lines = [strip.text[2 : region.right - 2] for strip in strips]
    text = "\n".join(line.rstrip() for line in lines[region.y : region.bottom])
    return re.sub(r"\n{3,}", "\n\n", text).strip("\n")


async def press(app: ChatApp, label: str) -> None:
    """
    Open a tab, or press a button and wait for the agent.

    Args:
        app (ChatApp): The running chat.
        label (str): The text of the tab or of the button.
    """
    for tab in app.query(Tab):
        if tab.label_text == label:
            tab.post_message(Tab.Clicked(tab))
            # The line below the tabs moves to the open one
            await asyncio.sleep(0.6)
            return
    started: list[Worker[Any]] = []
    run_worker = app.run_worker

    def start(work: Any) -> None:
        started.append(run_worker(work))

    async with asyncio.timeout(60):
        while not (
            found := [
                b for b in app.query(Button) if str(b.label).removeprefix("› ") == label
            ]
        ):
            await asyncio.sleep(0.02)
        # The chat works on a press in a worker, which ends with the agent's answer
        with patch.object(app, "run_worker", start):
            found[0].press()
            while not started:
                await asyncio.sleep(0.02)
        await started[0].wait()
        await asyncio.sleep(0.2)


async def screens(app: ChatApp, labels: list[str]) -> list[str]:
    """
    Press buttons one after the other, and read the conversation after each.

    Args:
        app (ChatApp): The chat, not started yet.
        labels (list[str]): The texts of the buttons.

    Returns:
        list[str]: The conversation after each button.
    """
    shown = []
    async with app.run_test(size=SCREEN) as pilot:
        for label in labels:
            await press(app, label)
            await pilot.pause()
            shown.append(conversation(app))
    return shown


def assert_on_page(page: str, name: str, output: str) -> None:
    """
    Check that a page shows an output.

    Args:
        page (str): The page, from the folder docs.
        name (str): The name of the output, for the file in `DOCS_OUTPUTS`.
        output (str): What the run printed or showed.
    """
    output = "\n".join(line.rstrip() for line in output.strip("\n").splitlines())
    assert output, f"the run for {name} printed nothing"
    if folder := os.environ.get("DOCS_OUTPUTS"):
        (Path(folder) / f"{name}.txt").write_text(output + "\n")
    text = (REPO / "docs" / page).read_text()
    blocks = [
        body.strip("\n")
        for language, _, body in FENCE.findall(text)
        if language == "text"
    ]
    assert output in blocks, f"{page} does not show the output {name}:\n{output}"
