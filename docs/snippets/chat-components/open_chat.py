"""Opens the chat of an example in the channel that the command names, `web` or `terminal`."""

import sys


def open_chat(agent, options):
    """Open a web page, or the terminal."""
    if "terminal" in sys.argv:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
    else:
        from ag_ui_kit import web

        web.run(agent, **options)
