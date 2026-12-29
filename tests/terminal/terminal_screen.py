"""Reads the screen of a Textual app as text."""

from typing import Any

from textual.app import App


def screen_text(app: App[Any]) -> str:
    """
    Return what the user sees.

    Args:
        app (App[Any]): The running app.

    Returns:
        str: The lines of the screen, without spaces at their ends.
    """
    width, height = app.size
    lines = app.screen._compositor.render_strips(app.size)
    assert len(lines) == height
    return "\n".join(strip.text[:width].rstrip() for strip in lines)
