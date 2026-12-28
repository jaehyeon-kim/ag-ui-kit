"""The chat on a page: the conversation, the suggestions and the message box."""

from __future__ import annotations

import inspect
import ipaddress
import json
import logging
from collections.abc import Awaitable, Callable, Iterable, Mapping
from contextlib import AbstractContextManager, nullcontext
from functools import partial
from typing import Any, Literal, get_args

from nicegui import app, background_tasks, core, ui

from ag_ui_kit.channels import Delivery, Interaction
from ag_ui_kit.client import (
    Agent,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    FrontendTool,
)
from ag_ui_kit.client.errors import AgUiKitError
from ag_ui_kit.client.items import MessageItem
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.client.session import (
    ActionHandler,
    ErrorHandler,
    MessageHandler,
    Status,
    Suggestions,
)
from ag_ui_kit.web.brand import Brand, address
from ag_ui_kit.web.channel import WebChannel
from ag_ui_kit.web.elements import focus, icon_button, switch
from ag_ui_kit.web.history import History
from ag_ui_kit.web.theme import Theme, load_styles
from ag_ui_kit.web.waiting import Waiting

_log = logging.getLogger("ag_ui_kit.web")

Part = Literal["title", "welcome", "footer"]
"""A part of the chat that a function of the application may draw. The title is the bar at the
top, the welcome stands in an empty chat, and the footer below the message box."""
Parts = Mapping[Part, Callable[[ChatSession], Any]]
Layout = Literal["inline", "sidebar", "popup"]
"""Where `chat` stands: in its place on the page, at the side of the window, or above a button
in its corner."""

_SESSION = "ag_ui_kit_session"
"""Where a browser tab keeps its conversation, so that it survives a reload of the page."""


def run(
    agent: str | Agent,
    *,
    title: str | None = None,
    cards: ComponentRegistry | None = None,
    components: ComponentRegistry | None = None,
    tools: Iterable[FrontendTool] = (),
    suggestions: Suggestions = (),
    context: Mapping[str, Any] | None = None,
    actions: Mapping[str, ActionHandler] | None = None,
    state: Any = None,
    headers: Mapping[str, str] | None = None,
    labels: Labels | None = None,
    message_actions: Mapping[str, MessageHandler] | None = None,
    on_rating: MessageHandler | None = None,
    on_error: ErrorHandler | None = None,
    conversations: ConversationStore | None = None,
    user: Callable[[], Any] | None = None,
    theme: Theme | None = None,
    brand: Brand | None = None,
    parts: Parts | None = None,
    host: str = "127.0.0.1",
    port: int = 8080,
    show: bool = True,
) -> None:
    """Serve a chat with an agent as a web app, until the program is stopped.

    Each browser tab has a conversation of its own, which a reload of the page keeps. With
    `conversations`, a user finds the earlier ones in a list beside the chat.

    Example:
        ```python
        from ag_ui_kit import web

        web.run("http://127.0.0.1:8000/", title="Shop Assistant")
        ```

    Args:
        agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`.
        title: Title of the chat. Without it, the name the agent gives.
        cards: Functions that turn a result, a state or an activity into a card.
        components: Functions that draw NiceGUI elements in place of a card.
        tools: Front-end tools the agent may call.
        suggestions: Messages to offer, or a function of the session that returns them after
            each run.
        context: What the agent should know, as a description and a value, or a function that
            returns the value at each run.
        actions: Functions of an interaction and the session, by the id of the button that
            starts them.
        state: The shared state the conversation starts from.
        headers: Headers for every request to an address, such as an authorization.
        labels: The texts of the interface, for another language.
        message_actions: Functions of an answer and the session, by the label of the button
            that each answer shows for them.
        on_rating: Takes an answer that the user rated good or bad, with the session.
            Without it, no rating is asked for.
        on_error: Takes each error of a run, a front-end tool or a card, for example to
            report it.
        conversations: Where to keep the conversations, which the chat lists. Without it,
            nothing is kept.
        user: Returns the name of the user of the current page, who sees no conversations
            of others. For an empty name or None, nothing is kept. `host` has to be this
            computer without it.
        theme: Colours, fonts and corners of the chat.
        brand: Logo and pictures of the speakers.
        parts: Functions of the session that draw a part of the chat with NiceGUI elements:
            `title`, `welcome` or `footer`.
        host: Address to listen on. The default is reached from this computer only.
        port: Port to listen on.
        show: Whether to open the chat in a browser.

    Raises:
        ValueError: `conversations` comes without `user`, and `host` is not this computer.
    """
    if conversations is not None and user is None and not _is_this_computer(host):
        raise ValueError(
            f"everybody who reaches {host} would see the same conversations. Give `user`, a "
            "function that returns the name of the user, or listen on 127.0.0.1"
        )
    options: dict[str, Any] = {
        "title": title,
        "cards": cards,
        "components": components,
        "tools": tuple(tools),
        "suggestions": suggestions,
        "context": context,
        "actions": actions,
        "state": state,
        "headers": headers,
        "labels": labels,
        "message_actions": message_actions,
        "on_rating": on_rating,
        "on_error": on_error,
    }

    look, signs = theme or Theme(), brand or Brand()

    async def page() -> None:
        # Before the page is sent, so that it is never seen without its styles
        load_styles()
        # The storage of a tab is known only once the browser has connected
        await ui.context.client.connected()
        name = await _name_of(user)
        session = app.storage.tab.get(_SESSION)
        # Somebody else may have signed in since the last page of this tab
        if session is None or session.user != (name or ""):
            session = app.storage.tab[_SESSION] = ChatSession(
                agent,
                **options,
                conversations=None if name is None else conversations,
                user=name or "",
            )
        ui.query(".nicegui-content").classes("p-0")
        with ui.element("div").classes(f"{look.classes()} agk-page") as place:
            place.style.update(look.variables())
            _Chat(session, look, signs, parts or {})

    ui.run(
        page,
        host=host,
        port=port,
        show=show,
        title=title or "Chat",
        favicon=signs.icon,
        dark={"light": False, "dark": True, "system": None}[look.mode],
        reload=False,
    )


def chat(
    agent: str | Agent,
    *,
    title: str | None = None,
    cards: ComponentRegistry | None = None,
    components: ComponentRegistry | None = None,
    tools: Iterable[FrontendTool] = (),
    suggestions: Suggestions = (),
    context: Mapping[str, Any] | None = None,
    actions: Mapping[str, ActionHandler] | None = None,
    state: Any = None,
    headers: Mapping[str, str] | None = None,
    labels: Labels | None = None,
    message_actions: Mapping[str, MessageHandler] | None = None,
    on_rating: MessageHandler | None = None,
    on_error: ErrorHandler | None = None,
    conversations: ConversationStore | None = None,
    user: str = "",
    theme: Theme | None = None,
    brand: Brand | None = None,
    parts: Parts | None = None,
    layout: Layout = "inline",
    is_open: bool = False,
) -> ChatSession:
    """Put a chat with an agent into the current place of a NiceGUI page.

    The chat fills the height of the element around it, which needs a height of its own. The
    conversation ends with the page.

    Example:
        ```python
        @ui.page("/")
        def page():
            with ui.column().classes("w-full h-screen"):
                web.chat("http://127.0.0.1:8000/")
        ```

    Args:
        agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`.
        title: Title of the chat. Without it, the name the agent gives.
        cards: Functions that turn a result, a state or an activity into a card.
        components: Functions that draw NiceGUI elements in place of a card.
        tools: Front-end tools the agent may call.
        suggestions: Messages to offer, or a function of the session that returns them after
            each run.
        context: What the agent should know, as a description and a value, or a function that
            returns the value at each run.
        actions: Functions of an interaction and the session, by the id of the button that
            starts them.
        state: The shared state the conversation starts from.
        headers: Headers for every request to an address, such as an authorization.
        labels: The texts of the interface, for another language.
        message_actions: Functions of an answer and the session, by the label of the button
            that each answer shows for them.
        on_rating: Takes an answer that the user rated good or bad, with the session.
            Without it, no rating is asked for.
        on_error: Takes each error of a run, a front-end tool or a card, for example to
            report it.
        conversations: Where to keep the conversations, which the chat lists. Without it,
            nothing is kept.
        user: The user of this page, who sees no conversations of others. `conversations`
            needs it.
        theme: Colours, fonts and corners of the chat.
        brand: Logo and pictures of the speakers.
        parts: Functions of the session that draw a part of the chat with NiceGUI elements:
            `title`, `welcome` or `footer`.
        layout: `inline` for the current place, `sidebar` for a panel at the side of the
            window, or `popup` for a window above a button in the corner. The button opens
            both, and they cover the page without a change to it.
        is_open: Whether a sidebar or a popup is open from the start.

    Returns:
        The conversation, for example to send a message from another part of the page.

    Raises:
        ValueError: `conversations` comes without `user`, or `layout` is unknown.
    """
    if conversations is not None and not user:
        raise ValueError(
            "everybody who opens the page would see the same conversations. Give the name of "
            "the user as `user`"
        )
    session = ChatSession(
        agent,
        title=title,
        cards=cards,
        components=components,
        tools=tools,
        suggestions=suggestions,
        context=context,
        actions=actions,
        state=state,
        headers=headers,
        labels=labels,
        message_actions=message_actions,
        on_rating=on_rating,
        on_error=on_error,
        conversations=conversations,
        user=user,
    )
    if layout not in ("inline", "sidebar", "popup"):
        raise ValueError(f"layout is {layout!r}. Use inline, sidebar or popup")
    looks = (theme or Theme(), brand or Brand(), parts or {})
    if layout == "inline":
        _Chat(session, *looks)
    else:
        _Panel(session, *looks, layout=layout, is_open=is_open)
    ui.context.client.on_delete(session.close)
    return session


class _Chat:
    """The elements of one chat on one page."""

    def __init__(
        self,
        session: ChatSession,
        theme: Theme,
        brand: Brand,
        parts: Parts,
        *,
        on_close: Callable[[], None] | None = None,
    ) -> None:
        """Draw the chat at the current place of the page and follow the session."""
        self._session = session
        self._brand = brand
        self._parts = parts
        self._labels = session.labels
        unknown = sorted(set(parts) - set(get_args(Part)))
        if unknown:
            raise ValueError(f"parts has {unknown[0]!r}. Use title, welcome or footer")
        channel = WebChannel(
            session.components,
            on_interaction=self._interact,
            on_status=self._show_status,
            labels=self._labels,
            draw_actions=self._draw_actions,
            on_retry=lambda: self._do(session.retry()),
            tool_groups=session.tool_groups,
            on_edit=lambda item, text: self._do(session.edit(item.id, text)),
        )
        self._delivery = Delivery(session, channel)
        self._title: ui.label | None = None
        self._history: History | None = None
        load_styles(theme)
        with (
            self._draw_frame(theme),
            ui.column().classes(f"{theme.classes()} agk-chat") as self._root,
        ):
            self._root.classes(brand.classes())
            self._root.style.update({**theme.variables(), **brand.variables()})
            with ui.row().classes("agk-title"):
                if self._history is not None:
                    self._history.draw_opener()
                self._draw_part("title", self._draw_title)
                if on_close is not None:
                    icon_button("sym_r_close", self._labels.close_chat, on_close)
            with ui.column().classes("agk-welcome"):
                self._draw_part("welcome", self._draw_welcome)
            self._place = ui.column().classes("agk-place")
            with (
                ui.element("div").classes("agk-bottom"),
                ui.column().classes("agk-foot"),
            ):
                self._suggestions = ui.row().classes("agk-suggestions")
                self._status = ui.label().classes("agk-status agk-small")
                self._status.props("role=status")
                self._waiting = Waiting(
                    self._labels,
                    on_change=lambda key: self._do(self._change_waiting(key)),
                    on_remove=lambda key: self._do(self._remove_waiting(key)),
                )
                self._draw_message_box()
                if "footer" in parts:
                    with ui.column().classes("agk-footer agk-small"):
                        self._draw_part("footer", lambda: None)
        client = ui.context.client
        client.on_delete(self._delivery.stop)
        # NiceGUI runs a script without pages once before it starts, and again for each visit
        if core.is_loop_running():
            self._do(self._start())

    def _draw_frame(self, theme: Theme) -> AbstractContextManager[Any]:
        """Draw the list of conversations, and the frame that holds it beside the chat."""
        if self._session.conversations is None:
            return nullcontext()
        frame = ui.element("div").classes(f"{theme.classes()} agk-frame")
        frame.style.update(theme.variables())
        with frame:
            self._history = History(self._session, do=self._do, on_new=self._start_new)
        return frame

    def _start_new(self) -> None:
        """Start a new conversation, and put the cursor into the message box."""
        self._do(self._session.new())
        self.focus()

    def _draw_part(self, name: Part, draw: Callable[[], None]) -> None:
        """Draw a part with the function of the application, or with ours."""
        function = self._parts.get(name)
        if function is None:
            draw()
        else:
            function(self._session)

    def _draw_title(self) -> None:
        """Draw the logo and the title."""
        _draw_logo(self._brand)
        self._title = ui.label(self._session.title).classes("agk-title-text")
        self._title.props("role=heading aria-level=1")

    def _draw_welcome(self) -> None:
        """Draw the greeting of an empty chat."""
        _draw_logo(self._brand)
        ui.label(self._labels.welcome).classes("agk-greeting")
        if self._labels.hint:
            ui.label(self._labels.hint).classes("agk-hint")

    def _draw_actions(self, item: MessageItem) -> None:
        """Draw the buttons below an answer: copy, rate, answer again and own ones."""
        labels, session = self._labels, self._session
        copy = icon_button("sym_r_content_copy", labels.copy)
        texts = json.dumps([item.text, labels.copied])
        copy.on("click", js_handler=f"(event) => agk.press(event, ...{texts})")
        if session.on_rating is not None:
            ratings: tuple[tuple[Literal["up", "down"], str, str], ...] = (
                ("up", "sym_r_thumb_up", labels.good_answer),
                ("down", "sym_r_thumb_down", labels.bad_answer),
            )
            for rating, icon, label in ratings:
                is_set = item.rating == rating
                # A second click takes the rating back
                value = None if is_set else rating
                button = icon_button(
                    icon,
                    label,
                    partial(self._rate, item.id, value),
                )
                button.props["aria-pressed"] = str(is_set).lower()
        icon_button(
            "sym_r_refresh",
            labels.regenerate,
            lambda: self._do(session.regenerate(item.id)),
        )
        for label in session.message_actions:
            button = ui.button(
                label,
                color=None,
                on_click=lambda label=label: self._do(
                    session.run_message_action(label, item.id)
                ),
            )
            button.classes("agk-button agk-button-quiet agk-message-action")
            button.props("no-caps unelevated")

    def _rate(self, message_id: str, rating: Literal["up", "down"] | None) -> None:
        """Keep a rating, or take it back."""
        self._do(self._session.rate(message_id, rating))

    def focus(self) -> None:
        """Put the cursor into the message box."""
        focus(self._box)

    def _draw_message_box(self) -> None:
        """Draw the box and its button, which sends, or stops the agent while it works."""
        with ui.row().classes("agk-composer"):
            self._box = (
                ui.textarea(placeholder=self._labels.placeholder)
                .classes("agk-box")
                .props("borderless dense autogrow rows=1")
                # Shift and Enter together start a new line
                .on("keydown.enter.exact.prevent", self._send)
            )
            self._box.props["aria-label"] = self._labels.message
            self._box.on_value_change(self._show_buttons)
            look = "agk-button-primary agk-send"
            self._send_button = icon_button(
                "sym_r_arrow_upward", self._labels.send, self._send, look
            )
            self._stop_button = icon_button("stop", self._labels.stop, self._stop, look)

    async def _start(self) -> None:
        """Draw what the session holds and follow its changes."""
        with self._place:
            await self._delivery.start()

    def _send(self) -> None:
        """Send what is in the box."""
        text = self._box.value or ""
        # While a question is open, the box is locked
        if text.strip() and self._session.status != "waiting":
            self._box.value = ""
            self._do(self._session.send_later(text))

    def _stop(self) -> None:
        """Stop the run, or cancel the open question."""
        self._do(self._session.stop())

    def _interact(self, interaction: Interaction) -> bool:
        """Pass a click or a choice on to the session.

        Returns:
            Whether the session was idle. Otherwise it refuses a choice, and the page says why.
        """
        idle = self._session.status == "idle"
        self._do(self._session.interact(interaction))
        return idle

    def _show_status(self, status: Status, suggestions: list[str]) -> None:
        """Lock the box while the agent works, and offer the suggestions."""
        # The agent may give its name with its capabilities
        if self._title is not None:
            self._title.set_text(self._session.title)
        texts = {
            "idle": "",
            "running": self._labels.working,
            "waiting": fill(self._labels.waiting, key=self._labels.stop),
        }
        self._status.set_text(texts[status])
        # The conversation shows that the agent works, so the words are for a screen reader
        switch(self._status, "agk-hidden", on=status == "running")
        is_empty = status == "idle" and not self._session.items
        switch(self._root, "agk-empty", on=is_empty)
        self._box.set_enabled(status != "waiting")
        if status == "idle" and self._session.waiting:
            # The run failed or was stopped, so the user decides what becomes of them
            self._put_into_box(self._session.take_waiting())
        self._waiting.draw(self._session.waiting)
        self._show_buttons()
        self._stop_button.set_visibility(status != "idle")
        if self._history is not None:
            self._history.refresh()
        self._suggestions.clear()
        with self._suggestions:
            for text in suggestions:
                button = ui.button(
                    text, color=None, on_click=lambda text=text: self._ask(text)
                )
                button.props("no-caps unelevated").classes("agk-button agk-suggestion")

    def _put_into_box(self, text: str) -> None:
        """Put a text before what the user has typed already."""
        typed = self._box.value or ""
        self._box.value = f"{text}\n\n{typed}" if typed else text

    async def _change_waiting(self, message_id: str) -> None:
        """Move a message that waits back into the box, so that it is not sent meanwhile."""
        self._put_into_box(await self._session.take_back(message_id))
        self.focus()

    async def _remove_waiting(self, message_id: str) -> None:
        """Take a message back that waits."""
        await self._session.take_back(message_id)
        self.focus()

    def _show_buttons(self) -> None:
        """Offer to send during a run only once there is something to send."""
        status, text = self._session.status, self._box.value or ""
        self._send_button.set_visibility(
            status == "idle" or (status == "running" and bool(text.strip()))
        )

    def _ask(self, text: str) -> None:
        """Send a suggestion."""
        self._do(self._session.send(text))

    def _do(self, work: Awaitable[None]) -> None:
        """Follow a run in the background, and show an error on the page."""

        async def guarded() -> None:
            # A click may come from an element that the run removes, so what the work draws
            # has its place in the chat and not in that element
            with self._root:
                try:
                    await work
                except AgUiKitError as error:
                    ui.notify(str(error), type="warning", position="top")
                except Exception as error:  # noqa: BLE001
                    _log.exception("an action of the chat failed")
                    text = f"{type(error).__name__}: {error}"
                    # At the bottom it would cover the message box
                    ui.notify(text, type="negative", position="top")

        background_tasks.create(guarded(), name="ag-ui-kit chat")


class _Panel:
    """A chat that covers the side or the corner of the window, and the button that opens it."""

    def __init__(
        self,
        session: ChatSession,
        theme: Theme,
        brand: Brand,
        parts: Parts,
        *,
        layout: Layout,
        is_open: bool,
    ) -> None:
        """Draw the button and the panel."""
        load_styles(theme)
        labels = session.labels
        around = ui.element("div").classes(f"{theme.classes()} agk-over")
        around.style.update(theme.variables())
        with around:
            self._button = icon_button(
                "sym_r_chat",
                labels.open_chat,
                lambda: self._show(True),
                "agk-button-primary agk-launcher",
            )
            self._panel = ui.element("div").classes(f"agk-panel agk-panel-{layout}")
            self._panel.props["role"] = "dialog"
            self._panel.props["aria-label"] = session.title
            self._panel.on("keydown.escape", lambda: self._show(False))
            with self._panel:
                self._chat = _Chat(
                    session, theme, brand, parts, on_close=lambda: self._show(False)
                )
        self._button.set_visibility(not is_open)
        self._panel.set_visibility(is_open)

    def _show(self, is_open: bool) -> None:
        """Open or close the panel, and take the focus along."""
        self._button.set_visibility(not is_open)
        self._panel.set_visibility(is_open)
        if is_open:
            self._chat.focus()
        else:
            focus(self._button)


async def _name_of(user: Callable[[], Any] | None) -> str | None:
    """Return the name of the user of the page, or None when nobody is known."""
    if user is None:
        return ""
    name = user()
    if inspect.isawaitable(name):
        name = await name
    return str(name) if name else None


def _is_this_computer(host: str) -> bool:
    """Tell whether only programs on this computer reach an address."""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost"


def _draw_logo(brand: Brand) -> None:
    """Draw the logo, and the one for dark mode, of which the styles show one."""
    for mode, picture in (("light", brand.logo), ("dark", brand.logo_dark)):
        if picture is not None:
            logo = ui.element("img").classes(f"agk-logo agk-logo-{mode}")
            logo.props["src"] = address(picture)
            # The title beside it says the name already
            logo.props["alt"] = ""
