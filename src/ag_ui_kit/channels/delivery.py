"""Carries the changes of a session to a channel, within what the channel can do."""

from __future__ import annotations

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

    async def start(self) -> None:
        """Start the channel, show what the session holds and follow its changes."""
        await self.channel.start()
        for item in self.session.items:
            await self.item_added(item)
        self.session.add_listener(self)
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
        if self.channel.capabilities.edits or _is_final(item):
            self._refs[id(item)] = await self.channel.post(item)

    async def item_changed(self, item: Item) -> None:
        """Update an item, or post it now that it is complete.

        Args:
            item: The item as it is now.
        """
        if self.channel.capabilities.edits:
            # An item that the channel failed to post has no place to change
            if id(item) in self._refs:
                await self.channel.update(self._refs[id(item)], item)
        elif id(item) not in self._refs and _is_final(item):
            self._refs[id(item)] = await self.channel.post(item)

    async def text_added(self, item: MessageItem | ReasoningItem, delta: str) -> None:
        """Pass a piece of text on. Without streaming, the text goes out when it is complete.

        Args:
            item: The message or the reasoning.
            delta: The piece.
        """
        if self.channel.capabilities.streams and id(item) in self._refs:
            await self.channel.stream(self._refs[id(item)], item, delta)

    async def item_removed(self, item: Item) -> None:
        """Remove an item that was posted.

        Args:
            item: The item.
        """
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
        await self.channel.set_status(status, suggestions)


def _is_final(item: Item) -> bool:
    """Tell whether an item is worth posting on a channel that cannot change it later."""
    if isinstance(item, MessageItem | ReasoningItem):
        return item.done
    if isinstance(item, ToolItem):
        return item.status in ("done", "denied", "failed")
    return not isinstance(item, ApprovalItem) or item.status == "open"
