"""Which conversation the chat of a browser tab showed before its page was loaded again."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from weakref import WeakKeyDictionary

from nicegui import Client, ui

from ag_ui_kit.client.window import Window
from ag_ui_kit.config import KEEP_TAB

_Place = tuple[str, str, int]
"""The id of the tab, the address of the page, and which chat of the page it is."""

_windows: dict[_Place, Window] = {}
# How many chats each page has so far
_counts: WeakKeyDictionary[Client, int] = WeakKeyDictionary()


def follow(window: Window) -> Callable[[], Awaitable[None]]:
    """Let a chat go on with what the same place of the same tab showed before.

    Args:
        window: The session of the new page.

    Returns:
        A function to await before the chat is drawn. It waits for the browser, because the
        server knows the tab only then.
    """
    client = ui.context.client
    number = _counts[client] = _counts.get(client, 0) + 1
    address = ""
    if client.request is not None:
        address = f"{client.request.url.path}?{client.request.url.query}"

    async def take_over() -> None:
        await client.connected()
        if client.is_deleted or client.tab_id is None:
            return
        place = (client.tab_id, address, number)
        before = _windows.get(place)
        # Somebody else may have signed in since, or the page may have another agent now
        if before is not None and _is_same(before, window):
            window.take_over(before)
        _windows[place] = window
        client.on_delete(lambda: _forget_later(place, window))

    return take_over


def _is_same(before: Window, window: Window) -> bool:
    """Tell whether two windows show the conversations of one user."""
    return (
        before.user == window.user
        and before.conversations is window.conversations
        and before.agent_names == window.agent_names
    )


def _forget_later(place: _Place, window: Window) -> None:
    """Keep the conversation of a closed page for a time."""

    def forget() -> None:
        if _windows.get(place) is window:
            del _windows[place]

    asyncio.get_running_loop().call_later(KEEP_TAB, forget)
