"""The web channel: draws the items of a chat as NiceGUI elements and updates them in place."""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from functools import partial
from typing import Any

from nicegui import ui
from nicegui.events import ValueChangeEventArguments

from ag_ui_kit.channels import Channel, ChannelCapabilities, Interaction
from ag_ui_kit.client.interrupts import in_order
from ag_ui_kit.client.items import (
    ActivityItem,
    ApprovalItem,
    Item,
    MessageItem,
    NoticeItem,
    ReasoningItem,
    SubagentItem,
    ToolGroup,
    ToolItem,
)
from ag_ui_kit.client.kept import Kept
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.client.media import Media
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.session import Status
from ag_ui_kit.models import Box, Button, Card
from ag_ui_kit.web.cards import Drawing, draw_again, draw_card
from ag_ui_kit.web.elements import (
    ON_ENTER,
    focus,
    icon_button,
    style_charts,
    switch,
)
from ag_ui_kit.web.files import draw_files
from ag_ui_kit.web.markdown import draw_markdown, prepare
from ag_ui_kit.web.theme import load_styles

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

_ON_ESCAPE = "(event) => event.isComposing || emit()"

# An answer is drawn as a whole each time, on the server that all users share. So a new piece
# waits for the ones that follow it, longer when the answer takes longer to draw.
_DRAW_EVERY = 0.05
_DRAW_SHARE = 0.1


@dataclass
class _Action:
    """What the user did on a card, before it is read as an interaction."""

    item_id: str
    widget: Button | Box
    value: Any
    values: dict[str, Any]


@dataclass
class _View:
    """One item on the page."""

    element: ui.column
    markdown: ui.markdown | None = None
    actions: ui.row | None = None
    title: ui.label | None = None
    """The words of the line that says how long the agent thought."""
    late: asyncio.TimerHandle | None = None
    """Draws the pieces of text that arrived since the last time."""
    cost: float = 0
    """The seconds that the text took to draw the last time."""
    drawn: Any = field(default=None)
    """What the view shows now. An equal item is not drawn again, so that a text the user is
    typing into a card stays."""
    page_id: str = ""
    """The item whose page the view shows."""
    card: Drawing | None = None
    """The card that the view shows, whose next drawing keeps what the user typed."""


@dataclass
class _Group:
    """The line before several tool calls, which are hidden until it opens."""

    place: ui.column
    button: ui.button
    icon: ui.icon
    title: ui.label
    is_open: bool = False


@dataclass
class _Subagent:
    """The line of a sub-agent, which opens to its work."""

    line: ui.expansion
    icon: ui.icon
    title: ui.label
    description: ui.label
    reason: ui.label
    work: ui.column
    is_open: bool = True
    """What the chat has set. The browser reports another value once the user clicks."""
    is_chosen: bool = False
    """Whether the user has opened or closed it, which then stays."""


class WebChannel(Channel):
    """Draws the items of a chat into the current place of a NiceGUI page."""

    capabilities = ChannelCapabilities(streams=True, edits=True)

    def __init__(
        self,
        components: ComponentRegistry | None = None,
        *,
        on_interaction: Callable[[Interaction], Any] | None = None,
        on_status: Callable[[Status, list[str]], None] | None = None,
        labels: Labels | None = None,
        draw_actions: Callable[[MessageItem], None] | None = None,
        on_retry: Callable[[], Any] | None = None,
        tool_groups: Callable[[], list[ToolGroup]] | None = None,
        on_edit: Callable[[MessageItem, str], Any] | None = None,
        on_branch: Callable[[MessageItem], Any] | None = None,
        times: bool = False,
        draw_page: Callable[[ActivityItem], bool] | None = None,
        show_page: Callable[[str], None] | None = None,
        close_page: Callable[[str], Awaitable[None]] | None = None,
        media: Media | None = None,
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
            tool_groups: Returns the tool calls that are shown as one line.
            on_edit: Called with a message of the user and its new text. When it returns a
                task, the box sends nothing more until that has ended.
            on_branch: Called with a message of the user to go on from in a new
                conversation. Without it, no button offers that.
            times: Whether each message shows when it was written.
            draw_page: Draws a page of the agent, and returns False for another activity.
                Without it, a card shows the text beside the page.
            show_page: Called with the id of an item with a page, when the item changed.
            close_page: Called with the id of an item before its page is removed.
            media: From which server the images of a map come.
        """
        self._components = components or ComponentRegistry()
        self._on_interaction = on_interaction
        self._on_status = on_status
        self._labels = labels or Labels()
        self._draw_actions = draw_actions
        self._on_retry = on_retry
        self._tool_groups = tool_groups
        self._on_edit = on_edit
        self._on_branch = on_branch
        self._times = times
        self._draw_page = draw_page
        self._show_page = show_page
        self._close_page = close_page
        self._media = media
        # By the id of a tool call, and by that of the first call of a group
        self._tools: dict[str, _View] = {}
        self._groups: dict[str, _Group] = {}
        self._subagents: dict[str, _Subagent] = {}
        self._late: list[_View] = []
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
            self._list = ui.column().classes("agk-list agk-main")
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
        for view in list(self._late):
            self._forget_text(view)
        self._area = self._list = self._working = None

    def render(self, card: Card) -> ui.card:
        """Draw a card at the current place of the page, without passing clicks on.

        Args:
            card: The card.

        Returns:
            The NiceGUI element.
        """
        return draw_card(
            card,
            labels=self._labels,
            components=self._components,
            media=self._media,
        )

    async def post(self, item: Item) -> _View:
        """Add an item at the end of the list.

        Args:
            item: The item.

        Returns:
            The view of the item.
        """
        assert self._list is not None, "the channel is not started"
        owner = self._subagents.get(item.subagent)
        with owner.work if owner else self._list:
            kind = item.role if isinstance(item, MessageItem) else item.kind
            view = _View(ui.column().classes(f"agk-item agk-{kind}"))
        if isinstance(item, SubagentItem):
            self._draw_subagent(view, item)
        else:
            self._draw(view, item)
        if owner:
            owner.line.props["disable"] = False
        elif isinstance(item, MessageItem) and item.role == "user":
            self._show_end()
        if isinstance(item, ToolItem):
            self._tools[item.id] = view
        self._show_groups()
        return view

    async def update(self, ref: _View, item: Item) -> None:
        """Draw an item again, if something visible changed.

        Args:
            ref: The view of the item.
            item: The item as it is now.
        """
        if isinstance(item, MessageItem | ReasoningItem) and ref.markdown is not None:
            self._draw_text(ref, item)
            if isinstance(item, MessageItem):
                self._show_actions(ref, item)
        elif isinstance(item, SubagentItem):
            self._show_subagent(item)
        else:
            if ref.page_id and self._is_new(ref, item):
                await self._leave_page(ref)
            self._draw(ref, item)
            if ref.page_id and self._show_page is not None:
                self._show_page(ref.page_id)
            self._show_groups()

    async def _leave_page(self, view: _View) -> None:
        """Let the page in a view save its work before it goes."""
        page_id, view.page_id = view.page_id, ""
        if page_id and self._close_page is not None:
            await self._close_page(page_id)

    async def stream(
        self, ref: _View, item: MessageItem | ReasoningItem, delta: str
    ) -> None:
        """Show the text of a message or of reasoning up to now, or a moment later.

        Args:
            ref: The view of the item.
            item: The message or the reasoning.
            delta: The new piece, which the text holds already.
        """
        if ref.markdown is not None and ref.late is None:
            wait = max(_DRAW_EVERY, ref.cost / _DRAW_SHARE)
            loop = asyncio.get_running_loop()
            ref.late = loop.call_later(wait, self._draw_text, ref, item)
            self._late.append(ref)

    async def delete(self, ref: _View) -> None:
        """Remove an item from the page.

        Args:
            ref: The view of the item.
        """
        self._forget_text(ref)
        await self._leave_page(ref)
        ref.element.delete()
        self._tools = {
            key: view for key, view in self._tools.items() if view is not ref
        }
        self._subagents = {
            key: subagent
            for key, subagent in self._subagents.items()
            if not subagent.line.is_deleted
        }
        self._show_groups()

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
            switch(self._list, "agk-busy", on=status != "idle")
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

    def _look(self, item: Item) -> tuple[Any, ...]:
        """Return what the view of an item shows."""
        native = self._components.find(item.kind, item.name) is not None
        is_whole = native or isinstance(item, ActivityItem)
        return (_line(item), item.card, item.data if is_whole else None)

    def _is_new(self, view: _View, item: Item) -> bool:
        """Tell whether an item shows something else than its view."""
        return bool(view.drawn != self._look(item))

    def _draw(self, view: _View, item: Item) -> None:  # noqa: C901
        """Draw an item into its view."""
        if not self._is_new(view, item):
            return
        native = self._components.find(item.kind, item.name) is not None
        # The session changes an item in place, so what is compared has to be a copy
        view.drawn = copy.deepcopy(self._look(item))
        kept = view.card.kept() if view.card is not None else None
        view.card = None
        view.element.clear()
        if isinstance(item, ApprovalItem):
            is_open = item.status == "open"
            switch(view.element, "agk-open", on=is_open)
        with view.element:
            if isinstance(item, MessageItem):
                if self._times and item.time is not None and not item.subagent:
                    # The browser writes it, which alone knows the clock of the user
                    clock = ui.element("time").classes("agk-time agk-small")
                    clock.props["datetime"] = item.time.isoformat()
                _draw_message(view, item, self._labels)
                self._show_actions(view, item)
                is_of_user = item.role == "user" and not item.subagent
                if is_of_user and not item.pressed and self._on_edit is not None:
                    with ui.row().classes("agk-message-actions"):
                        icon_button(
                            "sym_r_edit",
                            self._labels.edit,
                            lambda: self._edit(view, item),
                        )
                        if self._on_branch is not None:
                            icon_button(
                                "sym_r_call_split",
                                self._labels.branch,
                                partial(self._on_branch, item),
                            )
                return
            if isinstance(item, NoticeItem):
                self._draw_notice(item)
                return
            if isinstance(item, ReasoningItem):
                self._draw_reasoning(view, item)
                return
            if isinstance(item, ToolItem):
                _draw_tool(item, self._labels)
            if (
                isinstance(item, ActivityItem)
                and self._draw_page is not None
                and self._draw_page(item)
            ):
                view.page_id = item.id
                return
            if native and self._draw_component(item):
                if isinstance(item, ApprovalItem):
                    self._draw_card(view, item, item.controls, kept)
            elif item.card is not None:
                self._draw_card(view, item, item.card, kept)

    def _show_actions(self, view: _View, item: MessageItem) -> None:
        """Draw the buttons of an answer, once it is complete."""
        if self._draw_actions is None or view.markdown is None:
            return
        if not item.done or item.subagent or not item.text.strip():
            return
        if view.actions is None:
            with view.element:
                view.actions = ui.row().classes("agk-message-actions")
        view.actions.clear()
        with view.actions:
            self._draw_actions(item)

    def _edit(self, view: _View, item: MessageItem) -> None:
        """Put a box in place of a message of the user, and say what a change removes."""

        def cancel() -> None:
            view.drawn = None
            self._draw(view, item)

        def send() -> None:
            text = str(box.value or "")
            if not text.strip() or self._on_edit is None or sent:
                # Also a second Enter
                return
            work = self._on_edit(item, text)
            if isinstance(work, asyncio.Future):
                # A change that was refused leaves the box, to try again
                sent.append(work)
                work.add_done_callback(stay)

        def stay(work: asyncio.Future[Any]) -> None:
            sent.remove(work)
            if not box.is_deleted:
                focus(box)

        sent: list[asyncio.Future[Any]] = []

        view.element.clear()
        with view.element, ui.column().classes("agk-edit"):
            if item.attachments:
                draw_files(item.attachments, name=self._labels.attachments)
            box = ui.textarea(value=item.text).classes("agk-box")
            box.props("borderless dense autogrow rows=1")
            box.props["aria-label"] = self._labels.edit
            # Shift and Enter together start a new line, as in the message box
            box.on("keydown.enter.exact", send, js_handler=ON_ENTER)
            # In an input method, Escape gives up a word and not the change
            box.on("keydown.escape.stop", cancel, js_handler=_ON_ESCAPE)
            with ui.row().classes("agk-edit-foot"):
                ui.label(self._labels.edit_note).classes("agk-small agk-edit-note")
                for label, look, act in (
                    (self._labels.cancel, "default", cancel),
                    (self._labels.send, "primary", send),
                ):
                    button = ui.button(label, color=None, on_click=act)
                    button.classes(f"agk-button agk-button-{look}")
                    button.props("no-caps unelevated")
        focus(box)

    def _draw_text(self, view: _View, item: MessageItem | ReasoningItem) -> None:
        """Draw the text of an item as it is now."""
        self._forget_text(view)
        start = time.perf_counter()
        if isinstance(item, ReasoningItem):
            self._show_thought(view, item)
        elif view.markdown is not None:
            view.markdown.set_content(prepare(item.text))
            _mark_busy(view, item)
        view.cost = time.perf_counter() - start

    def _forget_text(self, view: _View) -> None:
        """Draw no late piece of text, because all of it is drawn or its place is gone."""
        if view.late is not None:
            view.late.cancel()
            view.late = None
            self._late.remove(view)

    def _draw_reasoning(self, view: _View, item: ReasoningItem) -> None:
        """Draw what the agent thinks as one line that opens to its thoughts."""
        line = ui.expansion().classes("agk-call")
        line.props("dense header-class=agk-call-line expand-icon=sym_r_expand_more")
        with line.add_slot("header"):
            ui.icon("sym_r_neurology").classes("agk-call-icon")
            view.title = ui.label().classes("agk-call-name")
        with line:
            view.markdown = draw_markdown(item.text)
        self._show_thought(view, item)

    def _show_thought(self, view: _View, item: ReasoningItem) -> None:
        """Show the thoughts and how long they took. Without any, nothing opens."""
        if view.title is None or view.markdown is None:
            return
        text = self._labels.reasoning(item)
        view.title.set_text(text)
        view.markdown.set_content(prepare(item.text))
        for line in view.element:
            line.props["label"] = line.props["toggle-aria-label"] = text
            line.props["disable"] = not item.text.strip()
        switch(view.element, "agk-thinks", on=not item.done)

    def _draw_subagent(self, view: _View, item: SubagentItem) -> None:
        """Draw a sub-agent as one line that opens to its work."""

        def note(event: ValueChangeEventArguments[bool]) -> None:
            subagent.is_chosen = subagent.is_chosen or event.value != subagent.is_open

        with view.element:
            line = ui.expansion(value=True, on_value_change=note).classes("agk-call")
        line.props("dense header-class=agk-call-line expand-icon=sym_r_expand_more")
        with line.add_slot("header"):
            icon = ui.icon("").classes("agk-call-icon")
            title = ui.label().classes("agk-call-name")
        with line:
            description = ui.label().classes("agk-subagent-description")
            reason = ui.label().classes("agk-text agk-text-danger")
            work = ui.column().classes("agk-list agk-subagent-work")
        subagent = _Subagent(line, icon, title, description, reason, work)
        self._subagents[item.id] = subagent
        self._show_subagent(item)

    def _show_subagent(self, item: SubagentItem) -> None:
        """Show what a sub-agent does now. Its work closes once it is done."""
        subagent = self._subagents[item.id]
        text = self._labels.subagent_line(item)
        subagent.title.set_text(text)
        subagent.icon.set_name(_TOOL_ICONS[item.status])
        for label, words in (
            (subagent.description, item.description),
            (subagent.reason, item.text),
        ):
            label.set_text(words)
            label.set_visibility(bool(words))
        line = subagent.line
        line.classes(replace=f"agk-call agk-call-{item.status}")
        line.props["label"] = line.props["toggle-aria-label"] = text
        has_work = bool(subagent.work.default_slot.children)
        line.props["disable"] = not (has_work or item.description or item.text)
        if not subagent.is_chosen:
            subagent.is_open = item.status != "done"
            line.set_value(subagent.is_open)

    def _show_groups(self) -> None:
        """Put one line before several tool calls in a row, and hide or show the calls."""
        if self._tool_groups is None or self._list is None:
            return
        groups = {
            group.items[0].id: group
            for group in self._tool_groups()
            if group.items[0].id in self._tools
        }
        for first in set(self._groups) - set(groups):
            self._groups.pop(first).place.delete()
        is_open: dict[str, bool] = {}
        for first, group in groups.items():
            line = self._groups.get(first) or self._draw_group(first)
            line.title.set_text(self._labels.tool_group(group))
            status = "failed" if group.failed else "done"
            if group.running is not None:
                status = "running"
            line.icon.set_name(_TOOL_ICONS[status])
            line.button.classes(replace=f"agk-button agk-group-line agk-call-{status}")
            line.button.props["aria-expanded"] = str(line.is_open).lower()
            is_open |= {item.id: line.is_open for item in group.items}
        for key, view in self._tools.items():
            switch(view.element, "agk-grouped", on=key in is_open)
            switch(view.element, "agk-folded", on=not is_open.get(key, True))

    def _draw_group(self, first: str) -> _Group:
        """Draw the line before the first call of a group."""

        def toggle() -> None:
            group.is_open = not group.is_open
            self._show_groups()

        call = self._tools[first].element
        assert call.parent_slot is not None
        around = call.parent_slot.parent
        with around, ui.column().classes("agk-item agk-group") as place:
            button = ui.button(color=None, on_click=toggle)
            button.props("no-caps unelevated")
            with button:
                icon = ui.icon("").classes("agk-call-icon")
                title = ui.label()
                ui.icon("sym_r_expand_more").classes("agk-group-arrow")
        place.move(target_index=around.default_slot.children.index(call))
        group = self._groups[first] = _Group(place, button, icon, title)
        return group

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
                style_charts(place)
            except Exception:  # noqa: BLE001
                _log.exception("the component for %s %r failed", item.kind, item.name)
                place.delete()
                return False
        return True

    def _draw_card(
        self, view: _View, item: Item, card: Card, kept: Kept | None
    ) -> None:
        """Draw a card whose clicks reach the session, with what the user typed before."""

        def act(widget: Button | Box, value: Any, values: dict[str, Any]) -> Any:
            if self._on_interaction is None:
                return None
            action = _Action(item.id, widget, value, values)
            return self._on_interaction(self.decode_interaction(action))

        _, view.card = draw_again(
            card,
            act,
            labels=self._labels,
            components=self._components,
            media=self._media,
            before=kept,
        )
        if kept is not None and kept.given:
            # The box in which the user types is a new one
            view.element.client.run_javascript(
                f"agk.goBack(getHtmlElement({view.element.id}))"
            )


def _line(item: Item) -> tuple[Any, ...]:
    """Return what an item shows besides its card."""
    if isinstance(item, MessageItem):
        return (item.role, item.text, item.attachments)
    if isinstance(item, ToolItem):
        return (item.status, item.arguments, item.text)
    if isinstance(item, NoticeItem):
        return (item.text, item.level, item.retry)
    return ()


def _draw_message(view: _View, item: MessageItem, labels: Labels) -> None:
    """Draw a message: the user's as plain text, the agent's as Markdown."""
    if item.role == "user":
        if item.attachments:
            draw_files(item.attachments, name=labels.attachments)
        if item.text or not item.attachments:
            ui.label(item.text).classes("agk-bubble")
        return
    view.markdown = draw_markdown(item.text)
    _mark_busy(view, item)


def _mark_busy(view: _View, item: MessageItem) -> None:
    """Have a screen reader wait for a whole answer.

    Each piece draws the answer again, which would be read from its start each time.
    """
    view.element.props["aria-busy"] = str(not item.done).lower()


def _draw_tool(item: ToolItem, labels: Labels) -> None:
    """Draw a tool call as one line that opens to its name, its arguments and its result."""
    label, status = labels.tool(item.name), labels.tool_status[item.status]
    call = ui.expansion(f"{label}: {status}")
    call.classes(f"agk-call agk-call-{item.status}")
    # Without it, Quasar adds a word in the language of its own
    call.props["toggle-aria-label"] = call.text
    call.props("dense header-class=agk-call-line expand-icon=sym_r_expand_more")
    with call.add_slot("header"):
        ui.icon(_TOOL_ICONS[item.status]).classes("agk-call-icon")
        ui.label(label).classes("agk-call-name")
        # The check says it already, and a screen reader does not see the check
        hidden = " agk-hidden" if item.status == "done" else ""
        ui.label(status).classes(f"agk-call-status{hidden}")
    with call:
        _draw_code(labels.tool_function, item.name)
        if item.arguments:
            _draw_code(labels.tool_arguments, _as_lines(item.arguments))
        if item.text:
            is_data = isinstance(item.data, dict | list)
            text = _as_lines(item.data) if is_data else item.text
            if item.status == "failed":
                # The reason comes first, and then what the tool returned all the same
                rest = "" if item.data is None else f"\n\n{_as_lines(item.data)}"
                text = f"{item.text}{rest}"
            _draw_code(labels.tool_result, text)


def _draw_code(title: str, text: str) -> None:
    """Draw a text as it is, under a title."""
    ui.label(title).classes("agk-detail-title")
    ui.label(in_order(text)).classes("agk-detail")


def _as_lines(value: Any) -> str:
    """Write a value as JSON with one entry on each line."""
    return json.dumps(value, indent=2, ensure_ascii=False, default=str)
