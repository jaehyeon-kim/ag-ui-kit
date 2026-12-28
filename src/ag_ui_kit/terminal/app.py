"""The chat as a Textual app: the conversation, the suggestions and the message box."""

import logging
import os
from collections.abc import Awaitable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, ClassVar

from textual import events, on
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import VerticalGroup
from textual.message import Message
from textual.theme import Theme
from textual.timer import Timer
from textual.widgets import Button, Footer, Select, Static, TextArea

from ag_ui_kit.channels import Delivery
from ag_ui_kit.client import Agent, ChatSession, FrontendTool
from ag_ui_kit.client.errors import AgUiKitError
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.session import ActionHandler, Suggestions
from ag_ui_kit.terminal.cards import CardButton, CardSelect
from ag_ui_kit.terminal.channel import Conversation, ItemView, TerminalChannel
from ag_ui_kit.terminal.text import content, plain
from ag_ui_kit.terminal.theme import first_theme, next_theme, themes_of

_log = logging.getLogger("ag_ui_kit.terminal")

_STATUS = {
    "idle": "",
    "running": "The agent is working. Press Escape to stop it.",
    "waiting": "Answer the question above, or press Escape to cancel it.",
}
_FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


class _Suggestion(Button):
    """A message that the user sends with one click."""

    def __init__(self, text: str) -> None:
        super().__init__(content(f"› {text}"), compact=True)
        self.text = text


class MessageBox(TextArea):
    """The box for a message, which keeps the lines of a pasted text."""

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


class ChatApp(App[None]):
    """A chat with one agent in the terminal."""

    # The whole path, because Textual looks for a name beside the file of a subclass
    CSS_PATH = Path(__file__).with_name("chat.tcss")
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "stop_run", "Stop"),
        Binding("ctrl+t", "switch_theme", "Light or dark"),
        Binding("ctrl+q", "quit", "Quit"),
    ]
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
        theme: Theme | Sequence[Theme] | None = None,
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
            theme (Theme | Sequence[Theme] | None): Colours of your own, or a dark and a
                light theme that Ctrl+T switches between.

        Raises:
            TypeError: `theme` is not a theme.
            ValueError: `theme` holds a value that is not a colour, or two themes that are
                not a dark and a light one.
        """
        super().__init__()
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
        )
        self.channel = TerminalChannel(self.session, components)
        self._delivery = Delivery(self.session, self.channel)

    def compose(self) -> ComposeResult:
        """
        Lay out the screen.

        Yields:
            Widget: The parts of the screen, from top to bottom.
        """
        yield Static(id="title")
        yield self.channel.view
        yield VerticalGroup(id="suggestions")
        yield Static(id="status")
        yield MessageBox(
            placeholder="Write a message", id="message", highlight_cursor_line=False
        )
        yield Footer()

    def on_mount(self) -> None:
        """Start to draw the chat."""
        self._spinner = self.set_interval(0.1, self._spin, pause=True)
        self._show_title()
        self._do(self._delivery.start())
        self.query_one("#message").focus()

    async def on_unmount(self) -> None:
        """Stop the run and close the connection to the agent."""
        await self._delivery.stop()
        await self.session.close()

    @on(Conversation.StatusChanged)
    async def _show_status(self, event: Conversation.StatusChanged) -> None:
        """Lock the message box while the agent works, and offer the suggestions."""
        if not self.is_running:
            # The user quit while this message waited, and the widgets are gone
            return
        self._show_title()
        line = self.query_one("#status", Static)
        line.update(_STATUS[event.status])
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
        box.disabled = event.status != "idle"
        if unlocked:
            box.focus()
        bar = self.query_one("#suggestions")
        await bar.remove_children()
        if event.status == "idle":
            await bar.mount_all([_Suggestion(text) for text in event.suggestions])

    def _show_title(self) -> None:
        # The agent may give its name with its capabilities
        self.title = plain(self.session.title)
        self.query_one("#title", Static).update(content(self.title))

    def _spin(self) -> None:
        """Move the sign that says that the agent still works."""
        if self.session.status != "running" or not self.is_running:
            return
        if self.animation_level != "none":
            self._frame = (self._frame + 1) % len(_FRAMES)
        text = f"{_FRAMES[self._frame]} {_STATUS['running']}"
        self.query_one("#status", Static).update(text)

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
        self._do(self.session.send(text))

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
    theme: Theme | Sequence[Theme] | None = None,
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
        theme (Theme | Sequence[Theme] | None): Colours of your own, or a dark and a light
            theme that Ctrl+T switches between.

    Raises:
        TypeError: `theme` is not a theme.
        ValueError: `theme` holds a value that is not a colour, or two themes that are not
            a dark and a light one.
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
        theme=theme,
    ).run()
