"""The terminal channel: a chat with an AG-UI agent as a Textual app.

`run` opens the chat. `ChatApp` is the app itself, for a program that adds its own
bindings or styles. `TerminalChannel` draws the items of a chat and `draw_card` one card.
"""

from ag_ui_kit.client.errors import MissingExtraError

try:
    import textual  # noqa: F401
except ImportError as error:
    raise MissingExtraError("ag_ui_kit.terminal", "terminal") from error

from ag_ui_kit.terminal.app import ChatApp, run
from ag_ui_kit.terminal.cards import draw_card
from ag_ui_kit.terminal.channel import TerminalChannel

__all__ = ["ChatApp", "TerminalChannel", "draw_card", "run"]
