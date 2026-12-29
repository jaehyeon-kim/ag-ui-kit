"""Draws a picture in a terminal that can, and says what it shows in every other one.

A picture is loaded only from a server that the application named, or comes with the card.
textual-image, which draws it, asks the terminal what it can when it is imported. The answer
would arrive as keys once Textual runs, so `prepare` imports it before.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import io
import logging
import sys
from collections.abc import Sequence
from typing import TYPE_CHECKING
from urllib.parse import unquote_to_bytes, urlsplit

import httpx
from textual.containers import VerticalGroup
from textual.widget import Widget

if TYPE_CHECKING:
    from PIL.Image import Image as Picture

_log = logging.getLogger("ag_ui_kit.terminal")

_MOST_BYTES = 10_000_000
_MOST_PIXELS = 25_000_000
"""A small file can hold a very large picture, which would take all the memory."""
_SIZE = (1600, 1200)
"""Larger than a terminal shows, and small enough to send to one."""
_SECONDS = 10
_FORMATS = ("PNG", "JPEG", "GIF", "WEBP")


def prepare() -> None:
    """Ask the terminal whether it draws pictures. Call it before the app starts."""
    if sys.__stdout__ is None or not sys.__stdout__.isatty():
        return
    try:
        import textual_image.widget  # noqa: F401
    except Exception:  # noqa: BLE001
        # A terminal that answers in no known way is one that draws no pictures
        _log.exception("the terminal was not asked for pictures")


def can_draw() -> bool:
    """
    Tell whether the terminal draws pictures.

    Returns:
        bool: Whether it knows Sixel or the graphics protocol of Kitty. With the blocks that
            textual-image would use in others, nobody recognises what a picture shows.
    """
    if "textual_image.widget" not in sys.modules:
        return False
    from textual_image import renderable
    from textual_image.renderable import sixel, tgp

    return renderable.Image in (sixel.Image, tgp.Image)


def may_load(address: str, hosts: Sequence[str]) -> bool:
    """
    Tell whether a picture may be loaded.

    Args:
        address (str): The address of the picture.
        hosts (Sequence[str]): The servers that the application named.

    Returns:
        bool: Whether the picture is in the address itself, or on one of the servers.
    """
    if address.lower().startswith("data:"):
        return True
    try:
        parts = urlsplit(address)
    except ValueError:
        # An address such as https://[a, which no server has
        return False
    named = {host.lower() for host in hosts}
    return parts.scheme in ("http", "https") and (parts.hostname or "") in named


async def load(address: str) -> Picture:
    """
    Load a picture.

    Args:
        address (str): Its address, which `may_load` has allowed.

    Returns:
        Picture: The picture, not larger than a terminal needs it.

    Raises:
        ValueError: The picture is too large, or no picture at all.
    """
    if address.lower().startswith("data:"):
        data = _from_address(address)
    else:
        data = await _from_server(address)
    return await asyncio.to_thread(_open, data)


def _from_address(address: str) -> bytes:
    head, comma, text = address.partition(",")
    if not comma or len(text) > _MOST_BYTES * 2:
        raise ValueError("the picture in the address is too large or damaged")
    if not head.lower().endswith(";base64"):
        return unquote_to_bytes(text)
    try:
        return base64.b64decode(unquote_to_bytes(text))
    except binascii.Error as error:
        raise ValueError("the picture in the address is damaged") from error


async def _from_server(address: str) -> bytes:
    data = bytearray()
    # A server that sends the reader to another one could reach a server nobody named
    async with (
        httpx.AsyncClient(follow_redirects=False, timeout=_SECONDS) as client,
        asyncio.timeout(_SECONDS * 2),
        client.stream("GET", address) as answer,
    ):
        if answer.status_code != httpx.codes.OK:
            raise ValueError(f"the server answered with {answer.status_code}")
        async for part in answer.aiter_bytes():
            data += part
            if len(data) > _MOST_BYTES:
                raise ValueError("the picture is larger than 10 MB")
    return bytes(data)


def _open(data: bytes) -> Picture:
    from PIL import Image as Pillow

    # Named, because Pillow also knows formats that start other programs
    picture = Pillow.open(io.BytesIO(data), formats=_FORMATS)
    if picture.width * picture.height > _MOST_PIXELS:
        raise ValueError("the picture has too many pixels")
    picture.load()
    picture.thumbnail(_SIZE)
    return picture.convert("RGBA")


class PicturePlace(VerticalGroup):
    """The lines that describe a picture, and the picture above them once it is loaded."""

    def __init__(self, *lines: Widget, url: str, hosts: Sequence[str]) -> None:
        """
        Show the lines. The picture follows if it may be loaded and drawn.

        Args:
            *lines (Widget): What stands for the picture.
            url (str): Its address.
            hosts (Sequence[str]): The servers that the application named.
        """
        super().__init__(*lines)
        self._url, self._hosts = url, hosts

    def on_mount(self) -> None:
        """Load the picture beside the work of the chat."""
        if can_draw() and may_load(self._url, self._hosts):
            self.run_worker(self._show(), exit_on_error=False)

    async def _show(self) -> None:
        try:
            picture = await load(self._url)
            from textual_image.widget import Image

            image = Image(picture, classes="card-picture")
        except Exception as error:  # noqa: BLE001
            # The lines say what the picture shows, so the chat goes on without it
            _log.warning("a picture was not drawn: %s", type(error).__name__)
            return
        await self.mount(image, before=0)
