"""Record the moving pictures of the docs from chats that really run.

    uv run --all-extras --with pillow python scripts/moving_pictures.py [name ...]

Each name, such as `approval-web`, becomes `docs/assets/moving/<name>.gif`, with its
last frame beside it as `<name>.png`. `terminal-own-style` and the names in `STILLS` are
still pictures, in `docs/assets/images`. Without a name, every picture is recorded. The
answers come from scripts, so no language model and no Docker is needed. Every picture
needs Google Chrome.

The images are committed, so the docs build does not need this script.
"""

import asyncio
import base64
import contextlib
import io
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from collections import Counter
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from itertools import count, pairwise
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from PIL import Image, ImageChops  # type: ignore[import-not-found]

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "docs" / "assets" / "moving"
IMAGES = REPO / "docs" / "assets" / "images"
STILL = IMAGES / "terminal-own-style.png"
MAX_BYTES = 300_000
MAX_SECONDS = 15
# The docs show a picture at most 757 pixels wide
WIDTH = 740
SCALE = 2
_COLOURS = {"web": 128, "terminal": 6}
_LAST_PAUSE = 3.0
_LONGEST_PAUSE = 1.5
# Another first port lets two copies of the repository record at the same time
_PAGE_PORT = int(os.environ.get("PICTURES_PORT", "8151"))
_CHROME_PORT = _PAGE_PORT + 1
_AGENT_PORTS = count(_PAGE_PORT + 2)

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
    kept = _calm(kept)
    times = [at for _, at in kept]
    pauses = [min(b - a, _LONGEST_PAUSE) for a, b in pairwise(times)] + [_LAST_PAUSE]
    images = [image for image, _ in kept]
    OUT.mkdir(exist_ok=True)
    target = OUT / f"{name}.gif"
    colours, size = _COLOURS[name.rpartition("-")[2]], MAX_BYTES + 1
    # A long scene keeps its size with fewer shades between its colours
    while size > MAX_BYTES and colours > 2:
        palette = _palette(images, colours)
        drawn = [
            image.quantize(palette=palette, dither=Image.Dither.NONE)
            for image in images
        ]
        drawn[0].save(
            target,
            save_all=True,
            append_images=drawn[1:],
            duration=[max(20, round(pause * 1000)) for pause in pauses],
            loop=0,
            optimize=True,
        )
        size = target.stat().st_size
        colours //= 2
    drawn[-1].save(target.with_suffix(".png"), optimize=True)
    seconds = sum(pauses)
    print(
        f"{target.name}: {size:,} bytes, {seconds:.1f} s, {len(drawn)} frames, "
        f"{colours * 2} shades"
    )
    if size > MAX_BYTES or seconds > MAX_SECONDS:
        sys.exit(f"{name} may have {MAX_BYTES:,} bytes and {MAX_SECONDS} s")


def _calm(frames: list[Frame]) -> list[Frame]:
    """
    Leave out the steps of a page that moves.

    When the chat scrolls, each step is a whole new picture that nobody can read.

    Args:
        frames (list[Frame]): The pictures with their times.

    Returns:
        list[Frame]: The pictures that stay, or that change only in a small part.
    """
    kept = frames[:1]
    for (image, at), (following, until) in pairwise(frames[1:]):
        box = ImageChops.difference(image, following).getbbox() or (0, 0, 0, 0)
        changed = (box[2] - box[0]) * (box[3] - box[1])
        if until - at > 0.3 or changed < image.width * image.height / 8:
            kept.append((image, at))
    return [*kept, *frames[1:][-1:]]


def _palette(images: list[Image.Image], colours: int) -> Image.Image:
    """Choose one set of colours, so that a colour never changes between frames."""
    some = [*images[:: max(1, len(images) // 8)], images[-1]]
    width, height = some[0].size
    sheet = Image.new("RGB", (width, height * len(some)))
    for row, image in enumerate(some):
        sheet.paste(image, (0, row * height))
    # The mean of a group of colours stands for all of them, which would make a small
    # coloured word grey, so the most frequent colours stay as they are
    amounts: Counter[tuple[int, int, int]] = Counter()
    for image in images:
        for amount, colour in image.getcolors(width * height):
            amounts[colour] = max(amounts[colour], amount)
    clear = [c for c, _ in amounts.most_common() if max(c) - min(c) > 60][:40]
    exact = [c for c, _ in amounts.most_common(24)] + clear
    mixed = sheet.quantize(colours).getpalette()[: colours * 3]
    palette = Image.new("P", (1, 1))
    palette.putpalette([part for colour in exact for part in colour] + mixed)
    return palette


# ------------------------------------------------------------------------ Web scenes


@dataclass(frozen=True)
class Typed:
    """A text that the user types into the box with the cursor, and sends with Enter."""

    text: str


@dataclass(frozen=True)
class Filled:
    """A text that the user types into a box of a card."""

    label: str
    text: str


@dataclass(frozen=True)
class Searched:
    """A text that the user types into the box above the list of conversations."""

    text: str


@dataclass(frozen=True)
class Dropped:
    """A file that the user drops on the message box."""

    file: Path


@dataclass(frozen=True)
class Inside:
    """A point in the page of an agent, whose frame lets no script look for a button."""

    x: int
    y: int


@dataclass(frozen=True)
class WebScene:
    """A chat in the browser, and the buttons that a user presses in it."""

    chat: Callable[[], tuple[Any, dict[str, Any]]]
    # A text is the button to press. After `during`, the next step does not wait for the
    # answer.
    presses: tuple[str | Typed | Filled | Searched | Dropped | Inside, ...]
    height: int
    width: int = WIDTH
    during: str = ""
    before: str = "1"
    """JavaScript that prepares the page."""
    dark: bool = False
    path: str = ""
    """The page to open, when it is not the first one."""
    pause: float = 1.3
    """The seconds to read an answer before the next step."""
    scale: int = SCALE
    """The pixels of the picture for each pixel of the page, 1 for a wide page."""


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


def _messages(delay: float = 0.1) -> tuple[Any, dict[str, Any]]:
    from ag_ui_kit import ScriptedAgent
    from ag_ui_kit.client.scripted import say

    def answer(run_input: Any) -> Any:
        asked = run_input.messages[-1].content
        if "week" in asked:
            return say("One order was late last week, **1037**.")
        if "oldest" in asked:
            return say("Order **1042**, from five days ago.")
        return say(_ANSWER.partition("\n\nOrder")[0])

    agent = ScriptedAgent([answer], repeat=True, delay=delay)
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
    module.agent._delay = 0.07
    return module.agent, {**module.options, "conversations": store}


def _background() -> tuple[Any, dict[str, Any]]:
    """Take a slow agent, and a file with one earlier conversation."""
    from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent
    from ag_ui_kit.client.scripted import say

    def answer(run_input: Any) -> Any:
        if "late" in run_input.messages[-1].content:
            return say(_ANSWER)
        return say("The wool scarf sold best this week, 38 times.")

    agent = ScriptedAgent([answer], repeat=True)
    store = ConversationStore(Path(tempfile.mkdtemp(prefix="chats-")) / "chats.db")
    first = ChatSession(agent, conversations=store)
    asyncio.run(first.send("What sold best this week?"))
    agent._delay = 0.2
    return agent, {
        "title": "Shop Assistant",
        "conversations": store,
        "suggestions": ["Which orders are late?"],
    }


def _ratings() -> tuple[Any, dict[str, Any]]:
    agent, options = _streaming()
    rated = {"times": True, "on_rating": lambda message, session: None}
    return agent, options | rated


def _getting_started() -> tuple[Any, dict[str, Any]]:
    from snippet_runs import example

    address = _serve_agent(example("getting-started", "agent"))
    options = {"title": "Shop Assistant", "suggestions": ["Which orders are late?"]}
    return address, options


def _serve_agent(module: Any) -> str:
    """Serve the app of a file in a thread of this process, and return its address."""
    import uvicorn

    port = next(_AGENT_PORTS)
    config = uvicorn.Config(module.app, port=port, log_level="warning")
    threading.Thread(target=uvicorn.Server(config).run, daemon=True).start()
    return f"http://127.0.0.1:{port}"


def _guide(
    topic: str, name: str = "example", delay: float = 0.15
) -> Callable[[], tuple[Any, dict[str, Any]]]:
    """Take the chat of a guide, slowly enough to follow."""

    def chat() -> tuple[Any, dict[str, Any]]:
        from snippet_runs import example

        module = example(topic, name)
        module.agent._delay = delay
        return module.agent, module.options

    return chat


def _several_agents(delay: float) -> Callable[[], tuple[Any, dict[str, Any]]]:
    def chat() -> tuple[Any, dict[str, Any]]:
        from snippet_runs import example

        module = example("several-agents")
        module.operations._delay = delay
        return module.agents, module.options

    return chat


def _agent_interfaces() -> tuple[Any, dict[str, Any]]:
    from snippet_runs import example

    module = example("agent-interfaces")
    options = {
        "title": "Shop Assistant",
        "suggestions": ["I want to return order 1042."],
        "a2ui": module.interfaces,
    }
    return module.agent, options


def _widget_catalog() -> tuple[Any, dict[str, Any]]:
    from snippet_runs import example

    module = example("widget-catalog")
    options = {
        "title": "Shop Operations",
        "suggestions": ["How many packers do we need tomorrow?"],
        "a2ui": module.interfaces,
    }
    return module.agent, options


def _approval_card() -> tuple[Any, dict[str, Any]]:
    from snippet_runs import example

    module = example("approvals", "agent_card")
    return _serve_agent(module), module.options


def _agent_pages() -> tuple[Any, dict[str, Any]]:
    from snippet_runs import example

    module = example("agent-pages")
    options = {
        "title": "Shop Assistant",
        "suggestions": ["Where is order 1042?"],
        "apps": module.apps,
    }
    return module.agent, options


# Chrome without a window has no microphone, so a tone takes its place
_TONE = """navigator.mediaDevices.getUserMedia = async () => {
    const context = new AudioContext();
    const target = context.createMediaStreamDestination();
    const tone = context.createOscillator();
    tone.connect(target);
    tone.start();
    return target.stream;
}; 1"""


def _inspector() -> tuple[Any, dict[str, Any]]:
    from snippet_runs import example

    options = {
        "title": "Shop Assistant",
        "suggestions": ["Which orders are late?", "Cancel order 1042."],
        "inspector": True,
    }
    return example("inspector").agent, options


def _snippet(topic: str, name: str, *options: str) -> Callable[[], Any]:
    """Take the agent of a snippet, and those of its names that are options."""

    def chat() -> tuple[Any, dict[str, Any]]:
        from snippet_runs import example

        module = example(topic, name)
        named = dict(option.split("=") for option in options)
        found = {option: getattr(module, value) for option, value in named.items()}
        return module.agent, {"title": "Shop Assistant", **found}

    return chat


def _support_desk() -> tuple[Any, dict[str, Any]]:
    """Serve the Support Desk without PostgreSQL and a model, as its tests do."""
    from docs_helpers import example_app
    from support_desk_database import filled

    desk = example_app("support_desk")
    folder = Path(tempfile.mkdtemp(prefix="desk-"))
    desk.database._opened = filled(folder / "desk.db")
    desk.database.prepare()
    desk.scripted_model._WORD_DELAY = 0.06
    return _serve_agent(desk.agent), desk.chat.options_for(desk.chat.USER)


def _support_desk_page() -> Any:
    """Serve the page of the Support Desk, and log the customer in at `/enter`."""
    import runpy

    from docs_helpers import app_folder, example_app
    from fastapi.responses import RedirectResponse
    from nicegui import app, ui

    desk = example_app("support_desk")
    desk.chat.AGENT, _ = _support_desk()

    @ui.page("/enter")
    def enter() -> RedirectResponse:
        app.storage.user["name"] = desk.chat.USER
        return RedirectResponse("/")

    run: Any = ui.run
    ui.run = lambda **options: run(**options | {"port": _PAGE_PORT})
    folder = REPO / "examples" / "support_desk"
    with app_folder(folder):
        for name in ("database", "cards", "refund_form", "chat"):
            sys.modules[name] = getattr(desk, name)
        runpy.run_path(str(folder / "web.py"), run_name="__main__")


def _delivery_dispatch() -> tuple[Any, dict[str, Any]]:
    """Serve Delivery Dispatch without PostgreSQL and a model, as its tests do."""
    from ag_ui.core import TextMessageContentEvent
    from dispatch_database import filled
    from docs_helpers import example_app

    day = example_app("delivery_dispatch")
    folder = Path(tempfile.mkdtemp(prefix="dispatch-"))
    day.database._opened = filled(folder / "dispatch.db")
    day.database.prepare()
    day.scripted_model._WORD_DELAY = 0.06
    whole = day.agent.once

    async def slowly(events: Any) -> AsyncIterator[Any]:
        """Send a ready sentence word by word, as a model does."""
        async for event in whole(events):
            if not isinstance(event, TextMessageContentEvent):
                yield event
                continue
            for word in re.findall(r"\S+\s*|\s+", event.delta):
                yield event.model_copy(update={"delta": word})
                await asyncio.sleep(0.06)

    day.agent.once = slowly
    day.cards.AGENT = _serve_agent(day.agent)
    return day.cards.AGENT, day.chat.options


def _delivery_dispatch_page() -> Any:
    """Serve the page of the dispatcher, with its map from OpenStreetMap."""
    import runpy

    from docs_helpers import app_folder, example_app
    from nicegui import ui

    day = example_app("delivery_dispatch")
    _delivery_dispatch()
    run: Any = ui.run
    ui.run = lambda **options: run(**options | {"port": _PAGE_PORT})
    # The page asks the database more often, so that the end shows the new routes
    changed: Any = ui
    timer = changed.timer
    changed.timer = lambda seconds, work, **more: timer(min(seconds, 0.3), work, **more)
    folder = REPO / "examples" / "delivery_dispatch"
    with app_folder(folder):
        for name in ("database", "routes", "cards", "chat"):
            sys.modules[name] = getattr(day, name)
        runpy.run_path(str(folder / "web.py"), run_name="__main__")


_THIRD = "Orders wait too long. Would a third packer help?"
_SAYS = {
    _THIRD: (
        "Yes. With 3 packers, an order waits 2.4 minutes instead of 12.6.",
        ("2.4", "12.6"),
    ),
    "And a fourth?": (
        "No, that hardly changes the wait: 2.1 minutes instead of 2.4.",
        ("2.1", "2.4"),
    ),
    "When is it busiest?": (
        (
            "Most orders come in the hour from 15:00. "
            "The longest wait is in the hour from 17:00."
        ),
        ("15:00", "17:00"),
    ),
}
"""Short answers of the warehouse, each with the figures of the day that it must hold."""


def _warehouse(delay: float) -> tuple[Any, str]:
    """
    Serve the agent of Warehouse Operations without a desflow server and a model.

    Args:
        delay (float): The seconds between two words of an answer.

    Returns:
        tuple[Any, str]: The example, and the address of its agent.
    """
    from docs_helpers import example_app
    from warehouse_database import Warehouse, _graph, _simulated

    example = example_app("warehouse_operations")
    folder = Path(tempfile.mkdtemp(prefix="warehouse-"))
    house = Warehouse(folder / "warehouse.db")
    example.database._opened, example.simulation._server = house.opened, house.client
    for packers in (2, 3, 4):
        _simulated(packers, 30)  # so that the picture does not wait for the days
    _graph()
    script = example.scripted_model
    script._WORD_DELAY = delay

    def short(turn: Any) -> Any:
        found = example.scripted.coordinator(turn)
        if not isinstance(found, str) or turn.question not in _SAYS:
            return found
        words, figures = _SAYS[turn.question]
        assert all(figure in found for figure in figures), found
        return words

    example.agent.agent.model = script.scripted_model(short)
    return example, _serve_agent(example.agent)


def _warehouse_operations() -> tuple[Any, dict[str, Any]]:
    """Serve the chat of the terminal of Warehouse Operations."""
    example, address = _warehouse(0.14)
    example.cards.show_answers()
    return address, {
        "title": "Warehouse Operations",
        "cards": example.cards.cards,
        "actions": example.cards.actions,
        "labels": example.cards.labels,
        "suggestions": [_THIRD],
    }


def _warehouse_operations_page() -> Any:
    """Serve the page of the manager."""
    import runpy

    from docs_helpers import app_folder
    from nicegui import ui

    example, address = _warehouse(0.06)
    changed: Any = ui
    run = changed.run

    def with_agent(**options: Any) -> None:
        sys._getframe(1).f_globals["AGENT"] = address
        run(**options | {"port": _PAGE_PORT})

    changed.run = with_agent
    folder = REPO / "examples" / "warehouse_operations"
    with app_folder(folder):
        for name in ("database", "simulation", "cards"):
            sys.modules[name] = getattr(example, name)
        runpy.run_path(str(folder / "web.py"), run_name="__main__")


# The day with its charts is below the form, and the other views start at the top
_WAREHOUSE_SCROLL = """setInterval(() => {
    const place = document.querySelector(".overflow-auto");
    const hasForm = [...place.querySelectorAll("button")].some((button) =>
        button.innerText.trim() === "Simulate the day" &&
        button.getClientRects().length);
    place.scrollTop = hasForm ? 372 : 0;
}, 50)"""
# Paler streets, so that a change of the map fits into the size of a picture, and the
# length of a voice message before somebody plays it
_DISPATCH: dict[str, Any] = {
    "width": 1100,
    "scale": 1,
    "pause": 1.0,
    "before": """
        document.head.insertAdjacentHTML('beforeend', `<style>.leaflet-tile-pane {
            filter: grayscale(1) contrast(.16) brightness(1.65) !important
        }</style>`);
        new MutationObserver(() => document
            .querySelectorAll('audio[preload=none]')
            .forEach((player) => { player.preload = 'metadata'; player.load(); })
        ).observe(document.body, {childList: true, subtree: true});
        1
    """,
}
# The page of the customer, with the support chat open in its corner
_SHOP: dict[str, Any] = {
    "width": 1000,
    "path": "/enter",
    "before": "document.querySelector('.agk-launcher').click(); 1",
}
WEB = {
    "getting-started": WebScene(_getting_started, ("Which orders are late?",), 400),
    "streaming": WebScene(_streaming, ("Which orders are late?",), 480),
    "tool-card": WebScene(
        _guide("cards-and-widgets"),
        ("Which orders are late?", "Chart", "Which has waited longest?"),
        720,
    ),
    "card-form": WebScene(
        _guide("cards-and-widgets", "action"),
        (
            "Show order 1042.",
            "The customer called",
            Filled("Note", "Ring twice"),
            "Save",
        ),
        560,
    ),
    "approval": WebScene(_guide("approvals"), ("Cancel order 1042.", "Approve"), 530),
    "approval-card": WebScene(_approval_card, ("Cancel order 1042.", "Voucher"), 620),
    "catalog-functions": WebScene(
        _guide("catalog-functions"), ("Show the scarves.", "Order"), 560
    ),
    "agent-pages-packing": WebScene(
        _guide("agent-pages", "packing"),
        (
            "Pack order 1042.",
            Inside(23, 34),
            Inside(23, 69),
            "What is packed?",
            Inside(170, 145),
        ),
        700,
    ),
    "conversations": WebScene(
        _conversations,
        (
            "Which orders are late?",
            Typed("Is 1042 late?"),
            Searched("wool"),
            "More: What sold best this week?",
            "Pin",
        ),
        480,
        width=900,
        pause=1.1,
    ),
    "background": WebScene(
        _background,
        ("Which orders are late?", "What sold best this week?", "Which orders"),
        480,
        width=900,
        during="Which orders are late?",
    ),
    "ratings": WebScene(
        _ratings,
        ("Which orders are late?", "Bad answer", Typed("Order 1044 is missing.")),
        520,
    ),
    "several-agents": WebScene(
        _several_agents(0.05),
        ("Shop Assistant", "Operations", "Why is the shop slow?", "Services: done"),
        560,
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
    "attachments": WebScene(
        _snippet("attachments", "example", "attachments=photos"),
        (
            Dropped(REPO / "docs" / "snippets" / "attachments" / "parcel.png"),
            Typed("My parcel arrived like this."),
        ),
        540,
    ),
    "agent-interfaces": WebScene(
        _agent_interfaces,
        (
            "I want to return order 1042.",
            "Refund",
            "Form",
            Filled("What happened?", "The box is wet"),
            "Send the return",
        ),
        760,
    ),
    "agent-pages": WebScene(
        _agent_pages,
        ("Where is order 1042?", Inside(50, 118), Inside(180, 118), "Send"),
        620,
    ),
    "inspector": WebScene(
        _inspector,
        ("Which orders are late?", "Inspector", "Cancel order 1042."),
        560,
        width=1100,
    ),
    "settings": WebScene(
        _guide("web-channel", "settings", 0.05),
        ("Settings: Fast", "Thorough", "Save", "Which orders are late?"),
        540,
    ),
    "usage": WebScene(
        _guide("web-channel", "usage", 0.05), ("Which orders are late?",), 420
    ),
    "voice": WebScene(
        _snippet("web-channel", "voice", "voice=voice"),
        ("Speak a message", "Finish speaking", "Send"),
        480,
        before=_TONE,
    ),
    "commands": WebScene(
        _snippet("web-channel", "commands", "commands=commands", "suggestions=suggest"),
        (Typed("/"), Typed("Main Street"), "Where are the parcels?"),
        480,
    ),
    "front-end-tool": WebScene(
        _guide("front-end-tools"), ("Print the label of order 1042.", "Approve"), 530
    ),
    "shared-state": WebScene(
        _guide("shared-state"), ("Which orders are late?", "Cancel order 1042"), 660
    ),
    "shared-state-steps": WebScene(
        _guide("shared-state", "progress", 0.4), ("Send order 1042 again.",), 480
    ),
    "support-desk": WebScene(
        _support_desk_page,
        (
            "Where is my order?",
            Typed(
                "I ordered the shirt twice by mistake. Can I still cancel the second one?"
            ),
            "Yes, please",
        ),
        730,
        pause=1.0,
        **_SHOP,
    ),
    "support-desk-refund": WebScene(
        _support_desk_page,
        (
            Dropped(REPO / "examples" / "support_desk" / "photos" / "wool-scarf.png"),
            Typed("My scarf arrived with a hole in it."),
            "Damaged",
            "Keep it",
            "I agree",
            "Send",
        ),
        640,
        pause=0.1,
        **_SHOP,
    ),
    "support-desk-swap": WebScene(
        _support_desk_page,
        (
            Typed("Can I swap my scarf for something else?"),
            "Choose",
            "Yes, please",
        ),
        640,
        pause=1.0,
        **_SHOP,
    ),
    "delivery-dispatch": WebScene(
        _delivery_dispatch_page,
        (
            Typed("Van 3 broke down. Who can take its stops?"),
            "Move the stops",
            "Yes, please",
        ),
        640,
        **_DISPATCH,
    ),
    "delivery-dispatch-media": WebScene(
        _delivery_dispatch_page,
        (
            Typed("What did the driver say about the bakery stop?"),
            Typed("How are the drivers doing?"),
        ),
        700,
        **_DISPATCH,
    ),
    "warehouse-operations": WebScene(
        _warehouse_operations_page,
        (_THIRD, Typed("And a fourth?"), "When is it busiest?"),
        700,
        width=1100,
        before=_WAREHOUSE_SCROLL,
        pause=1.0,
        scale=1,
    ),
}


def _shop_page() -> Any:
    """Serve the page of the Web Channel guide, which has the chat inside."""
    import runpy

    from nicegui import ui

    run: Any = ui.run
    # Without `reload`, the call returns only when the page is stopped
    changed = {"port": _PAGE_PORT, "show": False, "reload": False}
    ui.run = lambda **options: run(**options | changed)
    file = REPO / "docs" / "snippets" / "web-channel" / "example.py"
    runpy.run_path(str(file), run_name="__main__")


def _from_settings() -> Any:
    """Serve what the Docker image serves, which is the command `ag-ui-kit serve`."""
    from docs_helpers import load
    from scripted_model import scripted_model

    from ag_ui_kit.cli import app as command

    module = load("shop_agent", REPO / "docker" / "shop_agent.py")
    folder = REPO / "tests" / "docs" / "scripts"
    script = load("script_of_shop", folder / "shop_agent.py")
    module.agent.model = scripted_model(script.answer)
    address = _serve_agent(module)
    options = ["--title", "Shop Assistant", "--conversations", "chats.db"]
    command(["serve", address, *options, "--port", str(_PAGE_PORT)])


def _own_style(is_plain: bool) -> Callable[[], tuple[Any, dict[str, Any]]]:
    """Take the chat of Theme and Icons, with the style of the shop or without."""

    def chat() -> tuple[Any, dict[str, Any]]:
        from snippet_runs import example

        module = example("theme-and-layout")
        options: dict[str, Any] = {
            "title": "Main Street Shop",
            "suggestions": ["Cancel order 1042."],
        }
        if not is_plain:
            options |= {
                "theme": module.theme,
                "brand": module.brand,
                "labels": module.labels,
                "parts": {"footer": module.footer},
            }
        return module.agent, options

    return chat


_CANCEL = ("Cancel order 1042.",)


def _one(
    page: Callable[[], Any], message: str, height: int, **options: Any
) -> WebScene:
    """Send one message in the page of an example."""
    return WebScene(page, (Typed(message),), height, **options)


def _desk(message: str) -> WebScene:
    """Send one message in the support chat, as wide as on a phone."""
    return _one(_support_desk_page, message, 760, **_SHOP | {"width": 400})


def _day(message: str) -> WebScene:
    """Send one message in the page of the warehouse."""
    return _one(
        _warehouse_operations_page,
        message,
        760,
        width=1100,
        before=_WAREHOUSE_SCROLL,
    )


def _vans(message: str) -> WebScene:
    """Send one message in the page of the dispatcher, and show a frame of a film."""
    return _one(
        _delivery_dispatch_page,
        message,
        760,
        width=1100,
        before="""
            new MutationObserver(() => document
                .querySelectorAll('video[preload=none]')
                .forEach((film) => {
                    film.preload = 'auto';
                    film.src = (film.currentSrc || film.src).split('#')[0] + '#t=3';
                    film.load();
                })
            ).observe(document.body, {childList: true, subtree: true});
            1
        """,
        pause=2.0,
    )


# The parts of each still picture, from left to right and then down, in two columns
STILLS = {
    "web-channel": {
        "web-channel": WebScene(_shop_page, ("What happened to the orders",), 780)
    },
    "run-in-docker": {
        "run-in-docker": WebScene(
            _from_settings,
            (Typed("Which orders are late? Cancel order 1042."),),
            600,
            width=960,
        )
    },
    "widget-catalog": {
        "widget-catalog": WebScene(_widget_catalog, ("How many packers",), 860)
    },
    "support-desk-returns": {
        "desk-returns": _desk("How do returns work?"),
        "desk-voucher": _desk("I have a voucher."),
    },
    "support-desk-review": {
        "desk-review": _desk("The scarves arrived, thank you!"),
        "desk-spent": _desk("How much have I spent?"),
    },
    "warehouse-operations-overload": {
        "day-overload": _day("One packer is ill tomorrow. What happens?")
    },
    "warehouse-operations-time": {"day-time": _day("Where does the time go?")},
    "warehouse-operations-model": {"day-model": _day("How does the simulation work?")},
    "warehouse-operations-form": {
        "day-form": _day("Let me choose the numbers myself.")
    },
    "delivery-dispatch-late": {"vans-late": _vans("Which deliveries are late?")},
    "delivery-dispatch-van": {"vans-one": _vans("Where is van 3?")},
    "delivery-dispatch-booking": {
        "vans-booking": _vans("Move the Miller delivery to tomorrow afternoon.")
    },
    "delivery-dispatch-film": {"vans-film": _vans("How do I unload at the clinic?")},
    "delivery-dispatch-delays": {"vans-delays": _vans("Are we falling behind?")},
    "web-own-style": {
        "own-light": WebScene(_own_style(False), _CANCEL, 480, width=400),
        "own-dark": WebScene(_own_style(False), _CANCEL, 480, width=400, dark=True),
        "plain-light": WebScene(_own_style(True), _CANCEL, 480, width=400),
        "plain-dark": WebScene(_own_style(True), _CANCEL, 480, width=400, dark=True),
    },
}


def _scene(subject: str) -> WebScene:
    """Find a scene of a moving picture, or of a part of a still one."""
    return WEB.get(subject) or next(
        parts[subject] for parts in STILLS.values() if subject in parts
    )


def serve(subject: str) -> None:
    """
    Serve the chat of a scene until the process is stopped.

    Args:
        subject (str): A key of `WEB`, or the name of a part in `STILLS`.
    """
    sys.path[:0] = [str(REPO), str(REPO / "tests" / "docs")]
    # Some chats keep their conversations in the current folder
    os.chdir(tempfile.mkdtemp(prefix="pictures-"))
    from ag_ui_kit import web

    # The two that serve a page themselves do not return
    agent, options = _scene(subject).chat()
    web.run(agent, **options, port=_PAGE_PORT, show=False)


# --------------------------------------------------------------------------- Browser

_FIND = """
    const text = %s;
    const button = [...document.querySelectorAll(":is(.agk-history, .agk-chat) button, .agk-chat .agk-call-line, .agk-chat .agk-check, .agk-chat [role=tab], .agk-agents .q-field__control, .q-menu .q-item")].find(
      (b) => (b.ariaLabel === text || (b.querySelector('.block, .agk-call-name') || b).innerText.replace(/\\s+/g, " ").trim().startsWith(text))
        && b.getClientRects().length);
"""
_POINT = f"""(() => {{ {_FIND}
    if (!button) return false;
    const box = button.getBoundingClientRect();
    return [box.x + box.width / 2, box.y + box.height / 2];
}})()"""
_PRESS = f"""(() => {{ {_FIND}
    button.click();
}})()"""
# A point in the last page of an agent
_INSIDE = """(() => {
    const frame = [...document.querySelectorAll(".agk-app iframe")].at(-1);
    if (!frame) return false;
    const box = frame.getBoundingClientRect();
    return [box.x + %d, box.y + %d];
})()"""
# The box for a comment, that of a message that is being changed, or the message box
_FOCUS = """(() => {
    const places = ".agk-comment-box input, .agk-edit textarea, .agk-composer textarea";
    const box = document.querySelector(places);
    box.focus();
    box.setSelectionRange(box.value.length, box.value.length);
})()"""
# One event of dropping a file, on the box
_DROP = """(() => {
    const [kind, name, type, data] = %s;
    const bytes = Uint8Array.from(atob(data), (sign) => sign.charCodeAt(0));
    const dataTransfer = new DataTransfer();
    dataTransfer.items.add(new File([bytes], name, { type }));
    const box = document.querySelector(".agk-composer textarea");
    box.dispatchEvent(new DragEvent(kind, { dataTransfer, bubbles: true, cancelable: true }));
})()"""
_STYLE = """(() => {
    const style = document.createElement("style");
    style.textContent = "* { caret-color: transparent !important }";
    document.head.append(style);
    return Boolean(document.querySelector(".agk-chat .agk-composer textarea"));
})()"""
_RESTS = """(() => {
    const names = [...document.querySelectorAll(".agk-chat button")]
      .filter((b) => b.getClientRects().length).map((b) => b.ariaLabel || b.innerText.trim());
    if (document.querySelector(".agk-mic[aria-busy=true]")) return false;
    // A question waits for the user, and the button Stop stays
    return !names.includes("Stop") || ["Approve", "Cancel", "Yes, please"].some((n) => names.includes(n));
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
        found = await asyncio.wait_for(answer, 30)
        if "error" in found:
            raise RuntimeError(f"{method}: {found['error']['message']}")
        return found["result"]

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
async def browser(
    width: int, height: int, *, dark: bool = False, scale: int = SCALE
) -> AsyncIterator[Browser]:
    """
    Start Chrome with a window of a size, and stop it at the end.

    Args:
        width (int): The width in pixels of the page.
        height (int): The height in pixels of the page.
        dark (bool): Whether the computer of the user is set to dark pages.
        scale (int): The pixels of the picture for each pixel of the page.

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
                "--autoplay-policy=no-user-gesture-required",
                "--no-first-run",
                "--hide-scrollbars",
                # A frame in a process of its own does not follow the override below
                f"--force-device-scale-factor={scale}",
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
                    deviceScaleFactor=scale,
                    mobile=False,
                )
                mode = "dark" if dark else "light"
                colours = {"name": "prefers-color-scheme", "value": mode}
                # Without the moving dots, a GIF holds only what the chat does
                still = {"name": "prefers-reduced-motion", "value": "reduce"}
                await found.call(
                    "Emulation.setEmulatedMedia", features=[colours, still]
                )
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
                lambda: urllib.request.urlopen(address, timeout=10).read()
            )
        except OSError:
            await asyncio.sleep(0.2)
    raise TimeoutError(address)


async def _press(page: Browser, text: str) -> None:
    """Move the pointer to a button, and press it."""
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
    # A long text comes a few letters at a time
    size = 1 + len(text) // 15
    for start in range(0, len(text), size):
        await page.call("Input.insertText", text=text[start : start + size])
        await asyncio.sleep(0.03)
    # Longer when there is a list to read
    await asyncio.sleep(1.4 if text == "/" else 0.4)
    enter = {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13}
    await page.call("Input.dispatchKeyEvent", type="keyDown", text="\r", **enter)
    await page.call("Input.dispatchKeyEvent", type="keyUp", **enter)


async def _fill(page: Browser, label: str, text: str) -> None:
    """Type a text into a box of a card."""
    script = f"""document.getElementById([...document.querySelectorAll(
        ".agk-card label")].find((l) => l.innerText.startsWith({json.dumps(label)}))?.htmlFor)"""
    await page.until(f"Boolean({script})")
    await page.run(f"{script}.focus()")
    for letter in text:
        await page.call("Input.insertText", text=letter)
        await asyncio.sleep(0.05)


async def _search(page: Browser, text: str) -> None:
    """Type a text into the box above the list of conversations."""
    await page.run("document.querySelector('.agk-history-search input').focus()")
    for letter in text:
        await page.call("Input.insertText", text=letter)
        await asyncio.sleep(0.05)
    # The list follows the box after a moment
    await asyncio.sleep(0.4)


async def _drop(page: Browser, file: Path) -> None:
    """Hold a file over the message box, and let it go."""
    data = base64.b64encode(file.read_bytes()).decode()
    for kind, pause in (("dragover", 0.8), ("drop", 1)):
        event = [kind, file.name, mimetypes.guess_type(file)[0], data]
        await page.run(_DROP % json.dumps(event))
        await asyncio.sleep(pause)


async def _click(page: Browser, point: Inside) -> None:
    """Click on a point in the page of an agent."""
    place = await page.run(_INSIDE % (point.x, point.y))
    if not place:
        raise RuntimeError("the chat shows no page of the agent")
    x, y = place
    await asyncio.sleep(0.6)
    for kind in ("mousePressed", "mouseReleased"):
        await page.call(
            "Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1
        )


@asynccontextmanager
async def _watched(page: Browser) -> AsyncIterator[list[Frame]]:
    """Take pictures of the window until the end of the block, and one more there."""
    frames: list[Frame] = []
    ended = asyncio.Event()

    async def watch() -> None:
        while not ended.is_set():
            at = time.monotonic()
            # Chrome takes no picture while one page takes the place of another
            with contextlib.suppress(RuntimeError):
                frames.append((await page.picture(), at))
            await asyncio.sleep(max(0, at + 0.12 - time.monotonic()))

    watcher = asyncio.create_task(watch())
    yield frames
    ended.set()
    await watcher
    frames.append((await page.picture(), time.monotonic()))


async def record_web(subject: str) -> list[Frame]:
    """
    Press the buttons of a scene, and take pictures until the agent has answered.

    Args:
        subject (str): A key of `WEB`, or the name of a part in `STILLS`.

    Returns:
        list[Frame]: The pictures with their times.
    """
    scene = _scene(subject)
    server = subprocess.Popen(  # noqa: ASYNC220
        [sys.executable, __file__, "--serve", subject], stdout=subprocess.DEVNULL
    )
    try:
        address = f"http://127.0.0.1:{_PAGE_PORT}"
        await _fetch(address)
        async with browser(
            scene.width, scene.height, dark=scene.dark, scale=scene.scale
        ) as page:
            await page.call("Page.navigate", url=address + scene.path)
            await page.until(_STYLE)
            await page.run(scene.before)
            await asyncio.sleep(1)
            async with _watched(page) as frames:
                is_done = True
                for step in scene.presses:
                    # The card of a box has been read before the step
                    pause = 0.4 if isinstance(step, Filled) else scene.pause
                    await asyncio.sleep(pause if is_done else 0)
                    if isinstance(step, Typed):
                        await _type(page, step.text)
                    elif isinstance(step, Filled):
                        await _fill(page, step.label, step.text)
                    elif isinstance(step, Searched):
                        await _search(page, step.text)
                    elif isinstance(step, Dropped):
                        await _drop(page, step.file)
                    elif isinstance(step, Inside):
                        await _click(page, step)
                    else:
                        await _press(page, step)
                    await asyncio.sleep(min(0.5, scene.pause))
                    is_done = step != scene.during
                    if is_done:
                        await page.until(_RESTS)
                # A chart draws itself for a second, and a still picture needs its end
                await asyncio.sleep(0.7 if subject in WEB else 2)
            return frames
    finally:
        server.terminate()
        server.wait()


# --------------------------------------------------------------------------- Gallery

# The web page of an example in the gallery: the chat with its scripted model
_GALLERY_APP = """import os, runpy, sys
os.environ["PICTURES_PORT"] = os.environ["WEB_PORT"]
sys.argv = ["moving_pictures.py", "--serve", {subject!r}]
runpy.run_path({script!r}, run_name="__main__")
"""
_GALLERY_ORDER = ("support-desk", "warehouse-operations", "delivery-dispatch")
_IN_APP = """((document) => document ? %s : false)(
    document.querySelector(".agk-shelf-frame iframe")?.contentDocument)"""
_LINK = """(() => {
    const place = document.querySelector(%s);
    if (!place) return false;
    const box = place.getBoundingClientRect();
    return [box.x + box.width / 2, box.y + box.height / 2];
})()"""


def _models(request: Any) -> Any:
    """Answer as an Ollama that has the model of the examples."""
    from starlette.responses import JSONResponse

    return JSONResponse({"data": [{"id": "qwen3.5:4b"}]})


def serve_gallery() -> None:
    """Serve the gallery with the three examples until the process is stopped."""
    from starlette.applications import Starlette
    from starlette.routing import Route

    from ag_ui_kit.cli import app

    root = Path(tempfile.mkdtemp(prefix="gallery-"))
    for number, subject in enumerate(_GALLERY_ORDER):
        source = REPO / "examples" / subject.replace("-", "_")
        folder = root / "examples" / f"{number}"
        folder.mkdir(parents=True)
        shutil.copy(source / "icon.svg", folder)
        shutil.copy(source / "requirements.txt", folder)
        fields = (source / "app.yaml").read_text(encoding="utf-8").splitlines()
        shown = ("title:", "desc", "icon:", "env:", "  llm_model:")
        kept = [field for field in fields if field.startswith(shown)]
        # The page starts its agent itself
        text = "\n".join([*kept, "agent: http://127.0.0.1:1"])
        (folder / "app.yaml").write_text(text, encoding="utf-8")
        page = _GALLERY_APP.format(subject=subject, script=__file__)
        (folder / "web.py").write_text(page, encoding="utf-8")
    # The gallery asks Ollama for its models, and this picture needs none
    ollama = Starlette(routes=[Route("/v1/models", _models)])
    os.environ["LLM_BASE_URL"] = _serve_agent(SimpleNamespace(app=ollama)) + "/v1"
    options = ["--data", str(root / "data"), "--examples", str(root / "examples")]
    app(["gallery", *options, "--port", str(_PAGE_PORT)])


async def _follow_link(page: Browser, selector: str) -> None:
    """Move the pointer to a link, and click on it."""
    script = _LINK % json.dumps(selector)
    async with asyncio.timeout(60):
        while not (place := await page.run(script)):
            await asyncio.sleep(0.05)
    x, y = place
    await page.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
    await asyncio.sleep(0.6)
    await page.run(f"document.querySelector({json.dumps(selector)}).click()")


async def record_gallery(subject: str) -> list[Frame]:
    """
    Open an example in the gallery, ask it something, go back and open the next one.

    Args:
        subject (str): Not used, because there is one picture of the gallery.

    Returns:
        list[Frame]: The pictures with their times.
    """
    server = subprocess.Popen(  # noqa: ASYNC220
        [sys.executable, __file__, "--serve-gallery"], stdout=subprocess.DEVNULL
    )
    first, second = (f'a[href$="/open/{name}"]' for name in _GALLERY_ORDER[:2])
    is_open = _IN_APP % "Boolean(document.querySelector('.agk-composer textarea'))"
    back = '[aria-label="All apps"]'
    try:
        address = f"http://127.0.0.1:{_PAGE_PORT}"
        await _fetch(address)
        async with browser(1100, 700, scale=1) as page:
            # Both run before the picture starts, because their tests take time to load
            for name in _GALLERY_ORDER[:2]:
                await page.call("Page.navigate", url=f"{address}/open/{name}")
                await page.until(is_open)
            await page.call("Page.navigate", url=address)
            await page.until(f"Boolean(document.querySelector('{first}'))")
            await asyncio.sleep(1)
            async with _watched(page) as frames:
                await asyncio.sleep(1.2)
                await _follow_link(page, first)
                await page.until(is_open)
                await asyncio.sleep(1)
                await page.run(_IN_APP % _SHOP["before"].removesuffix("; 1"))
                question = json.dumps("Where is my order?")
                await page.until(_IN_APP % (_POINT % question))
                await asyncio.sleep(1)
                await page.run(_IN_APP % (_PRESS % question))
                await asyncio.sleep(0.8)
                await page.until(_IN_APP % _RESTS)
                await asyncio.sleep(1.4)
                await _follow_link(page, back)
                await page.until(f"Boolean(document.querySelector('{second}'))")
                await asyncio.sleep(0.8)
                await _follow_link(page, second)
                await page.until(is_open)
                await asyncio.sleep(1)
            return frames
    finally:
        server.terminate()
        server.wait()


# ------------------------------------------------------------------- Terminal scenes


@dataclass(frozen=True)
class Key:
    """A key that the user presses, as Textual names it."""

    name: str
    pause: float = 0.9
    waits: bool = field(default=True, repr=False)
    """Whether the next step waits for the end of the answer."""


@dataclass(frozen=True)
class TerminalScene:
    """A chat in the terminal, and what a user does in it."""

    chat: Callable[[], tuple[Any, dict[str, Any]]]
    # As for the web, and a key where the text is no button
    presses: tuple[str | Typed | Filled | Key, ...]
    rows: int
    during: str = ""


_COLUMNS = 76
TERMINAL = {
    "getting-started": TerminalScene(_getting_started, ("Which orders are late?",), 18),
    "streaming": TerminalScene(_streaming, ("Which orders are late?",), 22),
    "tool-card": TerminalScene(
        _guide("cards-and-widgets"),
        ("Which orders are late?", "Chart", "Which has waited longest?"),
        31,
    ),
    "card-form": TerminalScene(
        _guide("cards-and-widgets", "action"),
        (
            "Show order 1042.",
            "The customer called",
            Filled("Note", "Ring twice"),
            "Save",
        ),
        30,
    ),
    "approval": TerminalScene(
        _guide("approvals"), ("Cancel order 1042.", "Approve"), 24
    ),
    "approval-card": TerminalScene(
        _approval_card, ("Cancel order 1042.", "Voucher"), 28
    ),
    "catalog-functions": TerminalScene(
        _guide("catalog-functions"), ("Show the scarves.", "Order"), 24
    ),
    "conversations": TerminalScene(
        _conversations,
        (
            Key("ctrl+l", 0.5),
            Key("down", 0.5),
            Key("enter", 0.4),
            Typed("Still late?"),
            Key("ctrl+l", 0.5),
            Key("slash", 0.8),
            Typed("wool"),
            Key("p", 0.9),
        ),
        20,
    ),
    "background": TerminalScene(
        _background,
        (
            "Which orders are late?",
            Key("ctrl+l", 1.2, waits=False),
            Key("down", 1.2, waits=False),
            Key("enter", 0.6, waits=False),
            Key("ctrl+l", 1.2, waits=False),
            Key("up", 1.2, waits=False),
            Key("enter", 0.6),
        ),
        22,
        during="Which orders are late?",
    ),
    "ratings": TerminalScene(
        _ratings,
        (
            "Which orders are late?",
            Key("ctrl+o"),
            Key("minus", 1.2),
            Typed("Order 1044 is missing."),
        ),
        24,
    ),
    "earlier": TerminalScene(
        lambda: _messages(0.02),
        (
            Typed("Last week?"),
            Typed("The oldest?"),
            Key("up", 0.6),
            Key("up", 0.6),
            Key("f3"),
            Typed("old"),
        ),
        20,
    ),
    "several-agents": TerminalScene(
        _several_agents(0.1),
        (
            Key("ctrl+g"),
            Key("down", 1.2),
            Key("enter", 0.8),
            "Why is the shop slow?",
        ),
        26,
    ),
    "messages": TerminalScene(
        lambda: _messages(0.09),
        (
            "Which orders are late?",
            Typed("The oldest?"),
            Key("ctrl+b"),
            Key("enter", 0.2),
            Typed(" And last week?"),
        ),
        24,
        during="Which orders are late?",
    ),
    "attachments": TerminalScene(
        _snippet("attachments", "example", "attachments=photos"),
        (Key("ctrl+p"), Typed("par"), Typed("My parcel arrived like this.")),
        20,
    ),
    "settings": TerminalScene(
        _guide("web-channel", "settings", 0.05),
        (Key("f5"), "Thorough", "Save", "Which orders are late?"),
        22,
    ),
    "usage": TerminalScene(
        _guide("web-channel", "usage", 0.05), ("Which orders are late?",), 16
    ),
    "commands": TerminalScene(
        _snippet("web-channel", "commands", "commands=commands", "suggestions=suggest"),
        (Typed("/"), Typed("Main Street"), "Where are the parcels?"),
        20,
    ),
    "agent-interfaces": TerminalScene(
        _agent_interfaces,
        (
            "I want to return order 1042.",
            "Refund",
            "Form",
            Filled("What happened?", "The box is wet"),
            "Send the return",
        ),
        32,
    ),
    "agent-pages": TerminalScene(_agent_pages, ("Where is order 1042?",), 20),
    "inspector": TerminalScene(
        _inspector,
        (
            "Which orders are late?",
            Key("f12"),
            Key("escape", 0.9),
            "Cancel order 1042.",
            Key("f12"),
            Key("end", 0.8),
        ),
        28,
    ),
    "front-end-tool": TerminalScene(
        _guide("front-end-tools"), ("Print the label of order 1042.", "Approve"), 24
    ),
    "shared-state": TerminalScene(
        _guide("shared-state"), ("Which orders are late?", "Cancel order 1042"), 27
    ),
    "shared-state-steps": TerminalScene(
        _guide("shared-state", "progress", 0.4), ("Send order 1042 again.",), 20
    ),
    "warehouse-operations": TerminalScene(
        _warehouse_operations, (_THIRD, Typed("And a fourth?")), 28
    ),
    "delivery-dispatch": TerminalScene(
        _delivery_dispatch,
        (
            Typed("Van 3 broke down. Who can take its stops?"),
            "Move the stops",
            "Yes, please",
        ),
        32,
    ),
    "support-desk": TerminalScene(
        _support_desk,
        (
            "Where is my order?",
            Typed(
                "I ordered the shirt twice by mistake. Can I still cancel the second one?"
            ),
            "Yes, please",
        ),
        34,
    ),
}


async def _screens(subject: str) -> list[tuple[str, float]]:
    """Take the steps of a scene, and keep each screen as SVG with its time."""
    from textual.widgets import Button, Input, OptionList, Tab, TextArea

    from ag_ui_kit.terminal import ChatApp

    scene = TERMINAL[subject]
    # Some run an event loop of their own to fill a file
    agent, options = await asyncio.to_thread(scene.chat)
    if isinstance(agent, str):
        await asyncio.sleep(1)  # the agent starts in a thread
    app = ChatApp(agent, **options)
    screens: list[tuple[str, float]] = []

    def button(text: str) -> Any:
        for found in app.screen.query(Button):
            label = str(found.label).removeprefix("› ")
            if label.startswith(text) and not found.disabled:
                return found
        for tab in app.screen.query(Tab):
            if tab.label_text == text:
                return tab
        for options in app.screen.query(OptionList):
            for number, option in enumerate(options.options):
                if str(option.prompt).endswith(f") {text}"):
                    options.highlighted = number
                    return options
        return None

    async def fill(step: Filled) -> None:
        cards = [getattr(item, "card", None) for item in app.session.items]
        boxes = [box for card in cards if card for box in card.actions()]
        name = next(box.id for box in boxes if box.label == step.label)
        box = next(found for found in app.query(Input) if found.name == name)
        box.focus()
        for letter in step.text:
            box.insert_text_at_cursor(letter)
            await asyncio.sleep(0.05)

    async def take(step: str | Typed | Filled | Key) -> None:
        if isinstance(step, Filled):
            await fill(step)
            return
        if isinstance(step, Key):
            await asyncio.sleep(step.pause)
            await pilot.press(step.name)
            return
        if isinstance(step, Typed):
            box = app.focused
            # A long text comes a few letters at a time
            size = 1 + len(step.text) // 25
            for start in range(0, len(step.text), size):
                letters = step.text[start : start + size]
                if isinstance(box, Input):
                    box.insert_text_at_cursor(letters)
                elif isinstance(box, TextArea):
                    box.insert(letters)
                await asyncio.sleep(0.05)
            await asyncio.sleep(1.4 if step.text == "/" else 0.5)
        else:
            async with asyncio.timeout(60):
                while (found := button(step)) is None:
                    await asyncio.sleep(0.05)
            if isinstance(found, Tab):
                found.post_message(Tab.Clicked(found))
                return
            found.focus()
            await asyncio.sleep(0.9)
        await pilot.press("enter")

    async with app.run_test(size=(_COLUMNS, scene.rows)) as pilot:
        await pilot.pause(0.5)
        ended = asyncio.Event()

        async def watch() -> None:
            while not ended.is_set():
                # Without a wait, a card could be seen before its widgets
                await pilot.pause()
                for box in app.screen.query("Input, TextArea"):
                    assert isinstance(box, Input | TextArea)
                    box.cursor_blink = False
                at = time.monotonic()
                screens.append((app.export_screenshot(title=" ", simplify=True), at))
                await asyncio.sleep(max(0, at + 0.2 - time.monotonic()))

        watcher = asyncio.create_task(watch())
        is_done = True
        for step in scene.presses:
            if not isinstance(step, Key | Filled):
                await asyncio.sleep(1.3 if is_done else 0)
            await take(step)
            await asyncio.sleep(0.5)
            is_done = step != scene.during and getattr(step, "waits", True)
            async with asyncio.timeout(60):
                while is_done and app.session.status == "running":
                    await asyncio.sleep(0.05)
        await asyncio.sleep(0.7)
        ended.set()
        await watcher
        screens.append(
            (app.export_screenshot(title=" ", simplify=True), time.monotonic())
        )
    return screens


async def record_terminal(subject: str) -> list[Frame]:
    """
    Run a scene in a Textual app, and draw its screens.

    Args:
        subject (str): A key of `TERMINAL`.

    Returns:
        list[Frame]: The pictures with their times.
    """
    kept: list[tuple[str, float]] = []
    for screen, at in await _screens(subject):
        svg = _own_font(screen)
        if not kept or svg != kept[-1][0]:
            kept.append((svg, at))
    pictures = await _draw([svg for svg, _ in kept], WIDTH)
    return [(image, at) for image, (_, at) in zip(pictures, kept, strict=True)]


def _own_font(screen: str) -> str:
    """Rich numbers the styles anew each time, and would load a font from the network."""
    svg = re.sub(r"terminal-\d+", "terminal", screen)
    svg = re.sub(r"@font-face \{.*?\}", "", svg, flags=re.DOTALL)
    return svg.replace("Fira Code, monospace", "Menlo, DejaVu Sans Mono, monospace")


async def _draw(screens: list[str], width: int) -> list[Image.Image]:
    """Let the browser draw screens of one size."""
    box = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', screens[0])
    assert box
    height = round(float(box[2]) * width / float(box[1]))
    pictures = []
    async with browser(width, height) as page:
        await page.run('document.body.style.margin = "0"')
        for svg in screens:
            await page.run(f"document.body.innerHTML = {json.dumps(svg)}; 0")
            pictures.append(await page.picture())
    return pictures


async def _own_colors() -> None:
    """Draw the chat of the Terminal Channel guide in its two themes, side by side."""
    from snippet_runs import example

    from ag_ui_kit.terminal import ChatApp

    module = example("terminal-channel", "own_style")
    screens = []
    for theme in module.themes:
        app = ChatApp(
            example("terminal-channel", "own_style").agent,
            title="Main Street Shop",
            theme=module.themes,
            labels=module.labels,
            parts={"footer": module.footer},
        )
        async with app.run_test(size=(56, 24)) as pilot:
            app.theme = theme.name
            app.ask("Cancel order 1042.")
            await pilot.pause(0.5)
            screens.append(app.export_screenshot(title=" ", simplify=True))
    gap = 10
    width = (WIDTH - gap) // 2
    left, right = await _draw([_own_font(screen) for screen in screens], width)
    both = Image.new("RGB", (left.width * 2 + gap * SCALE, left.height), "white")
    both.paste(left, (0, 0))
    both.paste(right, (left.width + gap * SCALE, 0))
    both.save(STILL, optimize=True)
    print(f"{STILL.name}: {STILL.stat().st_size:,} bytes")


async def _still(name: str) -> None:
    """Take the last picture of each part, and put them side by side."""
    pictures = [(await record_web(part))[-1][0] for part in STILLS[name]]
    gap = 12 * SCALE
    width, height = pictures[0].size
    columns = min(2, len(pictures))
    rows = len(pictures) // columns
    size = ((width + gap) * columns - gap, (height + gap) * rows - gap)
    sheet = Image.new("RGB", size, "white")
    for number, picture in enumerate(pictures):
        row, column = divmod(number, columns)
        sheet.paste(picture, ((width + gap) * column, (height + gap) * row))
    target = IMAGES / f"{name}.png"
    sheet.save(target, optimize=True)
    if target.stat().st_size > MAX_BYTES:  # a street map has many shades
        sheet.quantize(256, dither=Image.Dither.NONE).save(target, optimize=True)
    print(f"{target.name}: {target.stat().st_size:,} bytes")


def main(names: list[str]) -> None:
    """
    Record the named pictures, or all of them.

    Args:
        names (list[str]): Such as `approval-web`; empty for every picture.
    """
    scenes: dict[str, tuple[Callable[..., Any], str]] = {
        f"{subject}-web": (record_web, subject) for subject in WEB
    }
    scenes["gallery-web"] = (record_gallery, "gallery")
    scenes |= {
        f"{subject}-terminal": (record_terminal, subject) for subject in TERMINAL
    }
    if unknown := set(names) - set(scenes) - set(STILLS) - {STILL.stem}:
        sys.exit(f"no such picture: {', '.join(sorted(unknown))}")
    sys.path[:0] = [str(REPO), str(REPO / "tests" / "docs")]
    if not names or STILL.stem in names:
        asyncio.run(_own_colors())
    for name in STILLS:
        if not names or name in names:
            asyncio.run(_still(name))
    # The web ones come first, because this process keeps the agents of the terminal ones
    for name, (record, subject) in scenes.items():
        if names and name not in names:
            continue
        if record is record_terminal:
            # Some chats keep a file in the current folder, and one takes a photo from it
            os.chdir(folder := tempfile.mkdtemp(prefix="pictures-"))
            shutil.copy(REPO / "docs/snippets/attachments/parcel.png", folder)
        save(name, asyncio.run(record(subject)))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--serve"]:
        serve(sys.argv[2])
    elif sys.argv[1:2] == ["--serve-gallery"]:
        serve_gallery()
    else:
        main(sys.argv[1:])
