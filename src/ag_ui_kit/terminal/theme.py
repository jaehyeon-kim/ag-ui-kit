"""The colours of the chat in the terminal, and the user's own colours in their place.

The values and their roles are those of the web channel, so that both look alike.
"""

import os
from collections.abc import Sequence
from dataclasses import replace

from textual.color import Color, ColorParseError
from textual.theme import Theme

_ROLES = (
    "primary",
    "secondary",
    "accent",
    "foreground",
    "background",
    "surface",
    "panel",
    "success",
    "warning",
    "error",
)
_READABLE = 4.5
"""The contrast that WCAG 2.2 asks for between a text and its ground."""

DARK = Theme(
    name="ag-ui-kit-dark",
    primary="#2563eb",
    secondary="#a2a9b6",
    accent="#8ab0ff",
    foreground="#e7e9ee",
    background="#131418",
    surface="#1b1d23",
    panel="#262930",
    success="#6fcf97",
    warning="#f0b95c",
    error="#f58c82",
)
LIGHT = Theme(
    name="ag-ui-kit-light",
    primary="#2563eb",
    secondary="#5b6270",
    accent="#2563eb",
    foreground="#1c1f26",
    background="#ffffff",
    surface="#f7f8fa",
    panel="#e9ecf1",
    success="#15713f",
    warning="#8a5300",
    error="#b42318",
    dark=False,
)


def complete(theme: Theme) -> Theme:
    """
    Check a theme, and fill in the colours that it leaves out.

    Args:
        theme (Theme): A theme of Textual. Only `name` and `primary` are needed.

    Returns:
        Theme: The theme with every colour the chat draws with. A text gets a lighter or a
            darker shade of its colour where it could not be read otherwise.

    Raises:
        TypeError: It is not a theme of Textual.
        ValueError: A value is not a colour.
    """
    if not isinstance(theme, Theme):
        raise TypeError(
            f"theme is {theme!r}. Pass a theme, such as "
            'textual.theme.Theme(name="shop", primary="#0f766e")'
        )
    base = DARK if theme.dark else LIGHT
    given = {role: getattr(theme, role) for role in _ROLES}
    for role, value in given.items():
        if value is not None:
            _check(theme.name, role, value)
    if theme.ansi:
        return theme
    if given["accent"] is None:
        given["accent"] = theme.primary
    colors = {role: value or getattr(base, role) for role, value in given.items()}
    grounds = [colors["background"], colors["surface"], colors["panel"]]

    def text(role: str) -> str:
        return _readable(colors[role], grounds)

    variables = {
        "text-muted": text("secondary"),
        "text-primary": text("accent"),
        "text-accent": text("accent"),
        "text-success": text("success"),
        "text-warning": text("warning"),
        "text-error": text("error"),
        "border": text("accent"),
        "border-blurred": Color.parse(colors["background"])
        .blend(Color.parse(colors["foreground"]), 0.45)
        .hex,
        "button-color-foreground": _on(colors["primary"]),
        "footer-background": colors["background"],
        "footer-key-foreground": text("accent"),
        "footer-description-foreground": text("secondary"),
    }
    return replace(theme, **colors, variables=variables | theme.variables)


def themes_of(own: Theme | Sequence[Theme] | None) -> list[Theme]:
    """
    List the themes that the user can switch between.

    Args:
        own (Theme | Sequence[Theme] | None): The user's theme, or one for a dark and one
            for a light ground, or None for those of ag-ui-kit.

    Returns:
        list[Theme]: One theme, or two.

    Raises:
        TypeError: One of them is not a theme of Textual.
        ValueError: A value is not a colour, or two themes are not a dark and a light one.
    """
    if own is None:
        return [complete(DARK), complete(LIGHT)]
    if isinstance(own, Theme) or not isinstance(own, Sequence) or isinstance(own, str):
        return [complete(own)]  # complete refuses any other type
    themes = [complete(theme) for theme in own]
    if len(themes) != 1 and sorted(theme.dark for theme in themes) != [False, True]:
        names = ", ".join(repr(theme.name) for theme in themes) or "none"
        raise ValueError(
            f"theme takes one theme, or a dark and a light one, not {names}. "
            "Set dark=False in the light one"
        )
    return themes


def first_theme(themes: list[Theme], color_system: str | None) -> str:
    """
    Choose the theme that suits the terminal.

    Args:
        themes (list[Theme]): The themes of the chat.
        color_system (str | None): What the terminal can draw, as Rich names it.

    Returns:
        str: The name of a theme. A terminal with 16 colours gets one of Textual's themes
            that use the terminal's own colours, because it would change any other colour.
    """
    # Some terminals tell "foreground;background" with the numbers of the 16 colours
    ground = os.environ.get("COLORFGBG", "").rpartition(";")[2]
    light = ground in ("7", "15")
    if color_system == "standard":
        return "ansi-light" if light else "ansi-dark"
    return next((t.name for t in themes if t.dark != light), themes[0].name)


def next_theme(themes: list[Theme], name: str) -> str:
    """
    Name the theme that follows the one in use.

    Args:
        themes (list[Theme]): The themes of the chat.
        name (str): The theme in use.

    Returns:
        str: The other theme of the chat, or the same one when there is only one.
    """
    ansi = {"ansi-dark": "ansi-light", "ansi-light": "ansi-dark"}
    if name in ansi:
        return ansi[name]
    names = [theme.name for theme in themes]
    if name not in names:
        return names[0]
    return names[(names.index(name) + 1) % len(names)]


def _check(theme: str, role: str, value: str) -> None:
    try:
        Color.parse(value)
    except (ColorParseError, TypeError, AttributeError):
        raise ValueError(
            f"{role} of the theme {theme!r} is {value!r}, which is not a colour. "
            "Write it as #rrggbb, such as #0f766e"
        ) from None


def contrast(one: str, other: str) -> float:
    """
    Measure how well one colour can be read on another, as WCAG 2.2 defines it.

    Args:
        one (str): A colour, such as `#1c1f26`.
        other (str): The other colour.

    Returns:
        float: From 1 for the same colour to 21 for black on white.
    """

    def luminance(color: str) -> float:
        parts = [
            part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4
            for part in Color.parse(color).normalized
        ]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    darker, lighter = sorted((luminance(one), luminance(other)))
    return (lighter + 0.05) / (darker + 0.05)


def _on(ground: str) -> str:
    """White or black, whichever is easier to read. White wins where both can be read."""
    if contrast("#ffffff", ground) >= _READABLE:
        return "#ffffff"
    return max("#ffffff", "#000000", key=lambda color: contrast(color, ground))


def _readable(color: str, grounds: list[str]) -> str:
    """The nearest shade of a colour that can be read on each of the grounds."""
    towards = Color.parse(_on(grounds[0]))
    start = Color.parse(color)
    for step in range(21):
        shade = start.blend(towards, step / 20).hex
        if min(contrast(shade, ground) for ground in grounds) >= _READABLE:
            return shade
    return towards.hex
