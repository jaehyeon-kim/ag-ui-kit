"""The web channel: draws the items of a chat as NiceGUI elements and updates them in place."""

from __future__ import annotations

import copy
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from nicegui import ui

from ag_ui_kit.channels import Channel, ChannelCapabilities, Interaction
from ag_ui_kit.client.items import (
    ApprovalItem,
    Item,
    MessageItem,
    NoticeItem,
    ToolItem,
)
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.session import Status
from ag_ui_kit.models import Button, Card, Select
from ag_ui_kit.web.cards import draw_card
from ag_ui_kit.web.markdown import draw_markdown, prepare
from ag_ui_kit.web.theme import chart_theme, load_styles

_log = logging.getLogger("ag_ui_kit.web")

# Each status has a shape of its own, so that the colour is never the only sign
_TOOL_ICONS = {
    "running": "sym_r_progress_activity",
    "waiting": "sym_r_schedule",
    "done": "sym_r_check",
    "denied": "sym_r_block",
    "failed": "sym_r_error",
}

_MARK_SCROLLED = """(event) => event.target.parentElement.toggleAttribute(
    "data-scrolled", event.target.scrollTop < -120)"""
_GO_TO_END = """(event) => agk.end(
    event.currentTarget.parentElement.querySelector(".agk-area"))"""


@dataclass
class _Action:
    """What the user did on a card, before it is read as an interaction."""

    item_id: str
    widget: Button | Select
    value: Any
    values: dict[str, Any]


@dataclass
class _View:
    """One item on the page."""

    element: ui.column
    markdown: ui.markdown | None = None
    actions: ui.row | None = None
    drawn: Any = field(default=None)
    """What the view shows now. An equal item is not drawn again, so that a text the user is
    typing into a card stays."""


class WebChannel(Channel):
    """Draws the items of a chat into the current place of a NiceGUI page."""

    capabilities = ChannelCapabilities(live=True, streams=True, edits=True)

    def __init__(
        self,
        components: ComponentRegistry | None = None,
        *,
        on_interaction: Callable[[Interaction], Any] | None = None,
        on_status: Callable[[Status, list[str]], None] | None = None,
        labels: Labels | None = None,
        draw_actions: Callable[[MessageItem], None] | None = None,
        on_retry: Callable[[], Any] | None = None,
    ) -> None:
        """Prepare the channel. `start` draws it.

        Args:
            components: Functions that draw NiceGUI elements in place of a card.
            on_interaction: Called with each click and choice of the user. When it returns
                False, a list goes back to the choice it had before.
            on_status: Called with the status of the chat and the messages to offer.
            labels: The texts of the interface.
            draw_actions: Draws the buttons below a complete answer.
            on_retry: Called when the user wants a broken run to start again.
        """
        self._components = components or ComponentRegistry()
        self._on_interaction = on_interaction
        self._on_status = on_status
        self._labels = labels or Labels()
        self._draw_actions = draw_actions
        self._on_retry = on_retry
        self._area: ui.element | None = None
        self._list: ui.column | None = None
        self._working: ui.element | None = None

    async def start(self) -> None:
        """Draw the empty list of items at the current place of the page."""
        # A browser keeps a reversed column at its end while the content grows, and leaves it
        # where it is once the user has scrolled up. The margin keeps a short chat at the top.
        load_styles()
        view = ui.element("div").classes("agk agk-view")
        with view:
            self._area = ui.element("div").classes("agk-area")
            # The browser alone knows how far the user has scrolled up
            self._area.on("scroll", js_handler=_MARK_SCROLLED)
            self._draw_end_button()
        with self._area, ui.column().classes("agk-column"):
            self._list = ui.column().classes("agk-list")
            # A screen reader reads what is added, as it reads any other chat
            self._list.props("role=log aria-live=polite")
            self._working = ui.element("div").classes("agk-working")
            self._working.props("aria-hidden=true").set_visibility(False)
            with self._working:
                for _ in range(3):
                    ui.element("span")
        texts = json.dumps([self._labels.copy_code, self._labels.copied])
        view.client.run_javascript(
            f"agk.watch(getHtmlElement({self._area.id}), ...{texts})"
        )

    async def stop(self) -> None:
        """Let go of the page. Its elements go with the page."""
        self._area = self._list = self._working = None

    def render(self, card: Card) -> ui.card:
        """Draw a card at the current place of the page, without passing clicks on.

        Args:
            card: The card.

        Returns:
            The NiceGUI element.
        """
        return draw_card(card)

    async def post(self, item: Item) -> _View:
        """Add an item at the end of the list.

        Args:
            item: The item.

        Returns:
            The view of the item.
        """
        assert self._list is not None, "the channel is not started"
        with self._list:
            kind = item.role if isinstance(item, MessageItem) else item.kind
            view = _View(ui.column().classes(f"agk-item agk-{kind}"))
        self._draw(view, item)
        if isinstance(item, MessageItem) and item.role == "user":
            self._show_end()
        return view

    async def update(self, ref: _View, item: Item) -> None:
        """Draw an item again, if something visible changed.

        Args:
            ref: The view of the item.
            item: The item as it is now.
        """
        if isinstance(item, MessageItem) and ref.markdown is not None:
            ref.markdown.set_content(prepare(item.text))
            self._show_actions(ref, item)
        else:
            self._draw(ref, item)

    async def stream(self, ref: _View, item: MessageItem, delta: str) -> None:
        """Show the text of a message up to now.

        Args:
            ref: The view of the message.
            item: The message.
            delta: The new piece, which the text holds already.
        """
        if ref.markdown is not None:
            ref.markdown.set_content(prepare(item.text))

    async def delete(self, ref: _View) -> None:
        """Remove an item from the page.

        Args:
            ref: The view of the item.
        """
        ref.element.delete()

    def decode_interaction(self, payload: _Action) -> Interaction:
        """Read a click or a choice on a card.

        Args:
            payload: The action, as the card reports it.

        Returns:
            The interaction.
        """
        return Interaction(
            item_id=payload.item_id,
            widget_id=payload.widget.id,
            value=payload.value,
            values=payload.values,
        )

    async def set_status(self, status: Status, suggestions: list[str]) -> None:
        """Pass the status on to the page around the list.

        Args:
            status: The status of the session.
            suggestions: The messages to offer.
        """
        if self._working is not None:
            self._working.set_visibility(status == "running")
        if self._list is not None:
            # The buttons of an answer need a session without a run
            busy = status != "idle"
            self._list.classes(
                add="agk-busy" if busy else "", remove="" if busy else "agk-busy"
            )
        if self._on_status is not None:
            self._on_status(status, suggestions)

    def _draw_end_button(self) -> None:
        """Draw the button to the newest message, which shows once the user scrolled up."""
        text = self._labels.newest_message
        button = ui.button(icon="sym_r_arrow_downward", color=None)
        button.classes("agk-button agk-button-default agk-newest").props("unelevated")
        button.props["aria-label"] = button.props["title"] = text
        button.on("click", js_handler=_GO_TO_END)

    def _show_end(self) -> None:
        """Go back to the end of the chat, where 0 is the end of a reversed column."""
        if self._area is not None:
            self._area.client.run_javascript(
                f"getHtmlElement({self._area.id}).scrollTop = 0"
            )

    def _draw(self, view: _View, item: Item) -> None:
        """Draw an item into its view."""
        native = self._components.find(item.kind, item.name) is not None
        # The session changes an item in place, so what is compared has to be a copy
        look = copy.deepcopy((_line(item), item.card, item.data if native else None))
        if view.drawn == look:
            return
        view.drawn = look
        view.element.clear()
        if isinstance(item, ApprovalItem):
            is_open = item.status == "open"
            view.element.classes(
                add="agk-open" if is_open else "", remove="" if is_open else "agk-open"
            )
        with view.element:
            if isinstance(item, MessageItem):
                _draw_message(view, item)
                self._show_actions(view, item)
                return
            if isinstance(item, NoticeItem):
                self._draw_notice(item)
                return
            if isinstance(item, ToolItem):
                _draw_tool(item, self._labels)
            if native and self._draw_component(item):
                if isinstance(item, ApprovalItem):
                    self._draw_card(item, item.controls)
            elif item.card is not None:
                self._draw_card(item, item.card)

    def _show_actions(self, view: _View, item: MessageItem) -> None:
        """Draw the buttons of an answer, once it is complete."""
        if self._draw_actions is None or view.markdown is None:
            return
        if not item.done or not item.text.strip():
            return
        if view.actions is None:
            with view.element:
                view.actions = ui.row().classes("agk-message-actions")
        view.actions.clear()
        with view.actions:
            self._draw_actions(item)

    def _draw_notice(self, item: NoticeItem) -> None:
        """Draw a line about the chat, an error on a ground of its own."""
        with ui.row().classes(f"agk-notice-line agk-notice-{item.level}"):
            ui.icon("sym_r_error" if item.level == "error" else "sym_r_info")
            ui.label(item.text).classes("agk-text")
            if item.retry and self._on_retry is not None:
                button = ui.button(
                    self._labels.try_again, color=None, on_click=self._on_retry
                )
                button.classes("agk-button agk-button-default agk-retry")
                button.props("no-caps unelevated")

    def _draw_component(self, item: Item) -> bool:
        """Draw an item with the application's own function.

        Returns:
            Whether it was drawn. The card takes the place of a function that fails.
        """
        if isinstance(item, ToolItem) and item.status != "done":
            return False
        with ui.column().classes("agk-component") as place:
            try:
                self._components.draw(item)
                _style_charts(place)
            except Exception:  # noqa: BLE001
                _log.exception("the component for %s %r failed", item.kind, item.name)
                place.delete()
                return False
        return True

    def _draw_card(self, item: Item, card: Card) -> None:
        """Draw a card whose clicks reach the session."""

        def act(widget: Button | Select, value: Any, values: dict[str, Any]) -> Any:
            if self._on_interaction is None:
                return None
            action = _Action(item.id, widget, value, values)
            return self._on_interaction(self.decode_interaction(action))

        draw_card(card, act)


def _line(item: Item) -> tuple[Any, ...]:
    """Return what an item shows besides its card."""
    if isinstance(item, MessageItem):
        return (item.role, item.text)
    if isinstance(item, ToolItem):
        return (item.status, item.arguments, item.text)
    if isinstance(item, NoticeItem):
        return (item.text, item.level, item.retry)
    return ()


def _draw_message(view: _View, item: MessageItem) -> None:
    """Draw a message: the user's as plain text, the agent's as Markdown."""
    if item.role == "user":
        ui.label(item.text).classes("agk-bubble")
        return
    view.markdown = draw_markdown(item.text)


def _draw_tool(item: ToolItem, labels: Labels) -> None:
    """Draw a tool call as one line that opens to its name, its arguments and its result."""
    label, status = labels.tool(item.name), labels.tool_status[item.status]
    call = ui.expansion(f"{label}: {status}")
    call.classes(f"agk-call agk-call-{item.status}")
    call.props("dense header-class=agk-call-line expand-icon=sym_r_expand_more")
    with call.add_slot("header"):
        ui.icon(_TOOL_ICONS[item.status]).classes("agk-call-icon")
        ui.label(label).classes("agk-call-name")
        # The check says it already, and a screen reader does not see the check
        hidden = " agk-hidden" if item.status == "done" else ""
        ui.label(status).classes(f"agk-call-status{hidden}")
    with call:
        _draw_code("Function", item.name)
        if item.arguments:
            _draw_code("Arguments", _as_lines(item.arguments))
        if item.text:
            is_data = isinstance(item.data, dict | list)
            _draw_code("Result", _as_lines(item.data) if is_data else item.text)


def _draw_code(title: str, text: str) -> None:
    """Draw a text as it is, under a title."""
    ui.label(title).classes("agk-detail-title")
    ui.label(text).classes("agk-detail")


def _as_lines(value: Any) -> str:
    """Write a value as JSON with one entry on each line."""
    return json.dumps(value, indent=2, ensure_ascii=False, default=str)


def _style_charts(place: ui.column) -> None:
    """Give each chart of a component the colours of the chat, unless it has its own theme."""
    for element in place.descendants():
        if isinstance(element, ui.echart) and element.props.get("theme") is None:
            element.props["theme"] = chart_theme()
            # Only as SVG can a chart follow the CSS variables of the theme
            element.props["renderer"] = "svg"
