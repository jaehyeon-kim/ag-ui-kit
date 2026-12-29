"""The web channel: a chat with an AG-UI agent in a NiceGUI page.

`run` serves the chat as a web app of its own, and `chat` puts it into a page of yours.
`draw_card` draws one card, and `WebChannel` the items of a chat. `Theme` sets the colours,
the fonts and the corners, and `Brand` the logo, the pictures and the greeting.
"""

from ag_ui_kit.client.errors import MissingExtraError

try:
    import nicegui  # noqa: F401
except ImportError as error:
    raise MissingExtraError("ag_ui_kit.web", "web") from error

from ag_ui_kit.web.app import chat, run
from ag_ui_kit.web.brand import Brand
from ag_ui_kit.web.cards import draw_card
from ag_ui_kit.web.channel import WebChannel
from ag_ui_kit.web.theme import Colors, Theme

__all__ = ["Brand", "Colors", "Theme", "WebChannel", "chat", "draw_card", "run"]
