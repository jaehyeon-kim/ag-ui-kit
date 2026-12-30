"""The web channel: a chat with an AG-UI agent in a NiceGUI page.

`run` serves the chat as a web app, and `chat` puts it into an existing NiceGUI page.
`draw_card` draws one card, `draw_logo` a logo, `draw_mode_button` the button for light and
dark, and `WebChannel` the items of a chat.
`favicon` returns the icon of the browser tab. `Theme` sets the colours, the fonts and the
corners, and `Brand` the logo, the pictures and the greeting. `Voice` lets the user speak a
message and hear an answer.
"""

from ag_ui_kit.client.errors import MissingExtraError

try:
    import nicegui  # noqa: F401
except ImportError as error:
    raise MissingExtraError("ag_ui_kit.web", "web") from error

from ag_ui_kit.web.app import chat, draw_logo, run
from ag_ui_kit.web.brand import Brand, favicon
from ag_ui_kit.web.cards import draw_card
from ag_ui_kit.web.channel import WebChannel
from ag_ui_kit.web.mode import draw_mode_button
from ag_ui_kit.web.theme import Colors, Theme
from ag_ui_kit.web.voice import Recording, Voice

__all__ = [
    "Brand",
    "Colors",
    "Recording",
    "Theme",
    "Voice",
    "WebChannel",
    "chat",
    "draw_card",
    "draw_logo",
    "draw_mode_button",
    "favicon",
    "run",
]
