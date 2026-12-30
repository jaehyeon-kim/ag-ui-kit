"""The list of conversations beside the chat, or over it on a narrow screen."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import timedelta
from functools import partial
from typing import Any, Literal

from nicegui import background_tasks, ui

from ag_ui_kit.client import ChatSession, Conversation
from ag_ui_kit.client.errors import StoreError
from ag_ui_kit.client.export import Form
from ag_ui_kit.client.labels import fill
from ag_ui_kit.config import OLD_DAYS
from ag_ui_kit.web.elements import (
    ON_ESCAPE,
    ON_SHORT_ENTER,
    draw_menu,
    focus,
    icon_button,
    switch,
)

_PAGE = 30
"""How many conversations the list shows at first, and how many "Show more" adds."""
_MANY = "*"
"""Stands for the deletion of more than one conversation, where a change has an id."""


class History:
    """The conversations of one user, with a line for each."""

    def __init__(
        self,
        session: ChatSession,
        *,
        do: Callable[[Awaitable[Any]], None],
        on_new: Callable[[], None],
    ) -> None:
        """Draw the list at the current place of the page.

        Args:
            session: The session, which keeps its conversations.
            do: Follows work of the session in the background, and shows an error.
            on_new: Called when the user wants to write a new conversation.
        """
        self._session = session
        self._labels = session.labels
        self._do = do
        self._on_new = on_new
        self._limit = _PAGE
        self._reads = 0
        self._drawn: Any = None
        # The line that the user renames or deletes, which nothing may draw again
        self._changing: str | None = None
        self._opener: ui.button | None = None
        self._veil = ui.element("div").classes("agk-veil")
        self._veil.on("click", self.hide)
        with ui.element("nav").classes("agk-history") as self._place:
            self._place.props["aria-label"] = self._labels.conversations
            self._place.on("keydown.escape.stop", self.hide, js_handler=ON_ESCAPE)
            with ui.row().classes("agk-history-head"):
                self._new = ui.button(
                    self._labels.new_conversation,
                    icon="sym_r_edit_square",
                    color=None,
                    on_click=self._start_new,
                )
                self._new.classes("agk-button agk-button-quiet agk-history-new")
                self._new.props("no-caps unelevated align=left")
                self._close = icon_button(
                    "sym_r_close", self._labels.close_conversations, self.hide
                ).classes("agk-narrow")
            self._search = ui.input(placeholder=self._labels.search_conversations)
            self._search.classes("agk-input agk-history-search")
            self._search.props("borderless dense debounce=250 clearable type=search")
            self._search.props("clear-icon=sym_r_close maxlength=200")
            self._search.props["aria-label"] = self._labels.search_conversations
            self._search.on_value_change(self._look_for)
            self._list = ui.element("div").classes("agk-history-list")
            self._list.props["role"] = "list"
            self._foot = ui.element("div").classes("agk-history-foot")
            self._draw_foot()
        self._show_tools(has_any=False)

    def draw_opener(self) -> None:
        """Draw the button that shows the list on a narrow screen."""
        self._opener = icon_button(
            "sym_r_menu", self._labels.conversations, self.show
        ).classes("agk-narrow agk-history-opener")
        self._opener.props["aria-expanded"] = "false"

    def show(self) -> None:
        """Show the list over the chat."""
        self._set_open(True)
        focus(self._new)
        # Another window may have changed it meanwhile
        self.refresh()

    @property
    def is_open(self) -> bool:
        """Whether the list lies over the chat."""
        return "agk-history-open" in self._place.classes

    def hide(self) -> None:
        """Close the list on a narrow screen. Beside the chat it stays."""
        if self._changing is not None:
            self._end_change()
            return
        if self._set_open(False) and self._opener is not None:
            focus(self._opener)

    def refresh(self) -> None:
        """Read the list again in the background, and draw it when something changed."""
        background_tasks.create(self._refresh(), name="ag-ui-kit conversations")

    def _set_open(self, is_open: bool) -> bool:
        """Open or close the list, and tell whether that changed something."""
        was_open = self.is_open
        for element in (self._place, self._veil):
            switch(element, "agk-history-open", on=is_open)
        if self._opener is not None:
            self._opener.props["aria-expanded"] = str(is_open).lower()
        return was_open != is_open

    def _look_for(self) -> None:
        """Show what fits to the words in the box, from the first page on."""
        self._limit = _PAGE
        self.refresh()

    def _show_tools(self, *, has_any: bool) -> None:
        """Offer to search and to delete only where there is something."""
        self._search.set_visibility(has_any)
        self._foot.set_visibility(has_any)

    async def _refresh(self) -> None:
        """Read the list, and draw it unless a later reading is under way."""
        self._reads += 1
        read, search = self._reads, str(self._search.value or "").strip()
        found: list[Conversation] | str
        try:
            found = await self._session.list_conversations(
                limit=self._limit + 1, search=search
            )
        except StoreError as error:
            found = str(error)
        if read != self._reads or self._changing is not None or self._list.is_deleted:
            return
        now = (found, self._session.thread_id, self._limit, search)
        if now == self._drawn:
            return
        self._drawn = now
        self._show_tools(
            has_any=bool(search) or not isinstance(found, str) and bool(found)
        )
        self._list.clear()
        with self._list:
            if not found or isinstance(found, str):
                none = self._labels.no_conversations
                text = found or (self._labels.no_conversation_found if search else none)
                ui.label(str(text)).classes("agk-small agk-history-none")
                return
            for conversation in found[: self._limit]:
                self._draw_line(conversation)
            if len(found) > self._limit:
                more = ui.button(
                    self._labels.more_conversations, color=None, on_click=self._add_page
                )
                more.classes("agk-button agk-button-quiet").props("no-caps unelevated")

    def _add_page(self) -> None:
        """Show more of the older conversations."""
        self._limit += _PAGE
        self.refresh()

    def _draw_line(self, conversation: Conversation) -> None:
        """Draw one conversation, which opens with a click."""
        is_open = conversation.id == self._session.thread_id
        with ui.element("div").classes("agk-history-line") as line:
            line.props["role"] = "listitem"
            title = ui.button(
                conversation.title,
                color=None,
                on_click=partial(self._open, conversation.id),
            )
            title.classes("agk-button agk-button-quiet agk-history-title")
            title.props("no-caps unelevated align=left")
            title.props["title"] = conversation.title
            if len(self._session.agent_names) > 1:
                with title:
                    name = conversation.agent or self._session.agent_names[0]
                    ui.label(name).classes("agk-history-agent")
            state = {
                "running": self._labels.conversation_running,
                "waiting": self._labels.conversation_waiting,
            }.get(conversation.status)
            if conversation.pinned:
                with title:
                    pin = ui.icon("sym_r_keep").classes("agk-history-pin")
                    pin.props["role"] = "img"
                    pin.props["aria-label"] = self._labels.pinned
            if state is not None:
                with title:
                    sign = ui.element("span").classes("agk-history-sign")
                    sign.classes(f"agk-history-{conversation.status}")
                    sign.props["role"] = "img"
                    sign.props["aria-label"] = sign.props["title"] = state
            if is_open:
                line.classes("agk-history-now")
                title.props["aria-current"] = "true"
            labels, pinned, key = self._labels, conversation.pinned, conversation.id
            entries: list[tuple[str, Callable[[], None]]] = [
                (
                    labels.unpin if pinned else labels.pin,
                    lambda: self._do(self._session.pin(key, not pinned)),
                ),
                (labels.rename, partial(self._change, "rename", line, conversation)),
                (labels.export_markdown, partial(self._export, key, "markdown")),
                (labels.export_json, partial(self._export, key, "json")),
            ]
            if conversation.status != "running":
                # The run would save the conversation again
                entries.append(
                    (labels.delete, partial(self._change, "delete", line, conversation))
                )
            draw_menu(f"{labels.more_actions}: {conversation.title}", entries)

    def _export(self, conversation_id: str, form: Form) -> None:
        """Let the browser save a conversation as a file."""

        async def save() -> None:
            export = await self._session.export(conversation_id, form)
            ui.download.content(export.text, export.name)

        self._do(save())

    def _draw_foot(self) -> None:
        """Draw the button that deletes more than one conversation."""
        self._foot.clear()
        with self._foot:
            button = ui.button(
                self._labels.delete_many, color=None, on_click=self._ask_for_many
            )
            button.classes("agk-button agk-button-quiet agk-history-many")
            button.props("no-caps unelevated align=left")

    def _ask_for_many(self) -> None:
        """Ask which conversations to delete, because nothing brings them back."""
        if self._changing is not None:
            return
        self._changing = _MANY

        def delete(older_than: timedelta | None) -> None:
            self._do(self._session.delete_all(older_than=older_than))
            self._end_change()

        self._foot.clear()
        self._foot.classes("agk-history-change")
        with self._foot:
            question = fill(self._labels.delete_many_question, days=str(OLD_DAYS))
            ui.label(question).classes("agk-history-question")
            old = timedelta(days=OLD_DAYS)
            self._draw_answers(
                (self._labels.delete_old, "danger", partial(delete, old)),
                (self._labels.delete_all, "danger", partial(delete, None)),
            )

    def _open(self, conversation_id: str) -> None:
        """Open a conversation, unless it is the open one."""
        self._set_open(False)
        if conversation_id != self._session.thread_id:
            self._do(self._session.open(conversation_id))

    def _start_new(self) -> None:
        """Start a new conversation."""
        self._set_open(False)
        self._on_new()

    def _change(
        self,
        change: Literal["rename", "delete"],
        line: ui.element,
        conversation: Conversation,
    ) -> None:
        """Put a box for the new title, or the question before a deletion, on a line."""
        if self._changing is not None:
            return
        self._changing = conversation.id
        line.clear()
        line.classes("agk-history-change")
        with line:
            if change == "rename":
                self._draw_rename(conversation)
            else:
                self._draw_delete(conversation)

    def _draw_rename(self, conversation: Conversation) -> None:
        """Draw the box for a new title."""

        def save() -> None:
            title = str(box.value or "")
            if title.strip() and title != conversation.title:
                self._do(self._session.rename(conversation.id, title))
            self._end_change()

        box = ui.input(value=conversation.title)
        box.classes("agk-input").props("borderless dense")
        box.props["aria-label"] = self._labels.rename
        box.on("keydown.enter", save, js_handler=ON_SHORT_ENTER)
        box.on("keydown.escape.stop", self._end_change, js_handler=ON_ESCAPE)
        icon_button("sym_r_check", self._labels.save, save)
        icon_button("sym_r_close", self._labels.cancel, self._end_change)
        focus(box)

    def _draw_delete(self, conversation: Conversation) -> None:
        """Ask before a conversation is deleted, because nothing brings it back."""

        def delete() -> None:
            self._do(self._session.delete(conversation.id))
            self._end_change()

        question = fill(self._labels.delete_question, title=conversation.title)
        ui.label(question).classes("agk-history-question")
        self._draw_answers((self._labels.delete, "danger", delete))

    def _draw_answers(self, *answers: tuple[str, str, Callable[[], None]]) -> None:
        """Draw the buttons below a question, and put the focus on the one that ends it."""
        with ui.row().classes("agk-actions"):
            for text, look, act in (
                *answers,
                (self._labels.cancel, "default", self._end_change),
            ):
                button = ui.button(text, color=None, on_click=act)
                button.classes(f"agk-button agk-button-{look}")
                button.props("no-caps unelevated")
                button.on("keydown.escape.stop", self._end_change, js_handler=ON_ESCAPE)
        focus(button)

    def _end_change(self) -> None:
        """Draw the lines as they were, or as the change left them."""
        if self._changing == _MANY:
            self._foot.classes(remove="agk-history-change")
            self._draw_foot()
        self._changing = self._drawn = None
        self.refresh()
        focus(self._new)
