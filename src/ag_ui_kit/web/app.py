"""The chat on a page: the conversation, the suggestions and the message box."""

from __future__ import annotations

import asyncio
import inspect
import ipaddress
import json
import logging
from collections import Counter
from collections.abc import Awaitable, Callable, Iterable, Mapping
from contextlib import AbstractContextManager, nullcontext
from functools import partial
from typing import Any, Literal, get_args

from nicegui import app, background_tasks, core, ui

from ag_ui_kit.channels import Delivery, Interaction
from ag_ui_kit.client import (
    A2UI,
    Agent,
    Apps,
    Attachment,
    AttachmentError,
    Attachments,
    ChatSession,
    Command,
    ComponentRegistry,
    FrontendTool,
    Media,
    NotSentError,
)
from ag_ui_kit.client.errors import AgUiKitError
from ag_ui_kit.client.items import ActivityItem, MessageItem, WaitingMessage
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.client.session import (
    ActionHandler,
    Agents,
    ErrorHandler,
    MessageHandler,
    SessionHeaders,
    Status,
    Suggestions,
    UsageHandler,
)
from ag_ui_kit.client.store import Store
from ag_ui_kit.client.window import Window
from ag_ui_kit.config import KEEP_RUNNING
from ag_ui_kit.models import Card
from ag_ui_kit.web import tabs
from ag_ui_kit.web.brand import Brand, address, favicon
from ag_ui_kit.web.channel import WebChannel
from ag_ui_kit.web.commands import CommandList
from ag_ui_kit.web.elements import (
    ON_ENTER,
    ON_ESCAPE,
    ON_SHORT_ENTER,
    focus,
    icon_button,
    style_menu,
    switch,
)
from ag_ui_kit.web.files import Files
from ag_ui_kit.web.headers import ReferrerPolicy
from ag_ui_kit.web.history import History
from ag_ui_kit.web.inspector import InspectorPanel
from ag_ui_kit.web.login import log_out, name_to_log_out
from ag_ui_kit.web.mode import ModeSwitch
from ag_ui_kit.web.notices import Notices
from ag_ui_kit.web.pages import PageView
from ag_ui_kit.web.settings import SettingsPanel
from ag_ui_kit.web.theme import Theme, load_styles
from ag_ui_kit.web.voice import Voice, VoiceControl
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
"""Where a browser tab keeps its id and its conversation, which survives a reload."""


def run(
    agent: str | Agent | Agents,
    *,
    title: str | None = None,
    cards: ComponentRegistry | None = None,
    components: ComponentRegistry | None = None,
    tools: Iterable[FrontendTool] = (),
    suggestions: Suggestions = (),
    context: Mapping[str, Any] | None = None,
    actions: Mapping[str, ActionHandler] | None = None,
    state: Any = None,
    headers: SessionHeaders | None = None,
    settings: Card | None = None,
    forwarded_props: Mapping[str, Any] | None = None,
    labels: Labels | None = None,
    message_actions: Mapping[str, MessageHandler] | None = None,
    on_rating: MessageHandler | None = None,
    on_error: ErrorHandler | None = None,
    on_usage: UsageHandler | None = None,
    show_usage: bool = False,
    conversations: Store | None = None,
    user: Callable[[], Any] | None = None,
    attachments: Attachments | None = None,
    commands: Iterable[Command] = (),
    a2ui: A2UI | None = None,
    apps: Apps | None = None,
    media: Media | None = None,
    inspector: bool = False,
    theme: Theme | None = None,
    brand: Brand | None = None,
    voice: Voice | None = None,
    parts: Parts | None = None,
    keep_running: float | None = KEEP_RUNNING,
    times: bool = False,
    notices: bool = True,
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
        agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`. A mapping of
            a name and an agent lets the user choose between several.
        title: Title of the chat. Without it, the name the agent gives.
        cards: Functions that turn a result, a state or an activity into a card.
        components: Functions that draw NiceGUI elements in place of a card.
        tools: Front-end tools the agent may call.
        suggestions: Messages to offer, or a function of the session that returns them after
            each run. The chat does not wait for an async one.
        context: What the agent should know, as a description and a value, or a function that
            returns the value at each run.
        actions: Functions of an interaction and the session, by the id of the button that
            starts them.
        state: The shared state the conversation starts from.
        headers: Headers for every request to an address, such as an authorization, or a
            function of the session that returns them, sync or async. It is called before
            each request, so each user can have a token of their own. With several agents,
            each address gets them.
        settings: A card of lists and boxes, such as one for the model, that a button beside
            the message box opens. The agent gets the values with each run, in
            `forwarded_props` by the id of the box.
        forwarded_props: Values that the agent gets with each run, in the field of AG-UI with
            this name. The user does not see them.
        labels: The texts of the interface, for another language.
        message_actions: Functions of an answer and the session, by the label of the button
            that each answer shows for them.
        on_rating: Takes an answer that the user rated good or bad, with the session.
            Without it, no rating is asked for.
        on_error: Takes each error of a run, a front-end tool or a card, for example to
            report it.
        on_usage: Takes the tokens of each run that the agent reports, with the session,
            for example to count them for each user.
        show_usage: Whether a line below each answer says how many tokens it took.
        conversations: Where to keep the conversations, which the chat lists. Without it,
            nothing is kept.
        user: Returns the name of the user of the current page, who sees no conversations
            of others. For an empty name or None, nothing is kept. `host` has to be this
            computer without it.
        attachments: Which files the user may send, by a button, by dropping or by pasting.
            Without it, none.
        commands: What the user can start with a slash in the message box.
        a2ui: Lets the agent draw interfaces such as forms and tables. Without it, it
            cannot.
        apps: Shows pages of the agent, which are MCP Apps or HTML, in a frame that keeps
            them apart. Without it, their text.
        media: From which server the images of a map come. Without it, a map is a list of
            its places.
        inspector: Whether to show a button that opens the events, the tools and the
            state of the agent. Leave it out where others use the chat.
        theme: Colours, fonts and corners of the chat.
        brand: Logo and pictures of the speakers.
        voice: Lets the user speak a message, or hear an answer. Without it, neither.
        parts: Functions of the session that draw a part of the chat with NiceGUI elements:
            `title`, `welcome` or `footer`.
        keep_running: How many seconds the agent works on when no page shows its
            conversation. None sets no limit, and with 0 a run ends with its page.
        times: Whether each message shows when it was written.
        notices: Whether the browser says that an answer is ready, or that the agent asks,
            while the user looks at another window.
        host: Address to listen on. The default is reached from this computer only.
        port: Port to listen on.
        show: Whether to open the chat in a browser.

    Raises:
        ValueError: `conversations` comes without `user`, and `host` is not this computer,
            or `keep_running` is below 0.
    """
    _check_limit(keep_running)
    if conversations is not None and user is None and not is_this_computer(host):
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
        "settings": settings,
        "forwarded_props": forwarded_props,
        "labels": labels,
        "message_actions": message_actions,
        "on_rating": on_rating,
        "on_error": on_error,
        "on_usage": on_usage,
        "show_usage": show_usage,
        "attachments": attachments,
        "commands": tuple(commands),
        "a2ui": a2ui,
        "apps": apps,
        "media": media,
        "inspector": inspector,
    }

    look, signs = theme or Theme(), brand or Brand()

    async def page() -> None:
        # Before the page is sent, so that it is never seen without its styles
        load_styles()
        # A theme with a mode of its own leaves no choice
        mode = ModeSwitch() if look.mode == "system" else None
        language = json.dumps((labels or Labels()).language)
        ui.context.client.run_javascript(f"document.documentElement.lang = {language}")
        # The storage of a tab is known only once the browser has connected
        await ui.context.client.connected()
        # A health check or a search robot asks for the page and never connects
        if ui.context.client.is_deleted:
            return
        name = await _name_of(user)
        # A duplicated tab gets a copy of the storage, and starts a conversation of its own
        tab = ui.context.client.tab_id
        owner, session = app.storage.tab.get(_SESSION, (None, None))
        # Somebody else may have signed in since the last page of this tab
        if session is None or owner != tab or session.user != (name or ""):
            own: dict[str, Any] = {
                "conversations": None if name is None else conversations,
                "user": name or "",
            }
            session = Window(
                lambda: ChatSession(agent, **options, **own),
                functions=options,
                keep_running=keep_running,
            )
            app.storage.tab[_SESSION] = (tab, session)
        ui.query(".nicegui-content").classes("p-0")
        with ui.element("div").classes(f"{look.classes()} agk-page") as place:
            place.style.update(look.variables())
            _Chat(
                session,
                look,
                signs,
                parts or {},
                voice,
                names_page=title is None,
                login_name=name_to_log_out(),
                mode=mode,
                times=times,
                notices=notices,
            )

    app.add_middleware(ReferrerPolicy)
    ui.run(
        page,
        host=host,
        port=port,
        show=show,
        title=title or "Chat",
        favicon=favicon(signs),
        dark={"light": False, "dark": True, "system": None}[look.mode],
        reload=False,
    )


def chat(
    agent: str | Agent | Agents,
    *,
    title: str | None = None,
    cards: ComponentRegistry | None = None,
    components: ComponentRegistry | None = None,
    tools: Iterable[FrontendTool] = (),
    suggestions: Suggestions = (),
    context: Mapping[str, Any] | None = None,
    actions: Mapping[str, ActionHandler] | None = None,
    state: Any = None,
    headers: SessionHeaders | None = None,
    settings: Card | None = None,
    forwarded_props: Mapping[str, Any] | None = None,
    labels: Labels | None = None,
    message_actions: Mapping[str, MessageHandler] | None = None,
    on_rating: MessageHandler | None = None,
    on_error: ErrorHandler | None = None,
    on_usage: UsageHandler | None = None,
    show_usage: bool = False,
    conversations: Store | None = None,
    user: str = "",
    attachments: Attachments | None = None,
    commands: Iterable[Command] = (),
    a2ui: A2UI | None = None,
    apps: Apps | None = None,
    media: Media | None = None,
    inspector: bool = False,
    theme: Theme | None = None,
    brand: Brand | None = None,
    voice: Voice | None = None,
    parts: Parts | None = None,
    keep_running: float | None = KEEP_RUNNING,
    times: bool = False,
    notices: bool = True,
    layout: Layout = "inline",
    is_open: bool = False,
) -> ChatSession:
    """Put a chat with an agent into the current place of a NiceGUI page.

    The chat fills the height of the element around it, which needs a height of its own. With
    `user`, a reload of the page keeps the conversation, and the agent works on meanwhile.
    Without it, nobody can tell who opens the next page, so the conversation ends with this
    one.

    Example:
        ```python
        @ui.page("/")
        def page():
            with ui.column().classes("w-full h-screen"):
                web.chat("http://127.0.0.1:8000/")
        ```

    Args:
        agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`. A mapping of
            a name and an agent lets the user choose between several.
        title: Title of the chat. Without it, the name the agent gives.
        cards: Functions that turn a result, a state or an activity into a card.
        components: Functions that draw NiceGUI elements in place of a card.
        tools: Front-end tools the agent may call.
        suggestions: Messages to offer, or a function of the session that returns them after
            each run. The chat does not wait for an async one.
        context: What the agent should know, as a description and a value, or a function that
            returns the value at each run.
        actions: Functions of an interaction and the session, by the id of the button that
            starts them.
        state: The shared state the conversation starts from.
        headers: Headers for every request to an address, such as an authorization, or a
            function of the session that returns them, sync or async. It is called before
            each request, so each user can have a token of their own. With several agents,
            each address gets them.
        settings: A card of lists and boxes, such as one for the model, that a button beside
            the message box opens. The agent gets the values with each run, in
            `forwarded_props` by the id of the box.
        forwarded_props: Values that the agent gets with each run, in the field of AG-UI with
            this name. The user does not see them.
        labels: The texts of the interface, for another language.
        message_actions: Functions of an answer and the session, by the label of the button
            that each answer shows for them.
        on_rating: Takes an answer that the user rated good or bad, with the session.
            Without it, no rating is asked for.
        on_error: Takes each error of a run, a front-end tool or a card, for example to
            report it.
        on_usage: Takes the tokens of each run that the agent reports, with the session,
            for example to count them for each user.
        show_usage: Whether a line below each answer says how many tokens it took.
        conversations: Where to keep the conversations, which the chat lists. Without it,
            nothing is kept.
        user: The user of this page, who sees no conversations of others. `conversations`
            needs it.
        attachments: Which files the user may send, by a button, by dropping or by pasting.
            Without it, none.
        commands: What the user can start with a slash in the message box.
        a2ui: Lets the agent draw interfaces such as forms and tables. Without it, it
            cannot.
        apps: Shows pages of the agent, which are MCP Apps or HTML, in a frame that keeps
            them apart. Without it, their text.
        media: From which server the images of a map come. Without it, a map is a list of
            its places.
        inspector: Whether to show a button that opens the events, the tools and the
            state of the agent. Leave it out where others use the chat.
        theme: Colours, fonts and corners of the chat.
        brand: Logo and pictures of the speakers.
        voice: Lets the user speak a message, or hear an answer. Without it, neither.
        parts: Functions of the session that draw a part of the chat with NiceGUI elements:
            `title`, `welcome` or `footer`.
        keep_running: How many seconds the agent works on when no page shows its
            conversation, for a chat with `user`. None sets no limit, and with 0 a run ends
            with its page.
        times: Whether each message shows when it was written.
        notices: Whether the browser says that an answer is ready, or that the agent asks,
            while the user looks at another window.
        layout: `inline` for the current place, `sidebar` for a panel at the side of the
            window, or `popup` for a window above a button in the corner. The button opens
            both, and they cover the page without a change to it.
        is_open: Whether a sidebar or a popup is open from the start.

    Returns:
        The conversation, for example to send a message from another part of the page.

    Raises:
        ValueError: `conversations` comes without `user`, `layout` is unknown, or
            `keep_running` is below 0.
    """
    _check_limit(keep_running)
    if conversations is not None and not user:
        raise ValueError(
            "everybody who opens the page would see the same conversations. Give the name of "
            "the user as `user`"
        )
    make = partial(
        ChatSession,
        agent,
        title=title,
        cards=cards,
        components=components,
        # Each conversation of the page makes a session from them
        tools=tuple(tools),
        suggestions=suggestions,
        context=context,
        actions=actions,
        state=state,
        headers=headers,
        settings=settings,
        forwarded_props=forwarded_props,
        labels=labels,
        message_actions=message_actions,
        on_rating=on_rating,
        on_error=on_error,
        on_usage=on_usage,
        show_usage=show_usage,
        conversations=conversations,
        user=user,
        attachments=attachments,
        commands=tuple(commands),
        a2ui=a2ui,
        apps=apps,
        media=media,
        inspector=inspector,
    )
    if layout not in ("inline", "sidebar", "popup"):
        raise ValueError(f"layout is {layout!r}. Use inline, sidebar or popup")
    session = Window(make, keep_running=keep_running, goes_on=bool(user))
    looks = (theme or Theme(), brand or Brand(), parts or {}, voice)
    own: dict[str, Any] = {
        "before": tabs.follow(session) if user else None,
        "times": times,
        "notices": notices,
    }
    if layout == "inline":
        _Chat(session, *looks, **own)
    else:
        _Panel(session, *looks, layout=layout, is_open=is_open, **own)
    return session


def _check_limit(keep_running: float | None) -> None:
    """Refuse a time that is none."""
    if keep_running is not None and not keep_running >= 0:
        raise ValueError(f"keep_running is {keep_running}. Give seconds, or None")


class _Chat:
    """The elements of one chat on one page."""

    def __init__(  # noqa: C901
        self,
        session: Window,
        theme: Theme,
        brand: Brand,
        parts: Parts,
        voice: Voice | None = None,
        *,
        before: Callable[[], Awaitable[None]] | None = None,
        on_close: Callable[[], None] | None = None,
        names_page: bool = False,
        login_name: str | None = None,
        mode: ModeSwitch | None = None,
        times: bool = False,
        notices: bool = True,
    ) -> None:
        """Draw the chat at the current place of the page and follow the session."""
        self._session = session
        self._before = before
        self._brand = brand
        self._parts = parts
        self._labels = session.labels
        self._names_page = names_page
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
            on_edit=self._edit,
            on_branch=self._branch if session.conversations is not None else None,
            times=times,
            draw_page=self._draw_page,
            show_page=lambda item_id: self._pages[item_id].show_status(),
            close_page=self._close_page,
            media=session.media,
        )
        self._delivery = Delivery(session, channel)
        self._title: ui.label | None = None
        self._agents: ui.select | None = None
        self._history: History | None = None
        self._files: Files | None = None
        self._command_list: CommandList | None = None
        self._voice: VoiceControl | None = None
        self._notices: Notices | None = None
        # The answer that the user has just rated as a bad one, and may write about
        self._commenting = ""
        # The answer whose comment was sent, and the button that asked for one
        self._commented = ""
        self._bad_button: ui.button | None = None
        # Whether the user has answered the open question here, and not in another window
        self._has_answered = False
        self._offered: list[str] = []
        self._settings: SettingsPanel | None = None
        self._refusals: Counter[str] = Counter()
        self._pages: dict[str, PageView] = {}
        load_styles(theme)
        with (
            self._draw_frame(theme),
            ui.column().classes(f"{theme.classes()} agk-chat") as self._root,
        ):
            self._root.classes(brand.classes())
            self._root.props["lang"] = self._labels.language
            self._root.style.update({**theme.variables(), **brand.variables()})
            with ui.row().classes("agk-title"):
                if self._history is not None:
                    self._history.draw_opener()
                self._draw_part("title", self._draw_title)
                if len(session.agent_names) > 1:
                    self._draw_agents()
                panel = None
                with ui.row().classes("agk-title-buttons"):
                    if session.inspector is not None:
                        panel = InspectorPanel(session, session.inspector)
                        panel.draw_opener()
                    if notices:
                        self._notices = Notices(session, on_open=self._open)
                    if mode is not None:
                        mode.draw(self._labels)
                    if login_name is not None:
                        icon_button("sym_r_logout", f"Log out ({login_name})", log_out)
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
                if session.has_settings:
                    self._settings = SettingsPanel(
                        session, components=session.components, on_save=self._set
                    )
                if voice is not None:
                    self._voice = VoiceControl(session, voice, on_text=self._add_words)
                self._draw_message_box()
                if "footer" in parts:
                    with ui.column().classes("agk-footer agk-small"):
                        self._draw_part("footer", lambda: None)
            if panel is not None:
                panel.draw(self._root)
        # NiceGUI finds the page of a `ui.notify` by the element that a task works in
        tell = self._notices.tell if self._notices is not None else None
        session.arrive(
            self,
            inside=lambda: self._root,
            on_news=tell,
            before_leaving=self._close_pages,
        )
        client = ui.context.client
        client.on_delete(self._leave)
        # NiceGUI runs a script without pages once before it starts, and again for each visit
        if core.is_loop_running():
            self._do(self._start())

    def _draw_frame(self, theme: Theme) -> AbstractContextManager[Any]:
        """Draw the list of conversations, and the frame that holds it beside the chat."""
        if self._session.conversations is None:
            return nullcontext()
        frame = ui.element("div").classes(f"{theme.classes()} agk-frame")
        frame.props["lang"] = self._labels.language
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

    def _draw_agents(self) -> None:
        """Draw the list that the user chooses the agent from."""
        self._agents = ui.select(
            self._session.agent_names,
            value=self._session.agent_name,
            on_change=lambda event: self._choose_agent(event.value),
        )
        self._agents.classes("agk-input agk-agents").props("outlined dense")
        self._agents.props["aria-label"] = self._labels.agent
        style_menu(self._agents)

    def _edit(self, item: MessageItem, text: str) -> asyncio.Task[Any]:
        """Send a changed message, whose box goes away, and go to the message box."""
        session = self._session
        if session.status == "idle" or session._current_change is not None:
            self.focus()
        # Otherwise the session refuses it, and its box stays
        return self._follow(session.edit(item.id, text))

    def _choose_agent(self, name: str) -> None:
        """Go on with another agent, and put the cursor into the message box."""
        # The session changes the choice too, when it opens an earlier conversation
        if name != self._session.agent_name:
            self._do(self._session.choose_agent(name))
            self.focus()

    def _draw_welcome(self) -> None:
        """Draw the greeting of an empty chat."""
        _draw_logo(self._brand)
        ui.label(self._labels.welcome).classes("agk-greeting")
        if self._labels.hint:
            ui.label(self._labels.hint).classes("agk-hint")

    def _draw_actions(self, item: MessageItem) -> None:  # noqa: C901
        """Draw the buttons below an answer: copy, rate, answer again and own ones."""
        labels, session = self._labels, self._session
        copy = icon_button("sym_r_content_copy", labels.copy)
        texts = json.dumps([item.text, labels.copied])
        copy.on("click", js_handler=f"(event) => agk.press(event, ...{texts})")
        if self._voice is not None:
            self._voice.draw_reader()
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
                if rating == "down":
                    self._bad_button = button
                    if self._commented == item.id:
                        # The box with the focus is gone
                        self._commented = ""
                        focus(button)
        icon_button(
            "sym_r_refresh",
            labels.regenerate,
            lambda: self._do(session.regenerate(item.id)),
        )
        if session.conversations is not None:
            icon_button("sym_r_call_split", labels.branch, partial(self._branch, item))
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
        if session.show_usage and item.usage is not None:
            text = fill(labels.tokens, count=labels.usage(item.usage))
            ui.label(text).classes("agk-small agk-usage")
        if item.comment:
            ui.label(item.comment).classes("agk-comment agk-small")
        elif item.rating == "down" and self._commenting == item.id:
            self._draw_comment_box(item)

    def _draw_comment_box(self, item: MessageItem) -> None:
        """Ask what was wrong with an answer, below its buttons."""

        button = self._bad_button

        def leave() -> None:
            if place.is_deleted:
                # Also a second Enter
                return
            self._commenting = ""
            place.delete()
            if button is not None:
                focus(button)

        def send() -> None:
            text = str(box.value or "").strip()
            if not text:
                leave()
            elif self._commented != item.id:
                self._commenting, self._commented = "", item.id
                work = self._follow(self._session.rate(item.id, "down", text))
                work.add_done_callback(stay)

        def stay(work: asyncio.Future[Any]) -> None:
            # A comment that was refused leaves the box, to try again
            if not place.is_deleted:
                self._commenting, self._commented = item.id, ""

        with ui.row().classes("agk-comment-box") as place:
            box = ui.input(placeholder=self._labels.rating_comment)
            box.classes("agk-input").props("borderless dense maxlength=2000")
            box.props["aria-label"] = self._labels.rating_comment
            box.on("keydown.enter", send, js_handler=ON_SHORT_ENTER)
            box.on("keydown.escape.stop", leave, js_handler=ON_ESCAPE)
            icon_button("sym_r_check", self._labels.save, send)
        focus(box)

    def _draw_page(self, item: ActivityItem) -> bool:
        """Draw an activity as a page of the agent, if it is one."""
        if not self._session.is_page(item):
            return False
        self._pages[item.id] = PageView(self._session, item, self._refusals)
        return True

    async def _close_page(self, item_id: str) -> None:
        """Let a page save its work before its item is removed or drawn again."""
        page = self._pages.pop(item_id, None)
        if page is not None:
            await page.close()

    async def _close_pages(self) -> None:
        """Let all pages save their work, before another conversation is shown."""
        await asyncio.gather(*(page.close() for page in self._pages.values()))

    def _rate(self, message_id: str, rating: Literal["up", "down"] | None) -> None:
        """Keep a rating, or take it back."""
        self._commenting = message_id if rating == "down" else ""
        self._do(self._session.rate(message_id, rating))

    def _branch(self, item: MessageItem) -> None:
        """Go on from a message in a new conversation, with the user's own in the box."""

        async def branch() -> None:
            self._put_into_box(await self._session.branch(item.id))
            self.focus()

        self._do(branch())

    def _open(self, conversation_id: str) -> None:
        """Open the conversation that a notice was about."""
        session = self._session
        if session.conversations is not None and conversation_id != session.thread_id:
            self._do(session.open(conversation_id))

    def _bring_back(self) -> None:
        """Put the last message of the user into the empty box."""
        said = [i for i in self._session.items if isinstance(i, MessageItem)]
        texts = [i.text for i in said if i.role == "user" and not i.pressed and i.text]
        if texts and not self._box.value and self._session.status != "waiting":
            self._box.value = texts[-1]
            self.focus()

    def close_list(self) -> bool:
        """Close the list of conversations, and tell whether it was open."""
        if self._history is None or not self._history.is_open:
            return False
        self._history.hide()
        return True

    def focus(self) -> None:
        """Put the cursor into the message box."""
        focus(self._box)

    def _draw_message_box(self) -> None:
        """Draw the box and its button, which sends, or stops the agent while it works."""
        if self._session.attachments is not None:
            self._files = Files(self._session, on_change=self._show_buttons)
        with ui.row().classes("agk-composer") as self._composer:
            if self._files is not None:
                self._files.draw_list()
                self._files.draw_button(self._root)
            self._box = (
                ui.textarea(placeholder=self._labels.placeholder)
                .classes("agk-box")
                .props("borderless dense autogrow rows=1")
                # Shift and Enter together start a new line
                .on("keydown.enter.exact", self._send, js_handler=ON_ENTER)
                .on(
                    "keydown",
                    self._bring_back,
                    js_handler="(event) => window.agk?.boxKey(event, emit)",
                )
            )
            self._box.props["aria-label"] = self._labels.message
            self._box.on_value_change(self._show_buttons)
            if self._settings is not None:
                self._settings.draw_button()
            if self._voice is not None:
                self._voice.draw_button()
            look = "agk-button-primary agk-send"
            self._send_button = icon_button(
                "sym_r_arrow_upward", self._labels.send, self._send, look
            )
            self._stop_button = icon_button(
                "stop", self._labels.stop, self._stop, f"{look} agk-stop"
            )
            if self._session.find_commands("/"):
                self._command_list = CommandList(self._session, self._box)

    async def _start(self) -> None:
        """Draw what the session holds and follow its changes."""
        if self._before is not None:
            await self._before()
        if self._root.is_deleted:
            # The browser never came, or went away meanwhile
            return
        if self._notices is not None:
            self._notices.offer()
        with self._place:
            await self._delivery.start()

    async def _leave(self) -> None:
        """Let the conversation go on without this page, which is gone."""
        await self._delivery.stop()
        self._session.depart(self)

    def _send(self) -> None:
        """Send what is in the box."""
        if self._command_list is not None and self._command_list.complete():
            return
        text, files = self._box.value or "", self._files
        if files is not None and files.is_loading:
            return
        has_files = files is not None and not files.is_empty
        # While a question is open, the box is locked
        if (text.strip() or has_files) and self._session.status != "waiting":
            self._box.value = ""
            self._do(self._enter(text, files.take() if files is not None else ()))

    async def _enter(self, text: str, files: tuple[Attachment, ...]) -> None:
        """Pass a message or a command on, and put back what was not sent."""
        try:
            is_sent = await self._session.enter(text, files)
        except NotSentError as error:
            message = WaitingMessage(id="", text=text)
            if not isinstance(error, AttachmentError):
                self._put_into_box(message, files)
                raise
            # The reason belongs to the files, and stands beside them
            self._put_into_box(message, files, str(error))
            return
        if not is_sent:
            self._put_into_box(WaitingMessage(id="", text=""), files)

    def _stop(self) -> None:
        """Stop the run, or cancel the open question.

        The button goes away, and the keyboard goes on in the message box.
        """

        async def stop() -> None:
            await self._session.stop()
            self.focus()

        self._do(stop())

    def _interact(self, interaction: Interaction) -> bool:
        """Pass a click or a choice on to the session.

        Returns:
            Whether the session was idle. Otherwise it refuses a choice, and the page says why.
        """
        idle = self._session.status == "idle"
        self._has_answered = self._session.status == "waiting"
        self._do(self._session.interact(interaction))
        return idle

    def _show_status(self, status: Status, suggestions: list[str]) -> None:  # noqa: C901
        """Lock the box while the agent works, and offer the suggestions."""
        for page in self._pages.values():
            page.show_status()
        # The agent may give its name with its capabilities
        if self._title is not None:
            self._title.set_text(self._session.title)
            # The choice beside it shows the name of the agent already
            is_twice = self._agents is not None and (
                self._session.title == self._session.agent_name
            )
            switch(self._title, "agk-hidden", on=is_twice)
        if self._agents is not None:
            self._agents.set_value(self._session.agent_name)
        if self._names_page:
            ui.page_title(self._session.title)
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
        self._place_suggestions(below_box=is_empty)
        self._lock_box(is_locked=status == "waiting")
        back = self._session.take_waiting()
        if back.text or back.attachments:
            # The run failed or was stopped, or the messages were meant for another
            # conversation, so the user decides what becomes of them
            self._put_into_box(back)
        self._waiting.draw(self._session.waiting)
        if self._files is not None:
            self._files.show()
        if self._settings is not None:
            self._settings.show()
        self._show_buttons()
        self._stop_button.set_visibility(status != "idle")
        if self._history is not None:
            self._history.refresh()
        if suggestions == self._offered:
            # The one with the focus would lose it
            return
        self._offered = list(suggestions)
        self._suggestions.clear()
        with self._suggestions:
            for text in suggestions:
                button = ui.button(
                    text, color=None, on_click=lambda text=text: self._ask(text)
                )
                button.props("no-caps unelevated").classes("agk-button agk-suggestion")

    def _lock_box(self, *, is_locked: bool) -> None:
        """Lock the message box while a question is open, and go back to it after."""
        # A box that is switched off loses the cursor, and the user would click it each time
        self._box.props(
            add="readonly" if is_locked else "",
            remove="" if is_locked else "readonly",
        )
        if self._has_answered and not is_locked:
            # The buttons of the question are gone, and the focus with them
            self._has_answered = False
            focus(self._box, on_touch=False)

    def _place_suggestions(self, *, below_box: bool) -> None:
        """Offer the suggestions below the box of an empty chat, and above it later."""
        slot = self._composer.parent_slot
        assert slot is not None
        order = slot.children
        if (order.index(self._suggestions) > order.index(self._composer)) != below_box:
            # Moved on the page and not only by a style, so that the Tab key follows the eye
            target = order.index(self._composer) if below_box else 0
            self._suggestions.move(target_index=target)

    def _set(self, values: dict[str, Any]) -> None:
        """Keep the settings, and put the cursor into the message box."""
        self._do(self._session.set_settings(values))
        self.focus()

    def _put_into_box(
        self,
        message: WaitingMessage,
        files: tuple[Attachment, ...] = (),
        problem: str = "",
    ) -> None:
        """Put a message before what the user has typed and added already."""
        texts = [text for text in (message.text, self._box.value or "") if text]
        self._box.value = "\n\n".join(texts)
        files = files or message.attachments
        if self._files is not None and (files or problem):
            self._files.put(files, problem)

    def _add_words(self, text: str) -> None:
        """Put what the user said behind what the box holds, to be read before it is sent."""
        before = (self._box.value or "").rstrip()
        self._box.value = f"{before} {text}" if before else text
        self.focus()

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
        status, files = self._session.status, self._files
        has_message = bool((self._box.value or "").strip()) or (
            files is not None and not files.is_empty
        )
        self._send_button.set_visibility(
            status == "idle" or (status == "running" and has_message)
        )
        self._send_button.set_enabled(files is None or not files.is_loading)

    def _ask(self, text: str) -> None:
        """Send a suggestion."""
        self._do(self._session.send(text))

    def _do(self, work: Awaitable[Any]) -> None:
        """Follow a run in the background, and show an error on the page."""
        self._follow(work)

    def _follow(self, work: Awaitable[Any]) -> asyncio.Task[Any]:
        """Return the task that does the work, and that shows its error on the page."""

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

        return background_tasks.create(guarded(), name="ag-ui-kit chat")


class _Panel:
    """A chat that covers the side or the corner of the window, and the button that opens it."""

    def __init__(
        self,
        session: Window,
        theme: Theme,
        brand: Brand,
        parts: Parts,
        voice: Voice | None = None,
        *,
        layout: Layout,
        is_open: bool,
        **options: Any,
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
            self._panel.on("keydown.escape", self._leave, js_handler=ON_ESCAPE)
            with self._panel:
                self._chat = _Chat(
                    session,
                    theme,
                    brand,
                    parts,
                    voice,
                    on_close=lambda: self._show(False),
                    **options,
                )
        self._button.set_visibility(not is_open)
        self._panel.set_visibility(is_open)

    def _leave(self) -> None:
        """Close the list of conversations if it is open, and otherwise the panel."""
        if not self._chat.close_list():
            self._show(False)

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


def is_this_computer(host: str) -> bool:
    """Tell whether only programs on this computer reach an address.

    Args:
        host: The address that a server listens on.

    Returns:
        Whether it is one of this computer only.
    """
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost"


def draw_logo(brand: Brand | None = None) -> None:
    """Draw the logo of a brand at the current place of a NiceGUI page.

    Args:
        brand: The brand. Without it, the icon of ag-ui-kit.
    """
    load_styles()
    with ui.element("div").classes("agk"):
        _draw_logo(brand or Brand())


def _draw_logo(brand: Brand) -> None:
    """Draw the logo, and the one for dark mode, of which the styles show one."""
    for mode, picture in (("light", brand.logo), ("dark", brand.logo_dark)):
        if picture is not None:
            logo = ui.element("img").classes(f"agk-logo agk-logo-{mode}")
            logo.props["src"] = address(picture)
            # The title beside it says the name already
            logo.props["alt"] = ""
