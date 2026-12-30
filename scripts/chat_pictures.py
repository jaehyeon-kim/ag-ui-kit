"""What the still pictures of the page Chat Components show, and how they are taken.

`still_pictures.py` runs it. Each scene opens the chat of a file in
`docs/snippets/chat-components` and does what a user does before the picture.
"""

import asyncio
import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import moving_pictures
from moving_pictures import Dropped, Key, Typed
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
SNIPPETS = REPO / "docs" / "snippets" / "chat-components"
PORT = 8422
WIDTH = 760
_COLUMNS = 76
_PARCEL = REPO / "docs" / "snippets" / "attachments" / "parcel.png"


@dataclass(frozen=True)
class Left:
    """A text that stays in the message box, because the user has not pressed Enter."""

    text: str


Step = str | Typed | Left | Dropped | Key


@dataclass(frozen=True)
class Scene:
    """A chat, and what a user does before the picture of it.

    A text in the steps is a button that the user presses.
    """

    file: str
    web: tuple[Step, ...]
    height: int
    terminal: tuple[Step, ...] | None = None
    """None for a part that only the web has."""
    rows: int = 18
    address: str = "/"
    width: int = WIDTH
    """Wider for a part that stands beside the chat only in a wide window."""
    before: str = "0"
    """A script that runs in the page first."""


_LATE = "Which orders are late?"
SCENES = {
    "page": Scene("page", (_LATE,), 400, (_LATE,)),
    "sidebar": Scene(
        "panel", ("Open the chat", "Where is order 1042?"), 480, address="/"
    ),
    "popup": Scene("panel", ("Where is order 1042?",), 560, address="/popup"),
    "conversations": Scene(
        "conversations",
        (_LATE, "New conversation", "What sold best this week?"),
        420,
        (_LATE, Key("ctrl+l"), Key("n"), "What sold best this week?", Key("ctrl+l")),
        width=960,
    ),
    "agents": Scene("agents", ("Shop Assistant",), 420, (Key("ctrl+g"),)),
    "inspector": Scene(
        "inspector",
        (_LATE, "Inspector"),
        560,
        (_LATE, Key("f12")),
        24,
        width=1100,
    ),
    "welcome": Scene("welcome", (), 420, ()),
    "suggestions": Scene("welcome", (_LATE,), 420, (_LATE,)),
    "attachments": Scene(
        "attachments",
        (Dropped(_PARCEL), Left("My parcel arrived like this.")),
        420,
        (Key("ctrl+p"), Typed("par"), Left("My parcel arrived like this.")),
    ),
    "commands": Scene("commands", (Left("/"),), 420, (Left("/"),)),
    "voice": Scene(
        "voice",
        (Typed(_LATE), "Speak a message"),
        420,
        before=moving_pictures._TONE,
    ),
    "reasoning": Scene(
        "reasoning",
        ("Is order 1042 late?", "Thought"),
        420,
        ("Is order 1042 late?", "Thought"),
    ),
    "tool_calls": Scene(
        "tool_calls", (_LATE, "Read calendar"), 800, (_LATE, "Read calendar"), 34
    ),
    "failed_call": Scene("failed_call", (_LATE, "List orders"), 640, (_LATE,), 17),
    "approval": Scene(
        "approval", ("Cancel order 1042.",), 460, ("Cancel order 1042.",), 22
    ),
}


def digest(name: str) -> str:
    """
    Return a short text that changes with the file and the steps of a scene.

    Args:
        name (str): A key of `SCENES`.

    Returns:
        str: The start of its SHA-256.
    """
    scene = SCENES[name]
    code = (SNIPPETS / f"{scene.file}.py").read_text()
    steps = f"{scene.web}{scene.terminal}".replace(str(REPO), "")
    return hashlib.sha256((code + steps).encode()).hexdigest()[:12]


def _load(file: str) -> ModuleType:
    """Import the file of a scene."""
    path = SNIPPETS / f"{file}.py"
    spec = importlib.util.spec_from_file_location(f"chat_{file}", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def serve(name: str) -> None:
    """
    Serve the chat of a scene until the process is stopped.

    Args:
        name (str): A key of `SCENES`.
    """
    from nicegui import ui

    from ag_ui_kit import web

    # One chat keeps its conversations in the current folder
    os.chdir(tempfile.mkdtemp(prefix="pictures-"))
    module = _load(SCENES[name].file)
    if hasattr(module, "options"):
        web.run(module.agent, **module.options, port=PORT, show=False)
    else:
        ui.run(host="127.0.0.1", port=PORT, show=False, reload=False)


async def take_web(name: str) -> tuple[Image.Image, Image.Image]:
    """
    Take the steps of a scene in the browser.

    Args:
        name (str): A key of `SCENES`.

    Returns:
        tuple[Image.Image, Image.Image]: The picture of a light and of a dark page.
    """
    scene = SCENES[name]
    script = Path(__file__).with_name("still_pictures.py")
    server = subprocess.Popen(  # noqa: ASYNC220
        [sys.executable, str(script), "--serve", name], stdout=subprocess.DEVNULL
    )
    address = f"http://127.0.0.1:{PORT}{scene.address}"
    try:
        await moving_pictures._fetch(address)
        async with moving_pictures.browser(scene.width, scene.height) as page:
            await page.call("Page.navigate", url=address)
            await page.until("Boolean(document.querySelector('.agk'))")
            await page.run(scene.before)
            await asyncio.sleep(1)
            for step in scene.web:
                if isinstance(step, Typed):
                    await moving_pictures._type(page, step.text)
                elif isinstance(step, Left):
                    await page.run(moving_pictures._FOCUS)
                    await page.call("Input.insertText", text=step.text)
                elif isinstance(step, Dropped):
                    await moving_pictures._drop(page, step.file)
                elif step == "Open the chat":
                    await page.run("document.querySelector('.agk-launcher').click(); 0")
                else:
                    assert isinstance(step, str)
                    await moving_pictures._press(page, step)
                await asyncio.sleep(1.5)
            await page.run(moving_pictures._STYLE)
            await page.call(
                "Input.dispatchMouseEvent", type="mouseMoved", x=2, y=scene.height - 2
            )
            taken = []
            for mode in ("light", "dark"):
                features = [
                    {"name": "prefers-color-scheme", "value": mode},
                    {"name": "prefers-reduced-motion", "value": "reduce"},
                ]
                await page.call("Emulation.setEmulatedMedia", features=features)
                await asyncio.sleep(1)
                taken.append(await page.picture())
            return taken[0], taken[1]
    finally:
        server.terminate()
        server.wait()


async def take_terminal(name: str) -> str:
    """
    Take the steps of a scene in a Textual app.

    Args:
        name (str): A key of `SCENES` with steps for the terminal.

    Returns:
        str: The screen as SVG.
    """
    from textual.widgets import Input, TextArea

    from ag_ui_kit.terminal import ChatApp

    scene = SCENES[name]
    folder = Path(tempfile.mkdtemp(prefix="pictures-"))
    shutil.copy(_PARCEL, folder)
    os.chdir(folder)
    module = _load(scene.file)
    app = ChatApp(module.agent, **module.options)

    async with app.run_test(size=(_COLUMNS, scene.rows)) as pilot:
        await pilot.pause(0.5)
        for step in scene.terminal or ():
            if isinstance(step, Key):
                await pilot.press(step.name)
            elif isinstance(step, Typed | Left):
                box = app.focused
                if isinstance(box, Input):
                    box.insert_text_at_cursor(step.text)
                elif isinstance(box, TextArea):
                    box.insert(step.text)
                await pilot.pause(0.5)
                if isinstance(step, Typed):
                    await pilot.press("enter")
            else:
                assert isinstance(step, str)
                async with asyncio.timeout(30):
                    while not (
                        found := [
                            line
                            for line in app.query("Button, FoldLine")
                            if step in str(line.render()) and line.display
                        ]
                    ):
                        await asyncio.sleep(0.05)
                found[0].focus()
                await pilot.press("enter")
            await pilot.pause(0.8)
            async with asyncio.timeout(30):
                while app.session.status == "running":
                    await asyncio.sleep(0.05)
        for box in app.screen.query("Input, TextArea"):
            assert isinstance(box, Input | TextArea)
            box.cursor_blink = False
        await pilot.pause(0.5)
        return app.export_screenshot(title=" ", simplify=True)
