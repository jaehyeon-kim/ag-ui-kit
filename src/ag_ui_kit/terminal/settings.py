"""The screen over the chat with the settings of the agent."""

from textual import on
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from ag_ui_kit.client import ChatSession
from ag_ui_kit.terminal.cards import CardButton, card_values, check_card, draw_card
from ag_ui_kit.terminal.lists import Do, KeyLine
from ag_ui_kit.terminal.text import content, plain


class SettingsScreen(ModalScreen[None]):
    """The card of the settings, whose button keeps them and closes the screen."""

    def __init__(self, session: ChatSession, do: Do) -> None:
        """
        Prepare the card.

        Args:
            session (ChatSession): The chat, which knows the settings.
            do (Do): Follows work of the session.
        """
        super().__init__(classes="over settings")
        self._session = session
        self._do = do
        self._bindings.bind("escape", "dismiss", plain(session.labels.back))

    def compose(self) -> ComposeResult:
        """
        Draw the card with the present values.

        Yields:
            Widget: The title, the card and the keys.
        """
        session = self._session
        yield Static(content(session.labels.settings), classes="over-title")
        card, kept = session.settings_card()
        with VerticalScroll(can_focus=False):
            yield draw_card(
                card,
                session.labels,
                components=session.components,
                media=session.media,
                before=kept,
            )
        yield KeyLine()

    @on(Button.Pressed)
    def _save(self, event: Button.Pressed) -> None:
        # The chat below would look for the item of the card
        event.stop()
        # A second key can come before the screen is gone
        if not self.is_current:
            return
        if isinstance(event.button, CardButton) and check_card(self):
            values = card_values(self)
            self.dismiss()
            self._do(self._session.set_settings(values))
