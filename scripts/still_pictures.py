"""Take the still pictures of the widgets and of the parts of the chat.

    uv run --all-extras python scripts/still_pictures.py [name ...]

A name is an example file, such as `table`, one of its examples, such as `table-badges`, or a
part of the chat, such as `chat-approval`. Without a name, every picture is taken. Each
becomes three files: in the browser with a light and with a dark page, and in the terminal.
The widgets are in `docs/assets/widgets`, and the chat is in `docs/assets/chat`. Every
picture needs Google Chrome, and the map loads its images from OpenStreetMap.

The images are committed, so the docs build does not need this script.
`tests/docs/pictures.json` notes what each picture was made from, and a test fails when an
example has changed since.
"""

import asyncio
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "scripts"), str(REPO / "tests" / "docs")]

import chat_pictures
import moving_pictures
import widget_pages

from ag_ui_kit.models import Card

ASSETS = REPO / "docs" / "assets"
NOTES = REPO / "tests" / "docs" / "pictures.json"
SITE = "https://jaehyeon.me/ag-ui-kit/latest/"
_COLOURS = 128
_MANY = ("map", "image", "gallery", "carousel")
"""The widgets whose pictures need more colours."""
_PAGE_PORT = 8420
# Another port than that of the moving pictures, so that both scripts can run at once
moving_pictures._CHROME_PORT = 8421
_COLUMNS = {"columns": 84, "carousel": 84}
"""How wide the terminal is for a widget that needs more than 64 columns of text."""

_READY = """(() => {
    const place = document.querySelector("#picture");
    if (!place || document.fonts.status !== "loaded") return false;
    if ([...place.querySelectorAll("img")].some((image) => !image.complete)) return false;
    const box = place.getBoundingClientRect();
    return [box.x, box.y, box.width, box.height];
})()"""
# A click on Send, which says what is wrong
_WEB_STEPS = {
    "form_fields-checks": "document.querySelector('.agk-button-primary').click()"
}


def digest(card: Card) -> str:
    """
    Return a short text that changes with a card.

    Args:
        card (Card): The card of an example.

    Returns:
        str: The start of its SHA-256.
    """
    return hashlib.sha256(card.model_dump_json().encode()).hexdigest()[:12]


def examples() -> dict[str, tuple[Card, Any]]:
    """
    Find what the pictures of the widgets show.

    Returns:
        dict[str, tuple[Card, Any]]: The card and the media settings of each example, by the
            name of its picture. A picture has the settings only when its section does.
    """
    found = {}
    for file in widget_pages.example_files():
        for example in file.examples:
            # The list of places is what a chat shows without a server for maps
            has_media = file.stem == "map" and example.name != "list"
            media = file.module.media if has_media else None
            found[f"{file.stem}-{example.name}"] = (example.card, media)
    return found


# ------------------------------------------------------------------------------ Browser


def serve() -> None:
    """Serve each example at an address of its own until the process is stopped."""
    from nicegui import app, ui

    from ag_ui_kit import web

    cards = examples()
    app.add_static_files("/assets", ASSETS)

    @ui.page("/{name}")
    def page(name: str, dark: bool = False) -> None:
        card, media = cards[name]
        # The pictures of the site come from this folder, before a release has them
        own = card.model_dump_json().replace(SITE, f"http://127.0.0.1:{_PAGE_PORT}/")
        ui.dark_mode(dark)
        ui.query(".nicegui-content").classes("p-0")
        place = ui.element("div").classes("agk").props("id=picture")
        look = "padding: 12px; background: var(--agk-page)"
        with place.style(f"width: {widget_pages.WIDTH}px; {look}"):
            web.draw_card(Card.model_validate_json(own), media=media)

    ui.run(host="127.0.0.1", port=_PAGE_PORT, show=False, reload=False)


def save(image: Image.Image, target: Path, colours: int = _COLOURS) -> None:
    """
    Write a picture with a small number of colours.

    Args:
        image (Image.Image): The picture.
        target (Path): The file.
        colours (int): How many colours it keeps.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    palette = moving_pictures._palette([image], colours)
    small = image.quantize(palette=palette, dither=Image.Dither.NONE)
    # A colour of the palette is a mean, which would change the ground of a card a little from
    # picture to picture. Each becomes the colour that most of its pixels had.
    pixels = image.convert("RGB").tobytes()
    pairs = Counter(
        zip(small.tobytes(), pixels[::3], pixels[1::3], pixels[2::3], strict=True)
    )
    exact = small.getpalette() or []
    seen = set()
    for (index, *colour), _ in pairs.most_common():
        if index not in seen:
            seen.add(index)
            exact[index * 3 : index * 3 + 3] = colour
    small.putpalette(exact)
    small.save(target, optimize=True)


async def _take_widgets(names: list[str]) -> None:
    """Take the pictures of examples in the browser."""
    server = subprocess.Popen(  # noqa: ASYNC220
        [sys.executable, __file__, "--serve"], stdout=subprocess.DEVNULL
    )
    scale = moving_pictures.SCALE
    try:
        await moving_pictures._fetch(f"http://127.0.0.1:{_PAGE_PORT}/{names[0]}")
        async with moving_pictures.browser(widget_pages.WIDTH, 1400) as page:
            for name in names:
                for mode in ("light", "dark"):
                    query = "?dark=true" if mode == "dark" else ""
                    address = f"http://127.0.0.1:{_PAGE_PORT}/{name}{query}"
                    await page.call("Page.navigate", url=address)
                    await page.until(f"Boolean({_READY})")
                    # Charts and diagrams are drawn after the page
                    await asyncio.sleep(4 if name.startswith("map") else 1.2)
                    if step := _WEB_STEPS.get(name):
                        await page.run(f"{step}; 0")
                        await asyncio.sleep(0.8)
                    x, y, width, height = await page.run(_READY)
                    edges = (x, y, x + width, y + height)
                    image = (await page.picture()).crop(
                        tuple(round(edge * scale) for edge in edges)
                    )
                    colours = 192 if name.partition("-")[0] in _MANY else _COLOURS
                    save(image, ASSETS / "widgets" / f"{name}-{mode}.png", colours)
    finally:
        server.terminate()
        server.wait()


# ----------------------------------------------------------------------------- Terminal


async def _screen(name: str, card: Card, media: Any) -> str:
    """Draw a card in the colours of the chat, and return its screen as SVG."""
    from textual.app import App, ComposeResult

    from ag_ui_kit.terminal import draw_card
    from ag_ui_kit.terminal.cards import check_card
    from ag_ui_kit.terminal.theme import themes_of

    class Picture(App[None]):
        CSS = """
        Screen { padding: 1 2; }
        .picture { background: $surface; padding: 1 2; }
        """

        def compose(self) -> ComposeResult:
            yield draw_card(card, media=media).add_class("picture")

        def on_mount(self) -> None:
            dark = themes_of(None)[0]
            self.register_theme(dark)
            self.theme = dark.name

    columns = _COLUMNS.get(name.partition("-")[0], 64)
    app = Picture()
    async with app.run_test(size=(columns, 60)) as pilot:
        await pilot.pause()
        if name in _WEB_STEPS:
            check_card(app.query_one(".picture"))
            await pilot.pause(0.2)
        # Nothing has the focus, as in the picture of the browser
        app.screen.set_focus(None)
        height = app.query_one(".picture").region.height
        await pilot.resize_terminal(columns, height + 2)
        await pilot.pause(0.2)
        return app.export_screenshot(title=" ", simplify=True)


async def _draw_screens(screens: dict[Path, str], width: int) -> None:
    """Let the browser draw screens as pictures."""
    async with moving_pictures.browser(width, 400) as page:
        # In the colour of the window, whose corners are round
        await page.run('document.body.style = "margin: 0; background: #292929"')
        for target, screen in screens.items():
            svg = moving_pictures._own_font(screen)
            box = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
            assert box is not None
            height = round(float(box[2]) * width / float(box[1]))
            await page.call(
                "Emulation.setDeviceMetricsOverride",
                width=width,
                height=height,
                deviceScaleFactor=moving_pictures.SCALE,
                mobile=False,
            )
            await page.run(f"document.body.innerHTML = {json.dumps(svg)}; 0")
            save(await page.picture(), target)


async def _take_chat(names: list[str]) -> None:
    """Take the pictures of parts of the chat."""
    screens = {}
    for name in names:
        for mode, image in zip(
            ("light", "dark"), await chat_pictures.take_web(name), strict=True
        ):
            save(image, ASSETS / "chat" / f"{name}-{mode}.png")
        if chat_pictures.SCENES[name].terminal is not None:
            screen = await chat_pictures.take_terminal(name)
            screens[ASSETS / "chat" / f"{name}-terminal.png"] = screen
    if screens:
        await _draw_screens(screens, chat_pictures.WIDTH)


# ---------------------------------------------------------------------------------- All


def main(names: list[str]) -> None:
    """
    Take the named pictures, or all of them.

    Args:
        names (list[str]): Such as `table`, `table-badges`, `chat` or `chat-approval`;
            empty for every picture.
    """
    cards = examples()
    known = [*cards, *(f"chat-{name}" for name in chat_pictures.SCENES)]
    wanted = [
        name
        for name in known
        if not names or name in names or name.partition("-")[0] in names
    ]
    found = {name.partition("-")[0] for name in wanted} | set(wanted)
    if unknown := set(names) - found:
        sys.exit(f"no such picture: {', '.join(sorted(unknown))}")
    widgets = [name for name in wanted if name in cards]
    if widgets:
        asyncio.run(_take_widgets(widgets))
    screens = {
        ASSETS / "widgets" / f"{name}-terminal.png": asyncio.run(
            _screen(name, *cards[name])
        )
        for name in widgets
    }
    asyncio.run(_draw_screens(screens, widget_pages.WIDTH))
    scenes = [name.removeprefix("chat-") for name in wanted if name not in cards]
    asyncio.run(_take_chat(scenes))
    notes = json.loads(NOTES.read_text()) if NOTES.exists() else {}
    notes |= {name: digest(cards[name][0]) for name in widgets}
    notes |= {f"chat-{name}": chat_pictures.digest(name) for name in scenes}
    kept = {name: notes[name] for name in known if name in notes}
    NOTES.write_text(json.dumps(kept, indent=2) + "\n")
    folders = (ASSETS / "widgets", ASSETS / "chat")
    size = sum(path.stat().st_size for one in folders for path in one.glob("*.png"))
    print(f"{len(wanted)} examples taken, {size:,} bytes in all")


if __name__ == "__main__":
    if sys.argv[1:] == ["--serve"]:
        serve()
    elif sys.argv[1:2] == ["--serve"]:
        chat_pictures.serve(sys.argv[2])
    else:
        main(sys.argv[1:])
