"""Carries the changes of a session to a channel, within what the channel can do."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from ag_ui_kit.channels.base import Channel
from ag_ui_kit.client.items import (
    ApprovalItem,
    Item,
    MessageItem,
    ReasoningItem,
    ToolItem,
)
from ag_ui_kit.client.session import ChatSession, Status


class Delivery:
    """Shows one session on one channel."""

    def __init__(self, session: ChatSession, channel: Channel) -> None:
        """Connect the two. Nothing is shown before `start`.

        Args:
            session: The conversation.
            channel: Where to show it.
        """
        self.session = session
        self.channel = channel
        self._refs: dict[int, Any] = {}
        self._turn = asyncio.Lock()
        self._holder: asyncio.Task[Any] | None = None

    async def start(self) -> None:
        """Start the channel, show what the session holds and follow its changes."""
        await self.channel.start()
        async with self._in_turn():
            # What changes while the items are shown waits for its turn
            self.session.add_listener(self)
            for item in list(self.session.items):
                await self._post(item)
        await self.session.start()
        await self.status_changed(self.session.status, self.session.suggestions)

    async def stop(self) -> None:
        """Stop following the session, and stop the channel."""
        self.session.remove_listener(self)
        await self.channel.stop()

    async def item_added(self, item: Item) -> None:
        """Post a new item, or wait until it is complete on a channel without edits.

        Args:
            item: The item.
        """
        async with self._in_turn():
            await self._post(item)

    async def item_changed(self, item: Item) -> None:
        """Update an item, or post it now that it is complete.

        Args:
            item: The item as it is now.
        """
        async with self._in_turn():
            if not self.channel.capabilities.edits:
                await self._post(item)
            elif id(item) in self._refs:
                # An item that the channel failed to post is not tried again, because
                # its error would end a later run
                await self.channel.update(self._refs[id(item)], item)

    async def text_added(self, item: MessageItem | ReasoningItem, delta: str) -> None:
        """Pass a piece of text on. Without streaming, the text goes out when it is complete.

        Args:
            item: The message or the reasoning.
            delta: The piece.
        """
        can = self.channel.capabilities
        had_to_wait = self._turn.locked()
        async with self._in_turn():
            if not can.streams or id(item) not in self._refs:
                return
            if had_to_wait and can.edits:
                # The text may have been posted with this piece already
                await self.channel.update(self._refs[id(item)], item)
            else:
                await self.channel.stream(self._refs[id(item)], item, delta)

    async def item_removed(self, item: Item) -> None:
        """Remove an item that was posted.

        Args:
            item: The item.
        """
        async with self._in_turn():
            if id(item) not in self._refs:
                return
            # Python may give the number of this item to a later one
            ref = self._refs.pop(id(item))
            if self.channel.capabilities.edits:
                await self.channel.delete(ref)

    async def status_changed(self, status: Status, suggestions: list[str]) -> None:
        """Pass the status and the suggestions on.

        Args:
            status: The status of the session.
            suggestions: The messages to offer.
        """
        async with self._in_turn():
            await self.channel.set_status(status, suggestions)

    async def _post(self, item: Item) -> None:
        """Post an item that the session still holds, once the channel can take it."""
        if id(item) in self._refs or not any(one is item for one in self.session.items):
            return
        if self.channel.capabilities.edits or _is_final(item):
            self._refs[id(item)] = await self.channel.post(item)

    @asynccontextmanager
    async def _in_turn(self) -> AsyncIterator[None]:
        """Wait until the channel has done what it was told before.

        Two tasks can change a session at once, such as a run and a note of the
        application. A channel that changes the session itself has its turn already.
        """
        task = asyncio.current_task()
        if self._holder is task:
            yield
            return
        async with self._turn:
            self._holder = task
            try:
                yield
            finally:
                self._holder = None


def _is_final(item: Item) -> bool:
    """Tell whether an item is worth posting on a channel that cannot change it later."""
    if isinstance(item, MessageItem | ReasoningItem):
        return item.done
    if isinstance(item, ToolItem):
        return item.status in ("done", "denied", "failed")
    return not isinstance(item, ApprovalItem) or item.status == "open"
