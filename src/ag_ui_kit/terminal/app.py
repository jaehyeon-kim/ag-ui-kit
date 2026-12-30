"""The chat as a Textual app: the conversation, the suggestions and the message box."""

import logging
import os
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from functools import partial
from itertools import groupby
from pathlib import Path
from time import monotonic
from typing import Any, Literal, get_args

from textual import events, on
from textual.app import App, ComposeResult, SuspendNotSupported
from textual.containers import HorizontalGroup, VerticalGroup
from textual.theme import Theme
from textual.timer import Timer
from textual.widget import Widget
from textual.widgets import Button, Static

from ag_ui_kit.channels import Delivery
from ag_ui_kit.client import (
    A2UI,
    Agent,
    Apps,
    Attachment,
    Attachments,
    ChatSession,
    Command,
    FrontendTool,
    Media,
    NotSentError,
)
from ag_ui_kit.client.errors import AgUiKitError
from ag_ui_kit.client.items import Interaction, MessageItem, WaitingMessage
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.session import (
    ActionHandler,
    Agents,
    ErrorHandler,
    MessageHandler,
    SessionHeaders,
    Suggestions,
    UsageHandler,
)
from ag_ui_kit.client.store import Store
from ag_ui_kit.client.window import News, Window
from ag_ui_kit.models import Card
from ag_ui_kit.terminal.box import (
    BoxLine,
    Choices,
    FileLine,
    MessageBox,
    PathBox,
    WaitingLine,
)
from ag_ui_kit.terminal.cards import (
    CardButton,
    CardControl,
    check_card,
    forget_passwords,
)
from ag_ui_kit.terminal.channel import (
    AnswerView,
    Conversation,
    ItemView,
    RetryButton,
    SaidView,
    TerminalChannel,
)
from ag_ui_kit.terminal.earlier import EarlierScreen, edit_text, editor_command
from ag_ui_kit.terminal.inspector import InspectorScreen
from ag_ui_kit.terminal.lists import AgentScreen, HistoryScreen, KeyLine
from ag_ui_kit.terminal.notices import Notices
from ag_ui_kit.terminal.pictures import prepare
from ag_ui_kit.terminal.settings import SettingsScreen
from ag_ui_kit.terminal.text import content, plain
from ag_ui_kit.terminal.theme import first_theme, next_theme, themes_of

_log = logging.getLogger("ag_ui_kit.terminal")

Part = Literal["title", "welcome", "footer"]
"""A part of the chat that a function of the application may draw. The title is the line at the
top, the welcome stands in an empty chat, and the footer below the message box."""
Parts = Mapping[Part, Callable[[ChatSession], Widget]]

_MOST_ACTIONS = 9
"""How many actions of an answer the keys 1 to 9 can start."""
_SECOND_ENTER = 0.5
"""For how many seconds after an Enter another one is taken for a part of the same press."""
_STOP_KEY = "Escape"
_QUIT_KEY = "Ctrl+Q"
_FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


class _Suggestion(Button):
    """A message that the user sends with one click."""

    def __init__(self, text: str) -> None:
        super().__init__(content(text), compact=True)
        self.text = text


class _SuggestionLine(HorizontalGroup):
    """A suggestion with its sign, below which no second line starts."""

    def __init__(self, text: str) -> None:
        super().__init__(Static("›", classes="sign"), _Suggestion(text))


class ChatApp(App[None]):
    """A chat in the terminal."""

    # The whole path, because Textual looks for a name beside the file of a subclass
    CSS_PATH = Path(__file__).with_name("chat.tcss")
    ENABLE_COMMAND_PALETTE = False
    HORIZONTAL_BREAKPOINTS = [  # noqa: RUF012 - Textual declares it without ClassVar
        (0, "-narrow"),
        (60, "-normal"),
    ]

    def __init__(
        self,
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
        theme: Theme | Sequence[Theme] | None = None,
        parts: Parts | None = None,
        times: bool = False,
        notices: bool = True,
    ) -> None:
        """
        Prepare the chat. `run` of the app opens it.

        Args:
            agent (str | Agent | Agents): Address of an AG-UI agent, or an agent such as
                `ScriptedAgent`. For several agents to choose from, a mapping of a name and
                an agent, which starts with the first one.
            title (str | None): Title of the chat. Without it, the name the agent gives.
            cards (ComponentRegistry | None): Functions that turn a result, a state or an
                activity into a card.
            components (ComponentRegistry | None): Functions that return a Textual widget in
                place of a card.
            tools (Iterable[FrontendTool]): Front-end tools the agent may call.
            suggestions (Suggestions): Messages to offer, or a function of the session that
                returns them after each run.
            context (Mapping[str, Any] | None): What the agent should know, as a description
                and a value, or a function that returns the value at each run.
            actions (Mapping[str, ActionHandler] | None): Functions of an interaction and the
                session, by the id of the button that starts them.
            state (Any): The shared state the conversation starts from.
            headers (SessionHeaders | None): Headers for every request to an address, such as an
                authorization, or a function of the session that returns them, sync or async. It
                is called before each request.
            settings (Card | None): A card of lists and boxes, such as one for the model, that F5
                opens. The agent gets the values with each run, in `forwarded_props` by the id
                of the box.
            forwarded_props (Mapping[str, Any] | None): Values that the agent gets with each run,
                in the field of AG-UI with this name.
            labels (Labels | None): The texts of the interface, for another language.
            message_actions (Mapping[str, MessageHandler] | None): Functions of an answer and
                the session, by their label in the footer. The keys 1 to 9 start them.
            on_rating (MessageHandler | None): Takes an answer that the user rated good or
                bad, with the session. Without it, no rating is asked for.
            on_error (ErrorHandler | None): Takes each error of a run, a front-end tool or a
                card, for example to report it.
            on_usage (UsageHandler | None): Takes the tokens of each run that the
                agent reports, with the session, for example to count them for each user.
            show_usage (bool): Whether a line below each answer says how many tokens it
                took.
            conversations (Store | None): Where to keep the conversation and the
                earlier ones, which Ctrl+L lists. Without it, nothing is kept.
            user (str): Whose conversations these are. The chat shows no others.
            attachments (Attachments | None): Which files the user may send. Without it,
                none.
            commands (Iterable[Command]): What the user can start with a slash in the
                message box.
            a2ui (A2UI | None): Lets the agent draw interfaces such as forms and tables. Without
                it, it cannot.
            apps (Apps | None): Allows pages of the agent, which are MCP Apps or HTML. The terminal
                shows their text and never opens them.
            media (Media | None): From which servers the terminal draws pictures, where it
                can. Without it, it shows their title and address.
            inspector (bool): Whether F12 opens the events, the tools and the state of the
                agent. Leave it out where others use the chat.
            theme (Theme | Sequence[Theme] | None): The colours of the app, or a dark
                and a light theme that Ctrl+T switches between.
            parts (Parts | None): Functions of the session that return a Textual widget for a
                part of the chat: `title`, `welcome` or `footer`.
            times (bool): Whether each message shows when it was written.
            notices (bool): Whether the terminal rings and marks the title of its window when
                an answer is ready, or the agent asks, while the user looks at another one.

        Raises:
            TypeError: `theme` is not a theme.
            ValueError: `theme` holds a value that is not a colour, or two themes that are
                not a dark and a light one. `parts` has an unknown name, or there are more
                than nine `message_actions`.
        """
        super().__init__()
        self._parts = dict(parts or {})
        if unknown := sorted(set(self._parts) - set(get_args(Part))):
            raise ValueError(f"parts has {unknown[0]!r}. Use title, welcome or footer")
        if len(message_actions or {}) > _MOST_ACTIONS:
            raise ValueError(
                "message_actions has more than the nine that the keys reach"
            )
        self._themes = themes_of(theme)
        for one in self._themes:
            self.register_theme(one)
        # A theme that the user of the terminal chose for every Textual app stays
        if "TEXTUAL_THEME" not in os.environ:
            self.theme = first_theme(self._themes, self.console.color_system)
        # When Enter was pressed last, and what had the focus then
        self._last_enter: tuple[float, Widget] | None = None
        self._spinner: Timer | None = None
        self._frame = 0
        self._files: list[Attachment] = []
        self._offered: list[str] = []
        self._last_status = "idle"
        self._notices = Notices(self._write_past_screen) if notices else None
        # The editor has the terminal meanwhile
        self._is_editing = False
        make = partial(
            ChatSession,
            agent,
            title=title,
            cards=cards,
            components=components,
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
        # A run that the user leaves goes on until the program ends
        self.session: ChatSession = (window := Window(make))
        self._window = window
        self.labels = self.session.labels
        """The texts of the interface."""
        self._shown_thread = self.session.thread_id
        self._bind_keys()
        draw = self._parts.get("welcome")
        self.channel = TerminalChannel(
            self.session,
            components,
            welcome=draw and partial(draw, self.session),
            times=times,
        )
        self._delivery = Delivery(self.session, self.channel)

    def _bind_keys(self) -> None:
        """Give each action a key, with its name in the language of the chat."""
        labels = self.labels
        # Textual binds this key itself, with an English name
        self._bindings.key_to_bindings.pop("ctrl+q", None)
        for key, action, text in (
            ("escape", "stop_run", labels.stop),
            ("escape", "to_message", labels.back),
            ("ctrl+r", "retry", labels.try_again),
            ("ctrl+n", "newest_message", labels.newest_message),
            ("ctrl+b", "to_own_message", labels.edit),
            ("ctrl+p", "add_files", labels.attach),
            ("ctrl+l", "show_conversations", labels.conversations),
            ("ctrl+g", "show_agents", labels.agent),
            ("ctrl+o", "to_answer", labels.answers),
            ("f3", "search_messages", labels.earlier_messages),
            ("f4", "open_editor", labels.open_editor),
            ("f5", "show_settings", labels.settings),
            ("f12", "show_inspector", labels.inspector),
            ("ctrl+t", "switch_theme", labels.switch_theme),
            ("ctrl+q", "quit", labels.quit),
        ):
            self._bindings.bind(key, action, plain(text), priority=key == "ctrl+q")
        # While a question waits, nothing else has the focus and takes them
        for key, way in (("pageup", "up"), ("pagedown", "down")):
            self._bindings.bind(key, f"scroll_chat('{way}')", show=False)

    async def run_async(self, *, headless: bool = False, **options: Any) -> None:
        """
        Run the chat until the user leaves it.

        Args:
            headless (bool): Whether to run without a terminal.
            **options (Any): The other options of a Textual app.
        """
        if not headless:
            # Textual reads all that the terminal says once it runs, also this answer
            prepare()
        await super().run_async(headless=headless, **options)

    async def on_event(self, event: events.Event) -> None:
        """
        Pass an event on, but not a second quick Enter that would reach something else.

        An Enter often moves the focus, for example from a changed message to the message box,
        where the second one would send what the user has begun to write. A terminal does not
        say that a key is held down, so each Enter that is left out starts the time again.

        Args:
            event (events.Event): The event.
        """
        if isinstance(event, events.Key) and event.is_forwarded:
            # A key that no widget took comes back here, for the bindings of what has the
            # focus now. That is something else when the Enter before it moved the focus.
            last = self._last_enter
            if (
                event.key == "enter"
                and last is not None
                and _has_moved(last[1], self.focused)
            ):
                return
        elif isinstance(event, events.Key | events.Paste | events.MouseDown):
            # Whatever else the user does ends the time
            last, self._last_enter = self._last_enter, None
            place, now = self.focused, monotonic()
            if isinstance(event, events.Key) and event.key == "enter":
                if (
                    last is not None
                    and now - last[0] < _SECOND_ENTER
                    and _has_moved(last[1], place)
                ):
                    self._last_enter = (now, last[1])
                    return
                if place is not None:
                    self._last_enter = (now, place)
        await super().on_event(event)

    def compose(self) -> ComposeResult:
        """
        Lay out the screen.

        Yields:
            Widget: The parts of the screen, from top to bottom.
        """
        if "title" in self._parts:
            yield self._parts["title"](self.session)
        else:
            yield Static(id="title")
        yield self.channel.view
        yield VerticalGroup(id="suggestions")
        yield Static(id="status")
        yield VerticalGroup(id="waiting")
        yield VerticalGroup(id="files")
        yield PathBox(self.session, id="path")
        commands = Choices(id="commands")
        yield commands
        yield MessageBox(
            placeholder=self.labels.placeholder,
            id="message",
            find_commands=self.session.find_commands,
            choices=commands,
            earlier=self._said,
        )
        if "footer" in self._parts:
            yield self._parts["footer"](self.session)
        yield KeyLine()

    def on_mount(self) -> None:
        """Start to draw the chat."""
        self._spinner = self.set_interval(0.1, self._spin, pause=True)
        self._show_title()
        self._window.arrive(self, on_news=self._tell_news)
        if self._notices is not None:
            self._notices.start(self.title)
        self._do(self._delivery.start())
        self.query_one("#message").focus()

    async def on_unmount(self) -> None:
        """Stop the run and close the connection to the agent."""
        if self._notices is not None:
            self._notices.end()
        try:
            await self._delivery.stop()
        finally:
            await self.session.close()

    def _tell_news(self, session: ChatSession, news: News) -> None:
        """Say that an answer is ready or the agent asks, if the user looks elsewhere."""
        if self._notices is not None and not self.app_focus:
            self._notices.tell()

    def on_app_focus(self) -> None:
        """Take the sign out of the title when the user is back."""
        if self._notices is not None:
            self._notices.seen()

    def _write_past_screen(self, text: str) -> None:
        """Send a command to the terminal, which draws nothing."""
        if self._driver is not None and not (self.is_headless or self._is_editing):
            self._driver.write(text)

    @on(Conversation.StatusChanged)
    async def _show_status(self, event: Conversation.StatusChanged) -> None:
        """Show what the chat does now, what waits, and the suggestions."""
        if not self.is_running:
            # The user quit while this message waited, and the widgets are gone
            return
        # The session may have gone on since, and a later message tells what it does then
        status = event.status
        self._show_title()
        self._show_line(status)
        box = self.query_one("#message", MessageBox)
        box.border_subtitle = content(self.session.settings_summary())
        is_new, self._last_status = status != self._last_status, status
        chat = self.default_screen
        if status == "waiting":
            if chat.focused is box:
                # Textual would go to the first line of the chat
                chat.set_focus(None)
            box.disabled = True
            self.query_one("#path", PathBox).close()
        else:
            was_locked, box.disabled = box.disabled, False
            # What had the focus goes away with the run that starts, such as a button. The
            # button of a function stays
            starts = is_new and status == "running" and not event.is_in_card
            if was_locked or starts:
                box.focus()
        is_other = self._shown_thread != self.session.thread_id
        self._shown_thread = self.session.thread_id
        if is_other:
            # What had the focus belongs to the conversation before
            box.focus()
            self.action_newest_message()
        back = self.session.take_waiting()
        if back.text or back.attachments:
            # The run failed or was stopped, or the messages were meant for another
            # conversation, so the user decides what becomes of them
            await self._put_into_box(back.text, back.attachments)
        await self._draw_waiting()
        await self._draw_suggestions(event.suggestions if status == "idle" else [])
        if isinstance(self.screen, HistoryScreen):
            self.screen.follow()
        self.refresh_bindings()

    def _show_line(self, status: str) -> None:
        """Say above the message box that the agent works, or waits for an answer."""
        line = self.query_one("#status", Static)
        waits = fill(self.labels.waiting, key=_STOP_KEY)
        line.update(content(waits if status == "waiting" else ""))
        line.set_class(status == "running", "-running")
        line.set_class(status == "waiting", "-waiting")
        if self._spinner is not None:
            self._spin()
            if status == "running":
                self._spinner.resume()
            else:
                self._spinner.pause()

    async def _draw_waiting(self) -> None:
        """Draw the messages that go out when the run ends."""
        place = self.query_one("#waiting")
        shown = [line.message for line in place.query(WaitingLine)]
        if shown == self.session.waiting:
            return
        lines: list[Widget] = [
            WaitingLine(message, self.labels) for message in self.session.waiting
        ]
        if lines:
            title = Static(content(self.labels.waiting_messages), classes="lines-title")
            lines.insert(0, title)
        await self._replace(place, lines)

    async def _draw_files(self) -> None:
        """Draw the files that go with the next message."""
        lines = [FileLine(file, self.labels) for file in self._files]
        await self._replace(self.query_one("#files"), lines)

    async def _draw_suggestions(self, suggestions: list[str]) -> None:
        """Offer messages, unless the same ones are there already."""
        if suggestions != self._offered:
            self._offered = suggestions
            lines = [_SuggestionLine(text) for text in suggestions]
            await self._replace(self.query_one("#suggestions"), lines)

    async def _replace(self, place: Widget, lines: Sequence[Widget]) -> None:
        """Draw lines anew. The message box takes the focus of one that goes away."""
        focused = self.default_screen.focused
        if focused is not None and place in focused.ancestors:
            self.query_one("#message").focus()
        await place.remove_children()
        await place.mount_all(lines)

    async def _put_into_box(self, text: str, files: Iterable[Attachment]) -> None:
        """Put a message before what the user has typed and added already."""
        box = self.query_one("#message", MessageBox)
        box.write("\n\n".join(part for part in (text, box.text) if part))
        if files := list(files):
            self._files[:0] = files
            await self._draw_files()

    def _show_title(self) -> None:
        # The agent may give its name with its capabilities
        names = [self.session.title]
        if len(self.session.agent_names) > 1 and self.session.agent_name not in names:
            names.append(self.session.agent_name)
        self.title = plain(" · ".join(names))
        if self._notices is not None:
            self._notices.rename(self.title)
        for line in self.query("#title").results(Static):
            line.update(content(self.title))

    def _spin(self) -> None:
        """Move the sign that says that the agent still works."""
        if self.session.status != "running" or not self.is_running:
            return
        if self.animation_level != "none":
            self._frame = (self._frame + 1) % len(_FRAMES)
        stop = fill(self.labels.press_to_stop, key=_STOP_KEY)
        text = f"{_FRAMES[self._frame]} {self.labels.working} {stop}"
        self.query_one("#status", Static).update(content(text))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:  # noqa: C901
        """
        Offer an action in the footer only while it does something.

        Args:
            action (str): The name of the action.
            parameters (tuple[object, ...]): Its parameters.

        Returns:
            bool | None: Whether the action can run now.
        """
        if action == "stop_run":
            on_line = isinstance(self.focused, BoxLine)
            return self.session.status != "idle" and not on_line
        if action == "to_message":
            on_box = isinstance(self.focused, MessageBox)
            # While the agent works, the same key stops it
            can_leave = isinstance(self.focused, BoxLine)
            return can_leave or (self.session.status == "idle" and not on_box)
        if action == "retry":
            return self.session.status == "idle" and bool(self.query(RetryButton))
        if action == "newest_message":
            return self.channel.view.is_behind
        if action == "to_answer":
            return bool(self._answers())
        if action == "to_own_message":
            return bool(self._own_messages())
        if action == "add_files":
            is_open = any(path.display for path in self.query("#path"))
            waits = self.session.status == "waiting"
            return self.session.attachments is not None and not (is_open or waits)
        if action == "search_messages":
            return bool(self._said()) and self.session.status != "waiting"
        if action == "open_editor":
            return self.session.status != "waiting" and not self._is_editing
        if action == "show_conversations":
            return self.session.conversations is not None
        if action == "show_agents":
            return len(self.session.agent_names) > 1
        if action == "show_settings":
            return self.session.has_settings
        if action == "show_inspector":
            return self.session.inspector is not None
        if action == "switch_theme":
            return next_theme(self._themes, self.theme) != self.theme
        return True

    @on(MessageBox.Submitted)
    def _send_message(self) -> None:
        box = self.query_one("#message", MessageBox)
        text = box.text.strip()
        # While a question is open, the box is locked
        if (text or self._files) and self.session.status != "waiting":
            files, self._files = tuple(self._files), []
            box.clear()
            self.action_newest_message()
            self._do(self._enter(text, files))

    async def _enter(self, text: str, files: tuple[Attachment, ...]) -> None:
        """Pass a message or a command on, and put back what was not sent."""
        if files:
            await self._draw_files()
        try:
            is_sent = await self.session.enter(text, files)
        except NotSentError:
            await self._put_into_box(text, files)
            raise
        if not is_sent:
            await self._put_into_box("", files)

    @on(PathBox.Chosen)
    async def _add_file(self, event: PathBox.Chosen) -> None:
        self._files.append(event.file)
        await self._draw_files()
        self._close_path()

    @on(PathBox.Closed)
    def _close_path(self) -> None:
        self.query_one("#message").focus()
        self.query_one("#path", PathBox).close()
        self.refresh_bindings()

    @on(BoxLine.Removed)
    async def _remove_line(self, event: BoxLine.Removed) -> None:
        line = event.line
        if isinstance(line, WaitingLine):
            self._do(self._take_back(line.message, to_change=False))
        elif isinstance(line, FileLine):
            # Two equal files are two entries, so compare the object
            self._files = [file for file in self._files if file is not line.file]
            await self._draw_files()

    @on(WaitingLine.Changed)
    def _change_waiting(self, event: WaitingLine.Changed) -> None:
        self._do(self._take_back(event.line.message, to_change=True))

    async def _take_back(self, message: WaitingMessage, *, to_change: bool) -> None:
        """Take back a message that waits, so that it is not sent while the user types."""
        if all(other.id != message.id for other in self.session.waiting):
            # A second press of the key
            return
        taken = await self.session.take_back(message.id)
        self.query_one("#message").focus()
        if to_change:
            await self._put_into_box(taken.text, taken.attachments)

    @on(Choices.OptionSelected, "#commands")
    def _take_command(self, event: Choices.OptionSelected) -> None:
        """Write the command that the user clicked."""
        box = self.query_one("#message", MessageBox)
        box.write(f"{self.query_one('#commands', Choices).chosen} ")
        box.focus()

    @on(Button.Pressed)
    def _press_button(self, event: Button.Pressed) -> None:
        # The session refuses a click that comes at the wrong time, and _do shows why
        if isinstance(event.button, _Suggestion):
            self.ask(event.button.text)
        elif isinstance(event.button, RetryButton):
            self.action_retry()
        elif isinstance(event.button, CardButton):
            view = event.button.query_ancestor(ItemView)
            if event.button.checks and not check_card(view):
                return
            interaction = self.channel.decode_interaction(event)
            self._do(self._press(interaction, view))

    async def _press(self, interaction: Interaction, card: ItemView) -> None:
        # The click takes the passwords, and the card may stay as it is. After a refused
        # click, the user presses again and needs them. An answered approval is drawn again.
        # The session refuses before it waits for anything, so the status cannot change here.
        if self.session.status == "idle":
            forget_passwords(card)
        await self.session.interact(interaction)

    @on(CardControl.Given)
    def _give(self, event: CardControl.Given) -> None:
        # Without a button in the card, a choice is the whole answer. The session refuses one
        # that comes at the wrong time, and the box then shows what the agent knows.
        interaction = self.channel.decode_interaction(event)
        event.box.settle(is_taken=self.session.status == "idle")
        self._do(self.session.interact(interaction))

    def ask(self, text: str) -> None:
        """
        Send a message of the user. The chat shows the answer as it arrives.

        Args:
            text (str): The message. While the agent works or waits for an answer, it is
                not sent, and the chat says why.
        """
        self.action_newest_message()
        self._do(self.session.send(text))

    @on(Conversation.Branched)
    def _branch(self, event: Conversation.Branched) -> None:
        async def branch() -> None:
            message = await self.session.branch(event.item.id)
            await self._put_into_box(message.text, message.attachments)
            self.query_one("#message").focus()

        self._do(branch())

    @on(Conversation.Asked)
    def _ask_session(self, event: Conversation.Asked) -> None:
        self._do(event.work())

    def action_scroll_chat(self, way: Literal["up", "down"]) -> None:
        """
        Go one page through the chat.

        Args:
            way (Literal["up", "down"]): Up to the earlier part, down to the later one.
        """
        if way == "up":
            self.channel.view.scroll_page_up()
        else:
            self.channel.view.scroll_page_down()

    def action_focus_next(self) -> None:
        """Go to the next control. The first one is in the question that waits."""
        # Behind a screen that closes, Textual gives the focus to the whole conversation
        is_nowhere = self.focused is None or self.focused is self.channel.view
        if is_nowhere and self.session.status == "waiting":
            for control in self.screen.focus_chain:
                if any(
                    isinstance(a, ItemView) and a.has_class("-open")
                    for a in control.ancestors
                ):
                    control.focus()
                    return
        super().action_focus_next()

    def action_help_quit(self) -> None:
        """Say which key quits, because Ctrl+C does not."""
        text = fill(self.labels.press_to_quit, key=_QUIT_KEY)
        self.notify(plain(text), markup=False)

    async def action_quit(self) -> None:
        """Close the chat, and save what a run has brought so far."""
        # Textual ends its workers first, and the run could not draw its end any more
        await self._delivery.stop()
        await self.session.close()
        self.exit()

    def action_retry(self) -> None:
        """Start the run again that ended with an error."""
        self._do(self.session.retry())

    def action_newest_message(self) -> None:
        """Go to the end of the chat, and follow the answer again."""
        self.channel.view.anchor()

    def action_to_answer(self) -> None:
        """Go to the newest answer, or from an answer to the one before it."""
        self._go_back_in(self._answers())

    def _answers(self) -> list[AnswerView]:
        """The answers of the agent itself, because the work of a sub-agent can be closed."""
        return [view for view in self.query(AnswerView) if not view.item.subagent]

    def action_to_own_message(self) -> None:
        """Go to the newest message that the user can change, or to the one before it."""
        self._go_back_in(self._own_messages())

    def _own_messages(self) -> Sequence[Widget]:
        """The messages that wait, and otherwise the sent ones."""
        if waiting := list(self.query(WaitingLine)):
            return waiting
        views = self.query(SaidView)
        return [view for view in views if self.session.can_edit(view.item)]

    def _go_back_in(self, places: Sequence[Widget]) -> None:
        """Go to the last of some places, or from one of them to the one before it."""
        now = next((n for n, place in enumerate(places) if place is self.focused), 0)
        places[now - 1].focus()

    def action_add_files(self) -> None:
        """Open the line for the path of a file."""
        if not self.session.takes_files:
            text = plain(self.labels.files_unsupported)
            self.notify(text, severity="warning", markup=False)
            return
        path = self.query_one("#path", PathBox)
        path.count = len(self._files) + 1
        path.open()
        self.refresh_bindings()

    def _said(self) -> list[str]:
        """What the user wrote in this conversation, the oldest message first."""
        said = [
            item.text
            for item in self.session.items
            if isinstance(item, MessageItem)
            and item.role == "user"
            and not item.pressed
        ]
        said += [message.text for message in self.session.waiting]
        # The same message twice in a row is one step of the key
        return [text for text, _ in groupby(said) if text]

    def action_search_messages(self) -> None:
        """Look for an earlier message, which then stands in the message box."""

        def take(text: str | None) -> None:
            if text is not None:
                self.query_one("#message", MessageBox).write(text)
            self.action_to_message()

        self.push_screen(EarlierScreen(self._said(), self.labels), take)

    def action_open_editor(self) -> None:
        """Open the message in the editor of the user."""
        command = editor_command()
        if command:
            self._do(self._edit(command))
        else:
            self.notify(plain(self.labels.no_editor), severity="warning", markup=False)

    async def _edit(self, command: list[str]) -> None:
        """Give the terminal to the editor. The agent works on meanwhile."""
        box = self.query_one("#message", MessageBox)
        before = box.text
        self._is_editing = True
        try:
            # The screen changes with the run, and must not write into the editor
            with self.suspend(), self.batch_update():
                text = await edit_text(command, before)
        except (OSError, SuspendNotSupported) as error:
            reason = fill(self.labels.editor_failed, reason=str(error))
            self.notify(plain(reason), severity="warning", markup=False)
        else:
            if text is not None:
                # A message that came back meanwhile stands before the one in the editor
                came_back = box.text.removesuffix(before).rstrip("\n")
                box.write("\n\n".join(part for part in (came_back, text) if part))
        finally:
            self._is_editing = False
        if not box.disabled:
            box.focus()
        self.refresh_bindings()

    def action_show_conversations(self) -> None:
        """Show the conversations that the chat keeps."""
        self.push_screen(HistoryScreen(self.session, self._do))

    def action_show_agents(self) -> None:
        """Show the agents to choose from."""
        self.push_screen(AgentScreen(self.session, self._do))

    def action_show_settings(self) -> None:
        """Show the settings of the agent."""
        self.push_screen(SettingsScreen(self.session, self._do))

    def action_show_inspector(self) -> None:
        """Show the events, the tools and the state of the agent."""
        if self.session.inspector is not None:
            self.push_screen(InspectorScreen(self.session, self.session.inspector))

    def action_to_message(self) -> None:
        """Go back to the message box."""
        self.query_one("#message").focus()

    def action_stop_run(self) -> None:
        """Stop the agent's run."""
        self._do(self.session.stop())

    def action_switch_theme(self) -> None:
        """Change between the dark and the light theme."""
        self.theme = next_theme(self._themes, self.theme)

    def _do(self, work: Awaitable[object]) -> None:
        """Run in the background, and show an error instead of ending the app with it."""

        async def guarded() -> None:
            try:
                await work
            except AgUiKitError as error:
                self.notify(plain(str(error)), severity="warning", markup=False)
            except Exception as error:  # noqa: BLE001 - code of the application
                if not self.is_running or not self.channel.view.is_attached:
                    # The user quit during a run, and its last items have no place
                    return
                _log.exception("an action of the chat failed")
                text = plain(f"{type(error).__name__}: {error}")
                self.notify(text, severity="error", markup=False)

        self.run_worker(guarded())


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
    user: str = "",
    attachments: Attachments | None = None,
    commands: Iterable[Command] = (),
    a2ui: A2UI | None = None,
    apps: Apps | None = None,
    media: Media | None = None,
    inspector: bool = False,
    theme: Theme | Sequence[Theme] | None = None,
    parts: Parts | None = None,
    times: bool = False,
    notices: bool = True,
) -> None:
    """
    Open a chat with an agent in the terminal, until the user quits.

    Args:
        agent (str | Agent | Agents): Address of an AG-UI agent, or an agent such as
            `ScriptedAgent`. For several agents to choose from, a mapping of a name and an
            agent, which starts with the first one.
        title (str | None): Title of the chat. Without it, the name the agent gives.
        cards (ComponentRegistry | None): Functions that turn a result, a state or an
            activity into a card.
        components (ComponentRegistry | None): Functions that return a Textual widget in
            place of a card.
        tools (Iterable[FrontendTool]): Front-end tools the agent may call.
        suggestions (Suggestions): Messages to offer, or a function of the session that
            returns them after each run.
        context (Mapping[str, Any] | None): What the agent should know, as a description
            and a value, or a function that returns the value at each run.
        actions (Mapping[str, ActionHandler] | None): Functions of an interaction and the
            session, by the id of the button that starts them.
        state (Any): The shared state the conversation starts from.
        headers (SessionHeaders | None): Headers for every request to an address, such as an
            authorization, or a function of the session that returns them, sync or async. It
            is called before each request.
        settings (Card | None): A card of lists and boxes, such as one for the model, that F5
            opens. The agent gets the values with each run, in `forwarded_props` by the id
            of the box.
        forwarded_props (Mapping[str, Any] | None): Values that the agent gets with each run,
            in the field of AG-UI with this name.
        labels (Labels | None): The texts of the interface, for another language.
        message_actions (Mapping[str, MessageHandler] | None): Functions of an answer and the
            session, by their label in the footer. The keys 1 to 9 start them.
        on_rating (MessageHandler | None): Takes an answer that the user rated good or bad,
            with the session. Without it, no rating is asked for.
        on_error (ErrorHandler | None): Takes each error of a run, a front-end tool or a
            card, for example to report it.
        on_usage (UsageHandler | None): Takes the tokens of each run that the
            agent reports, with the session, for example to count them for each user.
        show_usage (bool): Whether a line below each answer says how many tokens it
            took.
        conversations (Store | None): Where to keep the conversation and the
            earlier ones, which Ctrl+L lists. Without it, nothing is kept.
        user (str): Whose conversations these are. The chat shows no others.
        attachments (Attachments | None): Which files the user may send. Without it, none.
        commands (Iterable[Command]): What the user can start with a slash in the message
            box.
        a2ui (A2UI | None): Lets the agent draw interfaces such as forms and tables. Without
            it, it cannot.
        apps (Apps | None): Allows pages of the agent, which are MCP Apps or HTML. The terminal
            shows their text and never opens them.
        media (Media | None): From which servers the terminal draws pictures, where it
            can. Without it, it shows their title and address.
        inspector (bool): Whether F12 opens the events, the tools and the state of the
            agent. Leave it out where others use the chat.
        theme (Theme | Sequence[Theme] | None): The colours of the app, or a dark and a
            light theme that Ctrl+T switches between.
        parts (Parts | None): Functions of the session that return a Textual widget for a
            part of the chat: `title`, `welcome` or `footer`.
        times (bool): Whether each message shows when it was written.
        notices (bool): Whether the terminal rings and marks the title of its window when an
            answer is ready, or the agent asks, while the user looks at another one.

    Raises:
        TypeError: `theme` is not a theme.
        ValueError: `theme` holds a value that is not a colour, or two themes that are not
            a dark and a light one. `parts` has an unknown name, or there are more than nine
            `message_actions`.
    """
    ChatApp(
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
        commands=commands,
        a2ui=a2ui,
        apps=apps,
        media=media,
        inspector=inspector,
        theme=theme,
        parts=parts,
        times=times,
        notices=notices,
    ).run()


def _has_moved(before: Widget, now: Widget | None) -> bool:
    """Tell whether an Enter took the focus away from a widget: it is gone, hidden or behind
    another screen, or the focus is on a part of it or in a box for a message now."""
    if before is now:
        return False
    if not before.is_attached or not before.focusable:
        return True
    if any(
        isinstance(one, Widget) and not one.display
        for one in before.ancestors_with_self
    ):
        return True
    return now is not None and (
        before.screen is not now.screen
        or before in now.ancestors
        # The chat goes there itself, for example when a button of a card starts a run
        or isinstance(now, MessageBox)
    )
