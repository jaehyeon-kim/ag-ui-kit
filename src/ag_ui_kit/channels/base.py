"""The interface every channel implements, and the record of what a channel can do."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from ag_ui_kit.client.items import Interaction, Item, MessageItem, ReasoningItem
from ag_ui_kit.client.session import Status
from ag_ui_kit.models import Card


@dataclass(frozen=True, kw_only=True)
class ChannelCapabilities:
    """What a channel can do. The delivery engine leaves out what it cannot."""

    live: bool = True
    """Whether elements stay on screen as objects that can draw native components."""
    streams: bool = True
    """Whether text can be added to a message piece by piece."""
    edits: bool = True
    """Whether an item can change after it was posted."""
    max_buttons: int | None = None
    """How many buttons one card can have, or None without a limit."""
    modals: bool = False
    """Whether a card can open as a window of its own."""


class Channel(ABC):
    """Shows the items of a chat in one place, such as a browser page or a terminal.

    The delivery engine awaits the methods one at a time, in the order of the changes.
    """

    capabilities = ChannelCapabilities()

    @abstractmethod
    async def start(self) -> None:
        """Get ready to show items."""

    @abstractmethod
    async def stop(self) -> None:
        """Release what `start` took."""

    @abstractmethod
    def render(self, card: Card) -> Any:
        """Draw a card.

        Args:
            card: The card.

        Returns:
            The card in the form of the channel.
        """

    @abstractmethod
    async def post(self, item: Item) -> Any:
        """Show a new item at the end.

        Args:
            item: The item.

        Returns:
            What `update`, `stream` and `delete` need to find it again.
        """

    @abstractmethod
    async def update(self, ref: Any, item: Item) -> None:
        """Show an item that changed.

        Args:
            ref: What `post` returned for it.
            item: The item as it is now.
        """

    @abstractmethod
    async def stream(
        self, ref: Any, item: MessageItem | ReasoningItem, delta: str
    ) -> None:
        """Add a piece of text to a message or to reasoning.

        Args:
            ref: What `post` returned for it.
            item: The message or the reasoning, whose text holds the piece already.
            delta: The piece.
        """

    @abstractmethod
    async def delete(self, ref: Any) -> None:
        """Remove an item.

        Args:
            ref: What `post` returned for it.
        """

    @abstractmethod
    def decode_interaction(self, payload: Any) -> Interaction:
        """Read what the user did from an event of the channel's toolkit.

        A button sends its value with the values of every select and input of its card. A
        select in a card without a button sends its choice at once.

        Args:
            payload: The event.

        Returns:
            The interaction, for `ChatSession.interact`.
        """

    async def set_status(self, status: Status, suggestions: list[str]) -> None:
        """Show whether the chat takes a message. A channel without a place for it does nothing.

        Args:
            status: The status of the session.
            suggestions: The messages to offer.
        """
        return
