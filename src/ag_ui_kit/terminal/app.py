"""The chat as a Textual app: the conversation, the suggestions and the message box."""

import logging
import os
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Any, ClassVar, Literal, get_args

from textual import events, on
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import HorizontalGroup, VerticalGroup
from textual.message import Message
from textual.theme import Theme
from textual.timer import Timer
from textual.widget import Widget
from textual.widgets import Button, Footer, Select, Static, TextArea
from textual.widgets._footer import FooterKey

from ag_ui_kit.channels import Delivery
from ag_ui_kit.client import Agent, ChatSession, FrontendTool
from ag_ui_kit.client.errors import AgUiKitError
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.session import (
    ActionHandler,
    ErrorHandler,
    MessageHandler,
    Suggestions,
)
from ag_ui_kit.terminal.cards import CardButton, CardSelect
from ag_ui_kit.terminal.channel import (
    AnswerView,
    Conversation,
    ItemView,
    RetryButton,
    TerminalChannel,
)
from ag_ui_kit.terminal.text import content, plain
from ag_ui_kit.terminal.theme import first_theme, next_theme, themes_of

_log = logging.getLogger("ag_ui_kit.terminal")

Part = Literal["title", "welcome", "footer"]
"""A part of the chat that a function of the application may draw. The title is the line at the
top, the welcome stands in an empty chat, and the footer below the message box."""
Parts = Mapping[Part, Callable[[ChatSession], Widget]]

_MOST_ACTIONS = 9
"""How many actions of an answer the keys 1 to 9 can start."""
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


class MessageBox(TextArea):
    """The box for a message, which keeps the lines of a pasted text."""

    # A message has a few lines, so these keys move through the chat
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("pageup", "app.scroll_chat('up')", show=False),
        Binding("pagedown", "app.scroll_chat('down')", show=False),
    ]

    class Submitted(Message):
        """The user pressed Enter."""

    def on_key(self, event: events.Key) -> None:
        """
        Send with Enter, and start a new line with Ctrl+J.

        Args:
            event (events.Key): The key that the user pressed.
        """
        if event.key == "enter":
            event.prevent_default()
            event.stop()
            self.post_message(self.Submitted())
        elif event.key == "ctrl+j":
            event.prevent_default()
            event.stop()
            self.insert("\n")


class _KeyLine(Footer):
    """The keys with their names. A narrow window leaves out whole ones, but never Quit."""

    async def recompose(self) -> None:
        """Draw the keys that work now, as far as there is room."""
        await super().recompose()
        self._fit()

    def on_resize(self) -> None:
        """Choose again when the window gets another size."""
        self._fit()

    def _fit(self) -> None:
        keys = list(self.query(FooterKey))
        room = self.size.width - sum(key.render().cell_len for key in keys[-1:])
        for key in keys[:-1]:
            room -= key.render().cell_len
            key.display = room >= 0


class ChatApp(App[None]):
    """A chat with one agent in the terminal."""

    # The whole path, because Textual looks for a name beside the file of a subclass
    CSS_PATH = Path(__file__).with_name("chat.tcss")
    ENABLE_COMMAND_PALETTE = False
    HORIZONTAL_BREAKPOINTS = [  # noqa: RUF012 - Textual declares it without ClassVar
        (0, "-narrow"),
        (60, "-normal"),
    ]

    def __init__(
        self,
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
        theme: Theme | Sequence[Theme] | None = None,
        parts: Parts | None = None,
    ) -> None:
        """
        Prepare the chat. `run` of the app opens it.

        Args:
            agent (str | Agent): Address of an AG-UI agent, or an agent such as
                `ScriptedAgent`.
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
            headers (Mapping[str, str] | None): Headers for every request to an address, such
                as an authorization.
            labels (Labels | None): The texts of the interface, for another language.
            message_actions (Mapping[str, MessageHandler] | None): Functions of an answer and
                the session, by their label in the footer. The keys 1 to 9 start them.
            on_rating (MessageHandler | None): Takes an answer that the user rated good or
                bad, with the session. Without it, no rating is asked for.
            on_error (ErrorHandler | None): Takes each error of a run, a front-end tool or a
                card, for example to report it.
            theme (Theme | Sequence[Theme] | None): Colours of your own, or a dark and a
                light theme that Ctrl+T switches between.
            parts (Parts | None): Functions of the session that return a Textual widget for a
                part of the chat: `title`, `welcome` or `footer`.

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
        self._spinner: Timer | None = None
        self._frame = 0
        self.session = ChatSession(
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
        )
        self.labels = self.session.labels
        """The texts of the interface."""
        self._bind_keys()
        draw = self._parts.get("welcome")
        self.channel = TerminalChannel(
            self.session, components, welcome=draw and partial(draw, self.session)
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
            ("ctrl+o", "to_answer", labels.answers),
            ("ctrl+t", "switch_theme", labels.switch_theme),
            ("ctrl+q", "quit", labels.quit),
        ):
            self._bindings.bind(key, action, plain(text), priority=key == "ctrl+q")
        # While the agent works or waits, nothing else has the focus and takes them
        for key, way in (("pageup", "up"), ("pagedown", "down")):
            self._bindings.bind(key, f"scroll_chat('{way}')", show=False)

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
        yield MessageBox(
            placeholder=plain(self.labels.placeholder),
            id="message",
            highlight_cursor_line=False,
        )
        if "footer" in self._parts:
            yield self._parts["footer"](self.session)
        yield _KeyLine()

    def on_mount(self) -> None:
        """Start to draw the chat."""
        self._spinner = self.set_interval(0.1, self._spin, pause=True)
        self._show_title()
        self._do(self._delivery.start())
        self.query_one("#message").focus()

    async def on_unmount(self) -> None:
        """Stop the run and close the connection to the agent."""
        try:
            await self._delivery.stop()
        finally:
            await self.session.close()

    @on(Conversation.StatusChanged)
    async def _show_status(self, event: Conversation.StatusChanged) -> None:
        """Lock the message box while the agent works, and offer the suggestions."""
        if not self.is_running:
            # The user quit while this message waited, and the widgets are gone
            return
        self._show_title()
        line = self.query_one("#status", Static)
        waits = fill(self.labels.waiting, key=_STOP_KEY)
        line.update(content(waits if event.status == "waiting" else ""))
        line.set_class(event.status == "running", "-running")
        line.set_class(event.status == "waiting", "-waiting")
        if self._spinner is not None:
            self._spin()
            if event.status == "running":
                self._spinner.resume()
            else:
                self._spinner.pause()
        self.refresh_bindings()
        box = self.query_one("#message", MessageBox)
        unlocked = box.disabled and event.status == "idle"
        if event.status == "running":
            # Textual would go to the first line of the chat when the button goes away
            self.screen.set_focus(None)
        box.disabled = event.status != "idle"
        if unlocked:
            box.focus()
        bar = self.query_one("#suggestions")
        await bar.remove_children()
        if event.status == "idle":
            await bar.mount_all([_SuggestionLine(text) for text in event.suggestions])

    def _show_title(self) -> None:
        # The agent may give its name with its capabilities
        self.title = plain(self.session.title)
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

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """
        Offer an action in the footer only while it does something.

        Args:
            action (str): The name of the action.
            parameters (tuple[object, ...]): Its parameters.

        Returns:
            bool | None: Whether the action can run now.
        """
        if action == "stop_run":
            return self.session.status != "idle"
        if action == "to_message":
            on_box = isinstance(self.focused, MessageBox)
            return self.session.status == "idle" and not on_box
        if action == "retry":
            return self.session.status == "idle" and bool(self.query(RetryButton))
        if action == "newest_message":
            return self.channel.view.is_behind
        if action == "to_answer":
            return bool(self.query(AnswerView))
        if action == "switch_theme":
            return next_theme(self._themes, self.theme) != self.theme
        return True

    @on(MessageBox.Submitted)
    def _send_message(self) -> None:
        box = self.query_one("#message", MessageBox)
        text = box.text.strip()
        if text and self.session.status == "idle":
            box.clear()
            self.ask(text)

    @on(Button.Pressed)
    def _press_button(self, event: Button.Pressed) -> None:
        # The session refuses a click that comes at the wrong time, and _do shows why
        if isinstance(event.button, _Suggestion):
            self.ask(event.button.text)
        elif isinstance(event.button, RetryButton):
            self.action_retry()
        elif isinstance(event.button, CardButton):
            interaction = self.channel.decode_interaction(event)
            self._do(self.session.interact(interaction))

    @on(Select.Changed)
    def _choose(self, event: Select.Changed) -> None:
        # Without a button in the card, a choice is the whole answer
        select = event.select
        if not isinstance(select, CardSelect) or event.value in (
            Select.NULL,
            select.sent,
        ):
            return
        if select.query_ancestor(ItemView).query(CardButton):
            return
        interaction = self.channel.decode_interaction(event)
        if self.session.status == "idle":
            select.sent = str(event.value)
        else:
            # The session refuses it, so the list shows the choice that the agent knows
            with select.prevent(Select.Changed):
                select.value = Select.NULL if select.sent is None else select.sent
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
        if self.focused is None and self.session.status == "waiting":
            for question in self.query(".item.approval.-open").results(ItemView):
                for control in question.query("*"):
                    if control.focusable:
                        control.focus()
                        return
        super().action_focus_next()

    def action_help_quit(self) -> None:
        """Say which key quits, because Ctrl+C does not."""
        text = fill(self.labels.press_to_quit, key=_QUIT_KEY)
        self.notify(plain(text), markup=False)

    def action_retry(self) -> None:
        """Start the run again that ended with an error."""
        self._do(self.session.retry())

    def action_newest_message(self) -> None:
        """Go to the end of the chat, and follow the answer again."""
        self.channel.view.anchor()

    def action_to_answer(self) -> None:
        """Go to the newest answer, or from an answer to the one before it."""
        answers = list(self.query(AnswerView))
        place = answers.index(self.focused) if self.focused in answers else 0
        answers[place - 1].focus()

    def action_to_message(self) -> None:
        """Go back to the message box."""
        self.query_one("#message").focus()

    def action_stop_run(self) -> None:
        """Stop the agent's run."""
        self._do(self.session.stop())

    def action_switch_theme(self) -> None:
        """Change between the dark and the light theme."""
        self.theme = next_theme(self._themes, self.theme)

    def _do(self, work: Awaitable[None]) -> None:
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
    theme: Theme | Sequence[Theme] | None = None,
    parts: Parts | None = None,
) -> None:
    """
    Open a chat with an agent in the terminal, until the user quits.

    Args:
        agent (str | Agent): Address of an AG-UI agent, or an agent such as
            `ScriptedAgent`.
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
        headers (Mapping[str, str] | None): Headers for every request to an address, such
            as an authorization.
        labels (Labels | None): The texts of the interface, for another language.
        message_actions (Mapping[str, MessageHandler] | None): Functions of an answer and the
            session, by their label in the footer. The keys 1 to 9 start them.
        on_rating (MessageHandler | None): Takes an answer that the user rated good or bad,
            with the session. Without it, no rating is asked for.
        on_error (ErrorHandler | None): Takes each error of a run, a front-end tool or a
            card, for example to report it.
        theme (Theme | Sequence[Theme] | None): Colours of your own, or a dark and a light
            theme that Ctrl+T switches between.
        parts (Parts | None): Functions of the session that return a Textual widget for a
            part of the chat: `title`, `welcome` or `footer`.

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
        labels=labels,
        message_actions=message_actions,
        on_rating=on_rating,
        on_error=on_error,
        theme=theme,
        parts=parts,
    ).run()
