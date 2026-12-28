"""The terminal channel: draws the items of a chat as widgets and updates them in place."""

import copy
import logging
from collections.abc import Sequence
from typing import Any

from textual.app import ComposeResult
from textual.containers import VerticalGroup, VerticalScroll
from textual.content import Content
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Button, Select, Static
from textual.widgets.markdown import MarkdownStream

from ag_ui_kit.channels import Channel, ChannelCapabilities, Interaction
from ag_ui_kit.client import ChatSession
from ag_ui_kit.client.items import (
    ApprovalItem,
    Item,
    MessageItem,
    NoticeItem,
    ToolItem,
)
from ag_ui_kit.client.labels import TOOL_STATUS, tool_label
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.session import Status
from ag_ui_kit.models import Card
from ag_ui_kit.terminal.cards import (
    CardButton,
    CardSelect,
    SafeMarkdown,
    card_values,
    draw_card,
)
from ag_ui_kit.terminal.text import content, plain

_log = logging.getLogger("ag_ui_kit.terminal")

# Each status has its own sign, so the colour is not the only difference
_TOOL_SIGNS = {
    "running": ("•", "$text-muted"),
    "waiting": ("?", "$text-warning"),
    "done": ("✓", "$text-success"),
    "denied": ("⊘", "$text-muted"),
    "failed": ("!", "$text-error bold"),
}


class Conversation(VerticalScroll):
    """The part of the screen that holds the items of the chat."""

    # An anchored view scrolls above its first item while the items are shorter than it
    DEFAULT_CSS = """
    Conversation > .items { min-height: 100%; }
    """

    class StatusChanged(Message):
        """The chat became idle, running or waiting, or its suggestions changed."""

        def __init__(self, status: Status, suggestions: Sequence[str]) -> None:
            """
            Hold the new status.

            Args:
                status (Status): What the chat does now.
                suggestions (Sequence[str]): The messages to offer.
            """
            super().__init__()
            self.status = status
            self.suggestions = list(suggestions)

    def __init__(self, *, id: str | None = None) -> None:
        """
        Prepare the place of the items.

        Args:
            id (str | None): The id of the widget, for CSS.
        """
        super().__init__(id=id)
        self.items = VerticalGroup(
            Static("How can I help?", classes="empty"), classes="items"
        )

    def compose(self) -> ComposeResult:
        """
        Hold the items, and a line that the first item hides.

        Yields:
            Widget: The group of the items.
        """
        yield self.items


class ItemView(VerticalGroup):
    """One item of the chat on the screen."""

    def __init__(self, item: Item, components: ComponentRegistry | None) -> None:
        """
        Prepare the place of an item. `show` draws it.

        Args:
            item (Item): The item of the chat.
            components (ComponentRegistry | None): The Textual widgets to draw in place
                of cards.
        """
        super().__init__(classes=f"item {item.kind}")
        self.item_id = item.id
        self._components = components
        self._drawn: Any = None
        self._stream: MarkdownStream | None = None

    async def show(self, item: Item) -> None:
        """
        Draw the item, or draw it again after a change.

        A redraw replaces the widgets, so it is left out when nothing visible changed.
        The text in a box of a card then stays as the user typed it.

        Args:
            item (Item): The item as it is now.
        """
        await self.end_stream()
        native = self._components and self._components.find(item.kind, item.name)
        # The chat changes the data of an item in place, so a component compares a copy
        data = copy.deepcopy(item.data) if native else None
        look = (_line(item), item.card, data)
        if self._drawn == look:
            return
        self._drawn = look
        self.set_class(getattr(item, "status", "") == "open", "-open")
        self.set_class(getattr(item, "level", "") == "error", "-error")
        if isinstance(item, MessageItem) and self._shows(item.text):
            return
        widgets = self._widgets(item)
        async with self.batch():
            await self.remove_children()
            await self.mount_all(widgets)

    async def add_text(self, delta: str) -> None:
        """
        Add streamed text to a message.

        Args:
            delta (str): The new text.
        """
        if self._stream is None:
            markdown = self.query_one(SafeMarkdown)
            self._stream = SafeMarkdown.get_stream(markdown)
        await self._stream.write(plain(delta))
        # What `show` drew last is now older than the text on the screen
        self._drawn = None

    async def end_stream(self) -> None:
        """Write the text that still waits in the stream."""
        if self._stream is not None:
            stream, self._stream = self._stream, None
            await stream.stop()

    def _shows(self, text: str) -> bool:
        """Whether the stream has already written this whole text."""
        return any(m.source == plain(text) for m in self.query(SafeMarkdown))

    def _widgets(self, item: Item) -> list[Widget]:
        if isinstance(item, MessageItem):
            if item.role == "user":
                return [Static(content(item.text), classes="said")]
            return [SafeMarkdown(item.text)]
        widgets: list[Widget] = []
        if isinstance(item, ToolItem):
            widgets.append(Static(_tool_line(item), classes="item-line"))
            if item.status == "failed" and item.text:
                widgets.append(Static(content(item.text), classes="reason"))
        elif isinstance(item, NoticeItem):
            sign = "! " if item.level == "error" else ""
            widgets.append(Static(content(f"{sign}{item.text}")))
        native = self._native(item)
        if native is not None:
            widgets.append(native)
            if isinstance(item, ApprovalItem):
                widgets.append(draw_card(item.controls))
        elif item.card is not None:
            widgets.append(draw_card(item.card))
        return widgets

    def _native(self, item: Item) -> Widget | None:
        """Draw an item with the application's own function, if it has one."""
        if self._components is None:
            return None
        try:
            widget = self._components.draw(item)
            if widget is not None and not isinstance(widget, Widget):
                kind = type(widget).__name__
                raise TypeError(f"it returned {kind} and not a Textual widget")
        except Exception:  # noqa: BLE001 - code of the application
            # The card, or the line of the item, takes its place
            _log.exception("the component for %s %r failed", item.kind, item.name)
            return None
        return widget


class TerminalChannel(Channel):
    """Draws a chat in a Textual app. The app mounts `view` and passes its clicks on."""

    capabilities = ChannelCapabilities(live=True, streams=True, edits=True)

    def __init__(
        self, session: ChatSession, components: ComponentRegistry | None = None
    ) -> None:
        """
        Prepare the view of a chat.

        Args:
            session (ChatSession): The chat to draw.
            components (ComponentRegistry | None): Functions that return a Textual widget
                in place of a card.
        """
        self.session = session
        self.components = components
        self.view = Conversation(id="conversation")

    async def start(self) -> None:
        """Keep the newest item in sight. The view must be mounted."""
        self.view.anchor()

    async def stop(self) -> None:
        """End the open text streams."""
        for view in self.view.query(ItemView):
            await view.end_stream()

    def render(self, card: Card) -> Widget:
        """
        Draw a card.

        Args:
            card (Card): The card.

        Returns:
            Widget: One Textual widget that holds the card.
        """
        return draw_card(card)

    async def post(self, item: Item) -> ItemView:
        """
        Add an item at the end of the chat.

        Args:
            item (Item): The new item.

        Returns:
            ItemView: The reference for later changes.
        """
        self.view.add_class("-started")
        view = ItemView(item, self.components)
        await self.view.items.mount(view)
        await view.show(item)
        return view

    async def update(self, ref: ItemView, item: Item) -> None:
        """
        Draw a changed item in its place.

        Args:
            ref (ItemView): What `post` returned.
            item (Item): The item as it is now.
        """
        await ref.show(item)

    async def stream(self, ref: ItemView, item: MessageItem, delta: str) -> None:
        """
        Add streamed text to a message.

        Args:
            ref (ItemView): What `post` returned.
            item (MessageItem): The message, with the whole text so far.
            delta (str): The new text.
        """
        await ref.add_text(delta)

    async def delete(self, ref: ItemView) -> None:
        """
        Remove an item.

        Args:
            ref (ItemView): What `post` returned.
        """
        await ref.end_stream()
        await ref.remove()

    def decode_interaction(
        self, payload: Button.Pressed | Select.Changed
    ) -> Interaction:
        """
        Turn a click on a card's button, or a choice in its list, into an interaction.

        Args:
            payload (Button.Pressed | Select.Changed): Textual's message for it.

        Returns:
            Interaction: The item, the button or the list with its value, and the values
                of the card's selects and inputs.
        """
        widget: CardButton | CardSelect
        value: Any
        if isinstance(payload, Select.Changed):
            assert isinstance(payload.select, CardSelect)
            widget = payload.select
            widget_id, value = widget.name or "", payload.value
        else:
            assert isinstance(payload.button, CardButton)
            widget = payload.button
            widget_id, value = widget.widget_id, widget.widget_value
        view = widget.query_ancestor(ItemView)
        return Interaction(
            item_id=view.item_id,
            widget_id=widget_id,
            value=value,
            values=card_values(view),
        )

    async def set_status(self, status: Status, suggestions: Sequence[str]) -> None:
        """
        Tell the app what the chat does now.

        Args:
            status (Status): idle, running or waiting.
            suggestions (Sequence[str]): The messages to offer.
        """
        self.view.post_message(Conversation.StatusChanged(status, suggestions))


def _line(item: Item) -> tuple[str, ...]:
    """What an item shows besides its card."""
    if isinstance(item, ToolItem):
        return (item.status, item.text if item.status == "failed" else "")
    if isinstance(item, ApprovalItem):
        return (item.status,)
    if isinstance(item, MessageItem | NoticeItem):
        return (item.text,)
    return ()


def _tool_line(item: ToolItem) -> Content:
    """A tool call as one line: a sign, the name in words and, until it is done, the status."""
    sign, color = _TOOL_SIGNS[item.status]
    status = "" if item.status == "done" else f" · {TOOL_STATUS[item.status]}"
    return Content.assemble((sign, color), f" {plain(tool_label(item.name))}{status}")
