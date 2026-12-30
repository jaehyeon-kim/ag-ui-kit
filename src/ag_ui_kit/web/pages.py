"""The pages of an agent on the web: a frame that keeps each of them apart, and what it may ask.

A page is code that nobody has checked. It runs in a frame inside a frame, both without an
origin, under a content policy that this module sends as a header. What a page asks for comes
back as a message, and the browser of the user could write any message, so everything is checked
again here.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from collections.abc import Callable, Sequence
from functools import cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import Response
from nicegui import app, background_tasks, ui
from nicegui.events import GenericEventArguments

from ag_ui_kit.client.a2ui import web_address
from ag_ui_kit.client.apps import is_origin, title_of
from ag_ui_kit.client.errors import AgUiKitError, PageError, PageStateError
from ag_ui_kit.client.items import ActivityItem, Attachment
from ag_ui_kit.client.labels import fill
from ag_ui_kit.client.page_requests import download_of, state_of, visible_text
from ag_ui_kit.client.session import ChatSession
from ag_ui_kit.config import (
    MAX_PAGE_CALLS,
    MAX_PAGE_HEIGHT,
    MAX_PAGE_TEXT,
    MAX_VIEW_STATE,
    PAGE_GOODBYE,
)
from ag_ui_kit.web.elements import icon_button, switch

_log = logging.getLogger("ag_ui_kit.web")

_FRAME = Path(__file__).with_name("frame.html").read_text(encoding="utf-8")
_ADDRESS = "/_ag_ui_kit/frame"
_MAX_SERVERS = 100
_MAX_REFUSALS = 3
"""How often a user says no before the page is not heard any more."""

_INVALID = -32602
_NOT_NOW = -32603
"""The errors for a state that is never saved, and for one that a later try may save."""


def content_policy(connects_to: list[str], loads_from: list[str]) -> str:
    """Write the policy that the browser holds a page to.

    Args:
        connects_to: The servers that its scripts may ask.
        loads_from: The servers that it may load pictures, scripts, styles and fonts from.

    Returns:
        The value of the header `Content-Security-Policy`. It never holds `'self'`, which
        would be the server of the chat.
    """
    servers = "".join(
        f" {name}" for name in loads_from[:_MAX_SERVERS] if is_origin(name)
    )
    asked = " ".join(name for name in connects_to[:_MAX_SERVERS] if is_origin(name))
    asked = asked or "'none'"
    return "; ".join(
        [
            "sandbox allow-scripts allow-forms",
            "default-src 'none'",
            f"script-src 'unsafe-inline' 'unsafe-eval' blob: data:{servers}",
            f"style-src 'unsafe-inline' blob: data:{servers}",
            f"img-src blob: data:{servers}",
            f"font-src blob: data:{servers}",
            f"media-src blob: data:{servers}",
            f"connect-src {asked}",
            "worker-src blob:",
            # It also holds for the address that the page itself may go to
            "frame-src 'none'",
            "object-src 'none'",
            "form-action 'none'",
            "base-uri 'none'",
            "webrtc 'block'",
        ]
    )


def connection_list(connects_to: list[str], loads_from: list[str]) -> str:
    """Write the list of servers that the browser opens a connection to at all.

    The content policy does not cover WebRTC, nor a link that loads a page ahead. Chrome has
    this list since version 152, and other browsers ignore it.

    Args:
        connects_to: The servers that the scripts of a page may ask.
        loads_from: The servers that it may load from.

    Returns:
        The value of the header `Connection-Allowlist`.
    """
    names = dict.fromkeys([*connects_to[:_MAX_SERVERS], *loads_from[:_MAX_SERVERS]])
    servers = " ".join(f'"{name}/*"' for name in names if is_origin(name))
    return f"({servers})"


@cache
def _serve_frame() -> None:
    """Serve the document that stands between a chat and a page, once for all chats."""

    @app.get(_ADDRESS, include_in_schema=False)
    def frame(connect: str = "", load: str = "") -> Response:
        return Response(
            _FRAME,
            media_type="text/html",
            headers={
                "Content-Security-Policy": content_policy(
                    connect.split(), load.split()
                ),
                "Connection-Allowlist": connection_list(connect.split(), load.split()),
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "X-DNS-Prefetch-Control": "off",
                "Cache-Control": "no-store",
            },
        )


class PageView:
    """One page of the agent in the chat, with its title and the questions that it asks."""

    def __init__(
        self, session: ChatSession, item: ActivityItem, refusals: Counter[str]
    ) -> None:
        """Draw the title at the current place, and load the page.

        Args:
            session: The conversation.
            item: The item, for which `session.is_page` is true.
            refusals: How often the user said no, by the id of the item. It belongs to
                the chat, because a page that changes gets a new view.
        """
        _serve_frame()
        self._session = session
        self._item = item
        self._labels = session.labels
        self._calls = 0
        self._waits_for_result = False
        self._refusals = refusals
        self._refuse_open: Callable[[], None] | None = None
        self._unsaved: list[int] = []
        self._state: dict[str, Any] = {}
        self._told = ""
        title = title_of(item, session.labels)
        # In full screen the browser puts a dialog above all else, without loading it again
        with ui.element("dialog").classes("agk-app") as self._root:
            self._root.props("open").props["aria-label"] = title
            with ui.row().classes("agk-app-title"):
                ui.icon("sym_r_web_asset").props("aria-hidden=true")
                ui.label(title).classes("agk-app-name")
                ui.label(self._labels.page_note).classes("agk-small")
                for name, icon, label in (
                    ("larger", "sym_r_open_in_full", self._labels.page_larger),
                    ("smaller", "sym_r_close_fullscreen", self._labels.page_smaller),
                ):
                    button = icon_button(icon, label).classes(f"agk-app-{name}")
                    is_larger = json.dumps(name == "larger")
                    button.on(
                        "click",
                        js_handler=f"(event) => agk.fillFrom(event, {is_larger})",
                    )
            self._line = ui.row().classes("agk-notice-line agk-app-line")
            self._line.props("role=status")
            self._place = ui.element("div").classes("agk-app-place")
            self._question = ui.column().classes("agk-app-question")
            self._question.props("role=status").set_visibility(False)
            self._context = ui.column().classes("agk-app-context")
            self._context.set_visibility(False)
        self._place.on("page", self._hear, js_handler="(event) => emit(event.detail)")
        self._title = title
        self._draw_context()
        self._load()

    def _load(self) -> None:
        """Load the page, for the first time or again."""
        self._say(self._labels.page_loading)
        background_tasks.create(self._open(), name="ag-ui-kit page")

    async def _open(self) -> None:
        """Get the page and give it to a new frame."""
        try:
            page = await self._session.open_page(self._item)
        except Exception as error:  # noqa: BLE001
            known = isinstance(error, AgUiKitError)
            if not known:
                _log.exception("the function that asks the MCP server failed")
            reason = str(error).rstrip(".") if known else type(error).__name__
            self._say(fill(self._labels.page_failed, reason=reason), is_problem=True)
            await self._session.report(error)
            return
        apps = self._session.apps
        settings = {
            "address": _ADDRESS,
            "title": self._title,
            "html": page.html,
            "isApp": page.is_app,
            "connectsTo": page.connects_to,
            "loadsFrom": page.loads_from,
            "arguments": page.arguments,
            "result": page.result,
            "hasTools": page.is_app and apps is not None and bool(apps.allowed_tools),
            "tallest": MAX_PAGE_HEIGHT,
            "hasResult": page.has_result,
            "fullScreen": apps is not None and apps.full_screen,
            "modes": page.display_modes,
            "prefersFullScreen": page.prefers_full_screen,
            "hasContext": page.has_context,
            "stateLimit": MAX_VIEW_STATE if page.is_app else 0,
            "state": self._item.view_state,
        }
        self._waits_for_result = not page.has_result
        self._run("openPage", settings)
        self.show_status()

    def show_status(self) -> None:
        """Show what the agent gets, and tell an app without a result how the run ended."""
        # The same app in another window may have changed it
        self._draw_context()
        # A run that waits for an answer of the user can still bring the result
        if not self._waits_for_result or self._session.status != "idle":
            return
        self._waits_for_result = False
        reason = "" if self._session._ended_well else "The run ended before the result."
        self._run("endCall", reason)

    async def close(self) -> None:
        """Let the page save its work, for a short time, before it is removed."""
        self._close_question()
        if self._place.is_deleted or not self._place.client.has_socket_connection:
            return
        code = f"return await agk.closePage(getHtmlElement({self._place.id}), {PAGE_GOODBYE})"
        try:
            await self._place.client.run_javascript(code, timeout=PAGE_GOODBYE * 2)
        except TimeoutError:
            _log.debug("a page did not say in time that it can be removed")

    def _run(self, name: str, *values: Any) -> None:
        """Call a function of `chat.js` for the place of the page."""
        if self._place.is_deleted:
            return
        texts = json.dumps(values)
        self._place.client.run_javascript(
            f"agk.{name}(getHtmlElement({self._place.id}), ...{texts})"
        )

    def _say(self, text: str, *, is_problem: bool = False) -> None:
        """Show a line in place of the page, or none."""
        if self._line.is_deleted:
            return
        self._line.clear()
        self._line.set_visibility(bool(text))
        self._place.set_visibility(not is_problem)
        switch(self._line, "agk-notice-error", on=is_problem)
        with self._line:
            ui.label(text).classes("agk-text")
            if is_problem:
                again = ui.button(
                    self._labels.try_again, color=None, on_click=self._load
                )
                again.classes("agk-button agk-button-default agk-retry")
                again.props("no-caps unelevated")

    async def _hear(self, event: GenericEventArguments) -> None:
        """Take what the browser says about the page, or what the page asks for."""
        detail = event.args if isinstance(event.args, dict) else {}
        state = detail.get("state")
        if state == "open":
            self._say("")
        elif state in ("closed", "failed"):
            self._close_question()
            reason = (
                self._labels.page_closed
                if state == "closed"
                else fill(self._labels.page_failed, reason="its frame did not open")
            )
            self._say(reason, is_problem=True)
        if not isinstance(key := detail.get("key"), int):
            return
        params = detail.get("params")
        await self._answer(
            key, detail.get("method"), params if isinstance(params, dict) else {}
        )

    async def _answer(self, key: int, method: Any, params: dict[str, Any]) -> None:
        """Answer one request of the page."""
        if method == "tools/call":
            await self._call(key, params)
        elif method == "ui/open-link":
            url = params.get("url")
            address = web_address(url) if isinstance(url, str) else ""
            if address:
                self._ask(key, self._labels.page_open_link, address, address=address)
            else:
                self._refuse(key, "this address is not one of the web")
        elif method == "ui/message":
            text = _message(params)
            if text:
                self._ask(key, self._labels.page_send, text)
            else:
                self._refuse(key, "a message holds text, and not too much of it")
        elif method == "ui/download-file":
            self._download(key, params)
        elif method == "ui/update-model-context":
            await self._take_context(key, params)
        elif method == "ui/set-view-state":
            await self._save_state(key, params)
        else:
            self._refuse(key, "the chat does not do this", code=-32601)

    def _download(self, key: int, params: dict[str, Any]) -> None:
        """Ask the user whether a page may give them a file."""
        try:
            files, link = download_of(params)
        except PageError as error:
            self._refuse(key, str(error))
            return
        address = web_address(link) if link else ""
        if address:
            self._ask(key, self._labels.page_download, address, address=address)
        elif files:
            names = "\n".join(f"{file.name} ({_size(file.size)})" for file in files)
            self._ask(key, self._labels.page_download, names, files=files)
        else:
            self._refuse(key, "this address is not one of the web")

    async def _take_context(self, key: int, params: dict[str, Any]) -> None:
        """Keep what a page tells the agent, and show the user what it is."""
        try:
            text = self._session.set_page_context(self._item, params)
        except PageError as error:
            self._refuse(key, str(error))
            return
        is_new = text != self._told
        self._draw_context()
        self._run("answerPage", key, {}, None)
        if is_new:
            # The other windows of the conversation show it too
            await self._session._change(self._item)

    def _draw_context(self) -> None:
        """Show what the agent gets from the page now, with a button that ends it."""
        text = self._session.page_context(self._item)
        if text == self._told or self._context.is_deleted:
            return

        def stop() -> None:
            self._session.stop_page_context(self._item)
            self._draw_context()

        self._told = text
        self._context.clear()
        self._context.set_visibility(bool(text))
        with self._context:
            ui.label(self._labels.page_context).classes("agk-small")
            words = ui.label(text).classes("agk-text agk-app-words")
            words.props("dir=auto tabindex=0")
            button = ui.button(
                self._labels.page_context_stop, color=None, on_click=stop
            )
            button.classes("agk-button agk-button-default").props("no-caps unelevated")

    async def _save_state(self, key: int, params: dict[str, Any]) -> None:
        """Keep the state of a page. One save serves all requests that came meanwhile."""
        try:
            state_of(params)
        except PageError as error:
            self._refuse(key, str(error), code=_INVALID)
            return
        is_saving = bool(self._unsaved)
        self._unsaved.append(key)
        self._state = params
        if is_saving:
            return
        while self._unsaved:
            keys, reason, code = list(self._unsaved), "", _NOT_NOW
            try:
                await self._session.save_page_state(self._item, self._state)
            except PageError as error:
                reason = str(error)
                code = _NOT_NOW if isinstance(error, PageStateError) else _INVALID
            except Exception as error:  # noqa: BLE001 - the store of the application
                _log.exception("the state of a page could not be saved")
                reason = "the conversation is not saved"
                await self._session.report(error)
            for saved in keys:
                self._unsaved.remove(saved)
                if reason:
                    self._refuse(saved, reason, code=code)
                else:
                    self._run("answerPage", saved, {}, None)

    async def _call(self, key: int, params: dict[str, Any]) -> None:
        """Call a tool for the page, if the application allows it."""
        if self._calls >= MAX_PAGE_CALLS:
            self._refuse(key, "too many calls are open")
            return
        self._calls += 1
        try:
            result = await self._session.call_page_tool(
                self._item, params.get("name"), params.get("arguments")
            )
        except PageError as error:
            self._refuse(key, str(error))
        except Exception as error:  # noqa: BLE001
            # The page may be of another party, so it does not learn what went wrong
            _log.exception("a tool that a page called failed")
            self._refuse(key, "the tool failed")
            await self._session.report(error)
        else:
            self._run("answerPage", key, result, None)
        finally:
            self._calls -= 1

    def _refuse(self, key: int, reason: str, *, code: int = -32000) -> None:
        """Tell the page that it does not get what it asked for."""
        self._run("answerPage", key, None, {"code": code, "message": reason})

    def _ask(
        self,
        key: int,
        question: str,
        text: str,
        *,
        address: str = "",
        files: Sequence[Attachment] = (),
    ) -> None:
        """Ask the user, because a page can send a message without a click."""
        refusals = self._refusals[self._item.id]
        if self._refuse_open is not None or refusals >= _MAX_REFUSALS:
            self._refuse(key, "the user was asked already")
            return

        def refuse() -> None:
            self._refusals[self._item.id] += 1
            self._close_question()
            self._refuse(key, "the user said no")

        def agree() -> None:
            self._close_question()
            self._run("answerPage", key, {}, None)
            for file in files:
                self._root.client.download(file.data, file.name, file.media_type)
            if not address and not files:
                work = self._send(text)
                background_tasks.create(work, name="ag-ui-kit page")

        self._refuse_open = refuse
        self._question.set_visibility(True)
        with self._question:
            ui.label(question).classes("agk-small")
            words = ui.label(text).classes("agk-text agk-app-words")
            words.props("dir=auto tabindex=0")
            ui.label(self._labels.page_more).classes("agk-small agk-app-more")
            with ui.row().classes("agk-app-buttons"):
                no = ui.button(self._labels.cancel, color=None, on_click=refuse)
                no.classes("agk-button agk-button-default").props("no-caps unelevated")
                word = self._labels.open_link if address else self._labels.send
                word = self._labels.save if files else word
                yes = ui.button(word, color=None, on_click=agree)
                yes.classes("agk-button agk-button-primary agk-app-yes")
                yes.props("no-caps unelevated")
                if address:
                    # A link that the user presses, which no browser takes for a popup
                    yes.props["href"] = address
                    yes.props["target"] = "_blank"
                    yes.props["rel"] = "noopener noreferrer"
                    yes.tooltip(urlsplit(address).hostname or "")
        yes.client.run_javascript(f"agk.askUser(getHtmlElement({yes.id}))")

    async def _send(self, text: str) -> None:
        """Send a message that the page wrote and the user agreed to."""
        try:
            await self._session.send_later(text)
        except AgUiKitError as error:
            with self._root:
                ui.notify(str(error), type="warning", position="top")

    def _close_question(self) -> None:
        """Take the open question away."""
        self._refuse_open = None
        self._question.clear()
        self._question.set_visibility(False)


def _size(count: int) -> str:
    """Write the size of a file as people read it."""
    return f"{count} B" if count < 1000 else f"{count / 1000:.1f} kB"


def _message(params: dict[str, Any]) -> str:
    """Return the text of a message that a page wrote, or nothing for one that is refused."""
    content = params.get("content")
    parts = content if isinstance(content, list) else [content]
    texts = []
    for part in parts:
        if not isinstance(part, dict) or part.get("type") != "text":
            return ""
        texts.append(str(part.get("text", "")))
    text = visible_text("\n".join(texts))
    return text if len(text) <= MAX_PAGE_TEXT else ""
