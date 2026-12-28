"""Record the moving pictures of the docs from chats that really run.

    uv run --all-extras --with pillow python scripts/moving_pictures.py [name ...]

Each name, such as `approval-web`, becomes `docs/assets/moving/<name>.gif`, with its
last frame beside it as `<name>.png`. Without a name, every picture is recorded. The
answers come from scripts, so no language model and no Docker is needed. Every picture
needs Google Chrome, and the simulation needs `desflow` on the PATH.

The images are committed, so the docs build does not need this script.
"""

import asyncio
import base64
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from itertools import count, pairwise
from pathlib import Path
from typing import Any

from PIL import Image  # type: ignore[import-not-found]

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "docs" / "assets" / "moving"
MAX_BYTES = 300_000
MAX_SECONDS = 15
# The docs show a picture at most 757 pixels wide
WIDTH = 740
SCALE = 2
_COLOURS = 128
_LAST_PAUSE = 3.0
_LONGEST_PAUSE = 1.5
_PAGE_PORT, _AGENT_PORT, _CHROME_PORT = 8151, 8152, 9351
_AGENT = f"http://127.0.0.1:{_AGENT_PORT}"

Frame = tuple[Image.Image, float]


# ------------------------------------------------------------------ Frames to a file


def save(name: str, frames: list[Frame]) -> None:
    """
    Write the frames as a GIF, and the last one as a PNG.

    Args:
        name (str): The name of the picture, without its suffix.
        frames (list[Frame]): Each picture, with the time in seconds when it was taken.
    """
    kept: list[Frame] = []
    for image, at in frames:
        if not kept or image.tobytes() != kept[-1][0].tobytes():
            kept.append((image, at))
    times = [at for _, at in kept]
    pauses = [min(b - a, _LONGEST_PAUSE) for a, b in pairwise(times)] + [_LAST_PAUSE]
    images = [image for image, _ in kept]
    palette = _palette(images)
    drawn = [
        image.quantize(palette=palette, dither=Image.Dither.NONE) for image in images
    ]
    OUT.mkdir(exist_ok=True)
    target = OUT / f"{name}.gif"
    drawn[0].save(
        target,
        save_all=True,
        append_images=drawn[1:],
        duration=[max(20, round(pause * 1000)) for pause in pauses],
        loop=0,
        optimize=True,
    )
    drawn[-1].save(target.with_suffix(".png"), optimize=True)
    size, seconds = target.stat().st_size, sum(pauses)
    print(f"{target.name}: {size:,} bytes, {seconds:.1f} s, {len(drawn)} frames")
    if size > MAX_BYTES or seconds > MAX_SECONDS:
        sys.exit(f"{name} may have {MAX_BYTES:,} bytes and {MAX_SECONDS} s")


def _palette(images: list[Image.Image]) -> Image.Image:
    """Choose one set of colours, so that a colour never changes between frames."""
    some = [*images[:: max(1, len(images) // 8)], images[-1]]
    width, height = some[0].size
    # Small coloured words would be lost among the greys, so each clear colour gets a
    # square of its own
    clear = {
        colour
        for image in images
        for amount, colour in image.getcolors(width * height)
        if amount > 40 and max(colour) - min(colour) > 60
    }
    square = 24
    rows = 1 + len(clear) // (width // square)
    sheet = Image.new("RGB", (width, height * len(some) + rows * square))
    for place, colour in enumerate(sorted(clear)):
        down, across = divmod(place, width // square)
        corner = (across * square, height * len(some) + down * square)
        sheet.paste(colour, (*corner, corner[0] + square, corner[1] + square))
    for row, image in enumerate(some):
        sheet.paste(image, (0, row * height))
    return sheet.quantize(_COLOURS)


# ------------------------------------------------------------------------ Web scenes


@dataclass(frozen=True)
class Typed:
    """A text that the user types into the box with the cursor, and sends with Enter."""

    text: str


@dataclass(frozen=True)
class WebScene:
    """A chat in the browser, and the buttons that a user presses in it."""

    chat: Callable[[], tuple[Any, dict[str, Any]]]
    # A text is the button to press. After `during`, the next step does not wait for the
    # answer.
    presses: tuple[str | Typed, ...]
    height: int
    width: int = WIDTH
    during: str = ""


_ANSWER = """Three orders are late:

- **1041** for Oskar Lind, 3 days
- **1042** for Ana Souza, 5 days
- **1044** for Lena Fischer, 2 days

Order 1042 has waited longest. I can cancel it, or ask the carrier where it is."""


def _streaming() -> tuple[Any, dict[str, Any]]:
    from ag_ui_kit import ScriptedAgent
    from ag_ui_kit.client.scripted import say

    question = "Which orders are late?"
    agent = ScriptedAgent([say(_ANSWER)], repeat=True, delay=0.07)
    return agent, {"title": "Shop Assistant", "suggestions": [question]}


def _messages() -> tuple[Any, dict[str, Any]]:
    from ag_ui_kit import ScriptedAgent
    from ag_ui_kit.client.scripted import say

    def answer(run_input: Any) -> Any:
        asked = run_input.messages[-1].content
        if "oldest" in asked:
            return say("Order **1042**, from five days ago.")
        if "week" in asked:
            return say("One order was late last week, **1037**.")
        return say(_ANSWER.partition("\n\nOrder")[0])

    agent = ScriptedAgent([answer], repeat=True, delay=0.1)
    return agent, {"title": "Shop Assistant", "suggestions": ["Which orders are late?"]}


def _conversations() -> tuple[Any, dict[str, Any]]:
    from snippet_runs import example

    from ag_ui_kit import ChatSession, ConversationStore

    module = example("conversations")
    store = ConversationStore(Path(tempfile.mkdtemp(prefix="chats-")) / "chats.db")

    async def fill() -> None:
        for text in ("Which orders are late?", "What sold best this week?"):
            session = ChatSession(module.agent, conversations=store)
            await session.send(text)

    asyncio.run(fill())
    module.agent._delay = 0.12
    return module.agent, {
        "title": "Shop Assistant",
        "conversations": store,
        "suggestions": ["Which orders are late?", "What sold best this week?"],
    }


def _getting_started() -> tuple[Any, dict[str, Any]]:
    from snippet_runs import example

    _serve_agent(example("getting-started", "agent"))
    options = {"title": "Shop Assistant", "suggestions": ["Which orders are late?"]}
    return _AGENT, options


def _serve_agent(module: Any) -> None:
    """Serve the app of a file in a thread of this process."""
    import uvicorn

    config = uvicorn.Config(module.app, port=_AGENT_PORT, log_level="warning")
    threading.Thread(target=uvicorn.Server(config).run, daemon=True).start()


def _guide(topic: str) -> Callable[[], tuple[Any, dict[str, Any]]]:
    """Take the chat of a guide, slowly enough to follow."""

    def chat() -> tuple[Any, dict[str, Any]]:
        from snippet_runs import example

        module = example(topic)
        module.agent._delay = 0.15
        return module.agent, module.options

    return chat


def _example(
    name: str, title: str, channel: str = "web"
) -> Callable[[], tuple[Any, dict[str, Any]]]:
    """Serve the agent of an example, and take the options of one of its channels."""

    def chat() -> tuple[Any, dict[str, Any]]:
        import importlib
        import runpy

        from examples import models

        module = importlib.import_module(f"examples.{name}.agent")
        models._WORD_DELAY = 0.12
        _stand_ins(module)
        _serve_agent(module)
        taken: dict[str, Any] = {}
        kit: Any = importlib.import_module(f"ag_ui_kit.{channel}")
        run, kit.run = kit.run, lambda _, **options: taken.update(options)
        runpy.run_module(f"examples.{name}.{channel}", run_name="__main__")
        kit.run = run
        assert taken["title"] == title
        return _AGENT, taken

    return chat


def _stand_ins(module: Any) -> None:
    """Replace odctl and the Kafka sink, as the tests of the examples do."""
    from fastmcp.client.transports import StdioTransport
    from odctl_stand_in import Odctl
    from pydantic_ai.mcp import MCPToolset

    if hasattr(module, "odctl"):
        module.odctl.client = MCPToolset(Odctl().server).client
    shop = Path(module.__file__).parent / "shop_kafka.yaml"
    if shop.exists():
        folder = Path(tempfile.mkdtemp(prefix="shop-"))
        (folder / shop.name).write_text(shop.read_text().split("egress:")[0])
        transport = StdioTransport(
            "desflow", ["mcp", "--allow-changes"], cwd=str(folder)
        )
        module.desflow.client = MCPToolset(transport, init_timeout=60).client


WEB = {
    "getting-started": WebScene(_getting_started, ("Which orders are late?",), 400),
    "streaming": WebScene(_streaming, ("Which orders are late?",), 480),
    "tool-card": WebScene(
        _guide("cards-and-widgets"),
        ("Which orders are late?", "Which has waited longest?"),
        720,
    ),
    "approval": WebScene(_guide("approvals"), ("Cancel order 1042.", "Approve"), 530),
    "conversations": WebScene(
        _conversations,
        (
            "Which orders are late?",
            Typed("Is order 1042 late too?"),
            "New conversation",
        ),
        480,
        width=900,
    ),
    "messages": WebScene(
        _messages,
        (
            "Which orders are late?",
            Typed("Which is the oldest?"),
            "Edit",
            Typed(" And last week?"),
        ),
        560,
        during="Which orders are late?",
    ),
    "front-end-tool": WebScene(
        _guide("front-end-tools"), ("Print the label of order 1042.", "Approve"), 530
    ),
    "shared-state": WebScene(
        _guide("shared-state"), ("Which orders are late?", "Cancel order 1042"), 620
    ),
    "shop-assistant": WebScene(
        _example("shop_assistant", "Shop Assistant"),
        ("Which orders are late? Cancel order 1042.", "Approve"),
        740,
    ),
    "shop-operations": WebScene(
        _example("shop_operations", "Shop Operations"),
        ("Send an hour of orders", "Approve"),
        740,
    ),
    "simulation-agent": WebScene(
        _example("simulation_agent", "Simulation Agent"),
        ("How long does an order wait",),
        740,
    ),
    "local-services-agent": WebScene(
        _example("local_services_agent", "Local Services Agent"),
        ("Is Kafka running?", "Approve"),
        740,
    ),
}


def serve(subject: str) -> None:
    """
    Serve the chat of a scene until the process is stopped.

    Args:
        subject (str): A key of `WEB`.
    """
    sys.path[:0] = [str(REPO), str(REPO / "tests" / "docs")]
    # Some chats keep their conversations in the current folder
    os.chdir(tempfile.mkdtemp(prefix="pictures-"))
    from ag_ui_kit import web

    agent, options = WEB[subject].chat()
    web.run(agent, **options, port=_PAGE_PORT, show=False)


# --------------------------------------------------------------------------- Browser

_FIND = """
    const text = %s;
    const button = [...document.querySelectorAll(":is(.agk-history, .agk-chat) button")].find(
      (b) => (b.ariaLabel === text || (b.querySelector('.block') || b).innerText.replace(/\\s+/g, " ").trim().startsWith(text))
        && b.getClientRects().length);
"""
# A ring grows on the button, so that the reader sees what is pressed
_POINT = f"""(() => {{ {_FIND}
    if (!button) return false;
    const box = button.getBoundingClientRect();
    const ring = document.createElement("div");
    ring.id = "pressed";
    ring.style.cssText = `position:fixed;z-index:9999;width:28px;height:28px;
      border-radius:50%%;background:#f59e0b66;border:2px solid #b45309;
      box-shadow:0 0 0 2px #fff;
      left:${{box.x + Math.min(box.width / 2, 120) - 14}}px;
      top:${{box.y + box.height / 2 - 14}}px`;
    document.body.append(ring);
    return [box.x + box.width / 2, box.y + box.height / 2];
}})()"""
_PRESS = f"""(() => {{ {_FIND}
    document.getElementById("pressed").remove();
    button.click();
}})()"""
# The box of a message that is being changed, or the message box
_FOCUS = """(() => {
    const box = document.querySelector(".agk-edit textarea, .agk-composer textarea");
    box.focus();
    box.setSelectionRange(box.value.length, box.value.length);
})()"""
_STYLE = """(() => {
    const style = document.createElement("style");
    style.textContent = "* { caret-color: transparent !important }";
    document.head.append(style);
    return Boolean(document.querySelector(".agk-chat .agk-suggestion"));
})()"""
_RESTS = """(() => {
    const names = [...document.querySelectorAll(".agk-chat button")]
      .filter((b) => b.getClientRects().length).map((b) => b.ariaLabel || b.innerText.trim());
    return !names.includes("Stop") || names.includes("Approve");
})()"""


class Browser:
    """A Chrome without a window, reached over its DevTools address."""

    def __init__(self, socket: Any) -> None:
        self._socket = socket
        self._numbers = count(1)
        self._waiting: dict[int, asyncio.Future[dict[str, Any]]] = {}

    async def listen(self) -> None:
        """Give each answer of Chrome to the call that waits for it."""
        async for text in self._socket:
            message = json.loads(text)
            if waiting := self._waiting.pop(message.get("id"), None):
                waiting.set_result(message)

    async def call(self, method: str, **params: Any) -> dict[str, Any]:
        """
        Call a method of the DevTools protocol.

        Args:
            method (str): The name of the method.
            **params (Any): Its parameters.

        Returns:
            dict[str, Any]: The result.
        """
        number = next(self._numbers)
        answer = self._waiting[number] = asyncio.get_running_loop().create_future()
        message = {"id": number, "method": method, "params": params}
        await self._socket.send(json.dumps(message))
        return (await asyncio.wait_for(answer, 30))["result"]

    async def run(self, script: str) -> Any:
        """
        Run JavaScript in the page.

        Args:
            script (str): An expression.

        Returns:
            Any: Its value.
        """
        answer = await self.call(
            "Runtime.evaluate", expression=script, returnByValue=True
        )
        if "exceptionDetails" in answer:
            raise RuntimeError(answer["exceptionDetails"])
        return answer["result"].get("value")

    async def until(self, script: str, seconds: float = 60) -> None:
        """
        Wait until an expression is true.

        Args:
            script (str): The expression.
            seconds (float): The longest wait.
        """
        async with asyncio.timeout(seconds):
            while not await self.run(script):
                await asyncio.sleep(0.05)

    async def picture(self) -> Image.Image:
        """
        Take a picture of the window.

        Returns:
            Image.Image: The picture.
        """
        shot = await self.call("Page.captureScreenshot", format="png")
        data = io.BytesIO(base64.b64decode(shot["data"]))
        return Image.open(data).convert("RGB")


@asynccontextmanager
async def browser(width: int, height: int) -> AsyncIterator[Browser]:
    """
    Start Chrome with a window of a size, and stop it at the end.

    Args:
        width (int): The width in pixels of the page.
        height (int): The height in pixels of the page.

    Yields:
        Browser: The browser, on an empty page.
    """
    import websockets

    chrome = shutil.which("google-chrome") or (
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    )
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        process = subprocess.Popen(  # noqa: ASYNC220
            [
                chrome,
                "--headless",
                "--disable-gpu",
                "--no-first-run",
                "--hide-scrollbars",
                f"--remote-debugging-port={_CHROME_PORT}",
                f"--user-data-dir={profile}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            tabs = json.loads(await _fetch(f"http://127.0.0.1:{_CHROME_PORT}/json"))
            page = next(tab for tab in tabs if tab["type"] == "page")
            address = page["webSocketDebuggerUrl"]
            async with websockets.connect(address, max_size=None) as socket:
                found = Browser(socket)
                listener = asyncio.create_task(found.listen())
                await found.call(
                    "Emulation.setDeviceMetricsOverride",
                    width=width,
                    height=height,
                    deviceScaleFactor=SCALE,
                    mobile=False,
                )
                light = {"name": "prefers-color-scheme", "value": "light"}
                # Without the moving dots, a GIF holds only what the chat does
                still = {"name": "prefers-reduced-motion", "value": "reduce"}
                await found.call("Emulation.setEmulatedMedia", features=[light, still])
                yield found
                listener.cancel()
        finally:
            process.terminate()
            process.wait()


async def _fetch(address: str) -> bytes:
    """Read an address of this computer, as soon as something listens on it."""
    for _ in range(300):
        try:
            return await asyncio.to_thread(
                lambda: urllib.request.urlopen(address).read()
            )
        except OSError:
            await asyncio.sleep(0.2)
    raise TimeoutError(address)


async def _press(page: Browser, text: str) -> None:
    """Move the pointer to a button, show a ring there, and press it."""
    script = _POINT % json.dumps(text)
    async with asyncio.timeout(60):
        while not (place := await page.run(script)):
            await asyncio.sleep(0.05)
    x, y = place
    await page.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
    await asyncio.sleep(0.6)
    await page.run(_PRESS % json.dumps(text))


async def _type(page: Browser, text: str) -> None:
    """Type a text as a user does, and press Enter."""
    await page.run(_FOCUS)
    for letter in text:
        await page.call("Input.insertText", text=letter)
        await asyncio.sleep(0.03)
    await asyncio.sleep(0.4)
    enter = {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13}
    await page.call("Input.dispatchKeyEvent", type="keyDown", text="\r", **enter)
    await page.call("Input.dispatchKeyEvent", type="keyUp", **enter)


async def record_web(subject: str) -> list[Frame]:
    """
    Press the buttons of a scene, and take pictures until the agent has answered.

    Args:
        subject (str): A key of `WEB`.

    Returns:
        list[Frame]: The pictures with their times.
    """
    scene = WEB[subject]
    server = subprocess.Popen(  # noqa: ASYNC220
        [sys.executable, __file__, "--serve", subject], stdout=subprocess.DEVNULL
    )
    try:
        address = f"http://127.0.0.1:{_PAGE_PORT}"
        await _fetch(address)
        async with browser(scene.width, scene.height) as page:
            await page.call("Page.navigate", url=address)
            await page.until(_STYLE)
            await asyncio.sleep(1)
            frames: list[Frame] = []
            ended = asyncio.Event()

            async def watch() -> None:
                while not ended.is_set():
                    at = time.monotonic()
                    frames.append((await page.picture(), at))
                    await asyncio.sleep(max(0, at + 0.12 - time.monotonic()))

            watcher = asyncio.create_task(watch())
            is_done = True
            for step in scene.presses:
                await asyncio.sleep(1.3 if is_done else 0)
                if isinstance(step, Typed):
                    await _type(page, step.text)
                else:
                    await _press(page, step)
                await asyncio.sleep(0.5)
                is_done = step != scene.during
                if is_done:
                    await page.until(_RESTS)
            await asyncio.sleep(0.7)
            ended.set()
            await watcher
            frames.append((await page.picture(), time.monotonic()))
            return frames
    finally:
        server.terminate()
        server.wait()


# ------------------------------------------------------------------- Terminal scenes


@dataclass(frozen=True)
class TerminalScene:
    """A chat in the terminal, and the buttons that a user presses in it."""

    chat: Callable[[], tuple[Any, dict[str, Any]]]
    presses: tuple[str, ...]
    rows: int


_COLUMNS = 76
TERMINAL = {
    "getting-started": TerminalScene(_getting_started, ("Which orders are late?",), 18),
    "streaming": TerminalScene(_streaming, ("Which orders are late?",), 22),
    "tool-card": TerminalScene(
        _guide("cards-and-widgets"),
        ("Which orders are late?", "Which has waited longest?"),
        29,
    ),
    "approval": TerminalScene(
        _guide("approvals"), ("Cancel order 1042.", "Approve"), 24
    ),
    "front-end-tool": TerminalScene(
        _guide("front-end-tools"), ("Print the label of order 1042.", "Approve"), 24
    ),
    "shared-state": TerminalScene(
        _guide("shared-state"), ("Which orders are late?", "Cancel order 1042"), 27
    ),
    "shop-assistant": TerminalScene(
        _example("shop_assistant", "Shop Assistant", "terminal"),
        ("Which orders are late? Cancel order 1042.", "Approve"),
        36,
    ),
    "shop-operations": TerminalScene(
        _example("shop_operations", "Shop Operations", "terminal"),
        ("Send an hour of orders", "Approve"),
        36,
    ),
    "simulation-agent": TerminalScene(
        _example("simulation_agent", "Simulation Agent", "terminal"),
        ("How long does an order wait",),
        36,
    ),
    "local-services-agent": TerminalScene(
        _example("local_services_agent", "Local Services Agent", "terminal"),
        ("Is Kafka running?", "Approve"),
        36,
    ),
}


async def _screens(subject: str) -> list[tuple[str, float]]:
    """Press the buttons of a scene, and keep each screen as SVG with its time."""
    from textual.widgets import Button, TextArea

    from ag_ui_kit.terminal import ChatApp

    scene = TERMINAL[subject]
    agent, options = scene.chat()
    if isinstance(agent, str):
        await asyncio.sleep(1)  # the agent starts in a thread
    app = ChatApp(agent, **options)
    screens: list[tuple[str, float]] = []

    def button(text: str) -> Button | None:
        for found in app.query(Button):
            label = str(found.label).removeprefix("› ")
            if label.startswith(text) and not found.disabled:
                return found
        return None

    async with app.run_test(size=(_COLUMNS, scene.rows)) as pilot:
        for box in app.query(TextArea):
            box.cursor_blink = False
        await pilot.pause(0.5)
        ended = asyncio.Event()

        async def watch() -> None:
            while not ended.is_set():
                at = time.monotonic()
                screens.append((app.export_screenshot(simplify=True), at))
                await asyncio.sleep(max(0, at + 0.12 - time.monotonic()))

        watcher = asyncio.create_task(watch())
        for text in scene.presses:
            await asyncio.sleep(1.3)
            async with asyncio.timeout(60):
                while (found := button(text)) is None:
                    await asyncio.sleep(0.05)
            found.focus()
            await asyncio.sleep(0.9)
            await pilot.press("enter")
            await asyncio.sleep(0.5)
            async with asyncio.timeout(60):
                while app.session.status == "running":
                    await asyncio.sleep(0.05)
        await asyncio.sleep(0.7)
        ended.set()
        await watcher
        screens.append((app.export_screenshot(simplify=True), time.monotonic()))
    return screens


async def record_terminal(subject: str) -> list[Frame]:
    """
    Run a scene in a Textual app, and draw its screens.

    Args:
        subject (str): A key of `TERMINAL`.

    Returns:
        list[Frame]: The pictures with their times.
    """
    sys.path[:0] = [str(REPO), str(REPO / "tests" / "docs")]
    kept: list[tuple[str, float]] = []
    for screen, at in await _screens(subject):
        # Rich numbers the styles anew each time, and would load a font from the network
        svg = re.sub(r"terminal-\d+", "terminal", screen)
        svg = re.sub(r"@font-face \{.*?\}", "", svg, flags=re.DOTALL)
        svg = svg.replace("Fira Code, monospace", "Menlo, DejaVu Sans Mono, monospace")
        if not kept or svg != kept[-1][0]:
            kept.append((svg, at))
    box = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', kept[0][0])
    assert box
    height = round(float(box[2]) * WIDTH / float(box[1]))
    async with browser(WIDTH, height) as page:
        await page.run('document.body.style.margin = "0"')
        frames: list[Frame] = []
        for svg, at in kept:
            await page.run(f"document.body.innerHTML = {json.dumps(svg)}; 0")
            frames.append((await page.picture(), at))
    return frames


def main(names: list[str]) -> None:
    """
    Record the named pictures, or all of them.

    Args:
        names (list[str]): Such as `approval-web`; empty for every picture.
    """
    scenes: dict[str, tuple[Callable[..., Any], str]] = {
        f"{subject}-web": (record_web, subject) for subject in WEB
    }
    scenes |= {
        f"{subject}-terminal": (record_terminal, subject) for subject in TERMINAL
    }
    if unknown := set(names) - set(scenes):
        sys.exit(f"no such picture: {', '.join(sorted(unknown))}")
    for name in names or scenes:
        record, subject = scenes[name]
        save(name, asyncio.run(record(subject)))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--serve"]:
        serve(sys.argv[2])
    else:
        main(sys.argv[1:])
