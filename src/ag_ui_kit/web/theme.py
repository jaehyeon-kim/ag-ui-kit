"""The look of the web channel: the styles in `chat.css`, and what an application may set."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Literal
from weakref import WeakSet

from nicegui import Client, core, ui

_CSS = Path(__file__).with_name("chat.css").read_text(encoding="utf-8")
_JS = Path(__file__).with_name("chat.js").read_text(encoding="utf-8")
_HEX = re.compile(r"#[0-9a-fA-F]{6}")
_DEFAULT = re.compile(r"var\(--agk-(light|dark)-([a-z-]+), (#\w{6})\)")
# A font is written into a style, where these characters would end its value
_NOT_IN_A_FONT = re.compile(r"[;{}<>\\]")

_TEXT_CONTRAST = 4.5
"""The least contrast of text with its ground, from WCAG 2.2, 1.4.3."""
_TINT = 0.12
"""How much of its colour the ground of a badge or an error has. chat.css says the same."""
_MAX_RADIUS = 24

_Mode = Literal["light", "dark"]
_MODES: tuple[_Mode, _Mode] = ("light", "dark")
_GROUNDS = ("page", "surface", "quiet")
_SHADED = ("primary", "success", "warning", "danger")
"""The roles that a text has too, so each is shown in a shade that can be read."""

_styled: WeakSet[Client] = WeakSet()
"""The pages that have the styles already."""


@dataclass(frozen=True, kw_only=True)
class Colors:
    """The colours of a chat by their role, each as `#rrggbb`. One left out keeps its default."""

    primary: str | None = None
    """The main button, the ring around what has the focus, and links."""
    page: str | None = None
    """The background of the page of `web.run`. With `web.chat`, the chat has none."""
    surface: str | None = None
    """The ground of a card and of the message box."""
    quiet: str | None = None
    """The ground of the user's messages and of code."""
    text: str | None = None
    """The text."""
    muted: str | None = None
    """Secondary text: tool calls, labels and the header of a table."""
    border: str | None = None
    """The border of a card and the lines of a table."""
    control: str | None = None
    """The border of a list and of a box in a card. A button and the message box have it in a
    lighter shade."""
    success: str | None = None
    """What went well, such as an approval."""
    warning: str | None = None
    """What waits for the user."""
    danger: str | None = None
    """An error, a failed tool call and a button that destroys something."""

    def __post_init__(self) -> None:
        """Check the colours.

        Raises:
            ValueError: A colour is not written as `#rrggbb`.
        """
        for name, value in self.given().items():
            if not isinstance(value, str) or not _HEX.fullmatch(value):
                raise ValueError(
                    f"{name} is {value!r}. Write the colour as #rrggbb, such as #0f766e"
                )

    def given(self) -> dict[str, str]:
        """Return the colours that are set, by role."""
        values = {role.name: getattr(self, role.name) for role in fields(self)}
        return {role: value for role, value in values.items() if value is not None}


@dataclass(frozen=True, kw_only=True)
class Theme:
    """The colours, fonts and corners of a chat. Every value is optional.

    A theme changes the chat only, and not the page around it.

    Example:
        ```python
        theme = web.Theme(light=web.Colors(primary="#0f766e"), radius=4)
        web.run("http://127.0.0.1:8000/", theme=theme)
        ```
    """

    light: Colors = field(default_factory=Colors)
    """The colours of the light mode."""
    dark: Colors = field(default_factory=Colors)
    """The colours of the dark mode. Without them, it takes the primary, success, warning and
    danger colours of the light mode, in a shade that can be read on a dark ground."""
    mode: Literal["light", "dark", "system"] = "system"
    """With `system`, the page of `web.run` follows the system of the user, and `web.chat` the
    page around it."""
    font: str | None = None
    """The font of the text, as CSS writes it, such as `"Inter, sans-serif"`. The page has to
    load it. Without it, the chat has the font of the user's system."""
    mono_font: str | None = None
    """The font of code."""
    radius: int | None = None
    """The radius of a card's corners in pixels, from 0 to 24. The other corners follow it."""
    css: str | Path | None = None
    """A stylesheet, as the path of a file or as text. Its styles are stronger than the styles
    of the chat."""

    def __post_init__(self) -> None:
        """Check the values, because a browser ignores a wrong one without a word.

        Raises:
            ValueError: A value is wrong, or a text could not be read on its ground.
        """
        if self.mode not in ("light", "dark", "system"):
            raise ValueError(f"mode is {self.mode!r}. Use light, dark or system")
        for name in ("font", "mono_font"):
            font = getattr(self, name)
            if font is not None and (not font.strip() or _NOT_IN_A_FONT.search(font)):
                raise ValueError(
                    f"{name} is {font!r}. Write the names of fonts with commas between "
                    "them, such as Inter, sans-serif"
                )
        if self.radius is not None and not (
            type(self.radius) is int and 0 <= self.radius <= _MAX_RADIUS
        ):
            raise ValueError(
                f"radius is {self.radius!r}. Use a whole number from 0 to {_MAX_RADIUS}"
            )
        if isinstance(self.css, Path) and not self.css.is_file():
            raise ValueError(f"css is {str(self.css)!r}, and there is no such file")
        if isinstance(self.css, str) and "{" not in self.css:
            raise ValueError(
                f"css is {self.css!r}, which holds no style. Write a file as Path({self.css!r})"
            )
        self._check_texts()

    def colors(self, mode: _Mode) -> dict[str, str]:
        """Return every colour of a mode, as the page shows it.

        Args:
            mode: `light` or `dark`.

        Returns:
            The colour of each role. `on-primary` is the text on the main button, and
            `accent` the primary colour in a shade that can be read as a link.
        """
        given = (self.light if mode == "light" else self.dark).given()
        if mode == "dark":
            for role in _SHADED:
                if role not in given and role in self.light.given():
                    given[role] = self.light.given()[role]
        found = {**_DEFAULTS[mode], **given}
        if "primary" in given:
            found["on-primary"] = _text_on(found["primary"])
        found["accent"] = _readable(found["primary"], found)
        for role in ("success", "warning", "danger"):
            found[role] = _readable(found[role], found)
        return found

    def variables(self) -> dict[str, str]:
        """Write the theme as CSS variables for the element around a chat.

        Returns:
            The variables that differ from `chat.css`, by name.
        """
        found: dict[str, str] = {}
        for mode in _MODES:
            for role, color in self.colors(mode).items():
                if color != _DEFAULTS[mode][role]:
                    found[f"--agk-{mode}-{role}"] = color
        if self.font is not None:
            found["--agk-font"] = self.font
        if self.mono_font is not None:
            found["--agk-mono-font"] = self.mono_font
        if self.radius is not None:
            found["--agk-radius"] = f"{self.radius}px"
        return found

    def classes(self) -> str:
        """Return the CSS classes of the element around a chat."""
        return "agk" if self.mode == "system" else f"agk agk-{self.mode}"

    def _check_texts(self) -> None:
        """Refuse a text that could not be read on one of its grounds."""
        for mode in _MODES:
            colors = self.colors(mode)
            for role in ("text", "muted"):
                for ground in _GROUNDS:
                    ratio = contrast(colors[role], colors[ground])
                    if ratio < _TEXT_CONTRAST:
                        raise ValueError(
                            f"in the {mode} colours, {role} {colors[role]} has a contrast "
                            f"of {ratio:.1f} with {ground} {colors[ground]}. A text needs "
                            f"{_TEXT_CONTRAST}, so change one of the two"
                        )


def load_styles(theme: Theme | None = None) -> None:
    """Give the current page the styles and the script of the chat, once, and own styles.

    Args:
        theme: The theme, whose own styles are added after those of the chat.
    """
    client = ui.context.client
    if client not in _styled:
        _styled.add(client)
        ui.add_css(_CSS)
        # NiceGUI runs a script without pages once before it starts, and again for each visit
        if core.is_loop_running():
            client.run_javascript(_JS)
    if theme is not None and theme.css is not None:
        css = theme.css
        ui.add_css(css.read_text(encoding="utf-8") if isinstance(css, Path) else css)


def chart_theme() -> dict[str, Any]:
    """Return the ECharts theme of a chart in the chat.

    Returns:
        The theme. Its colours are CSS variables, which a chart drawn as SVG follows into
        dark mode.
    """
    text = {"color": "var(--agk-muted)", "fontFamily": "sans-serif", "fontSize": 12}
    line = {"lineStyle": {"color": "var(--agk-border)"}}
    axis = {
        "axisLabel": text,
        "axisLine": line,
        "axisTick": {"show": False},
        "splitLine": line,
        "nameTextStyle": text,
    }
    # ECharts cannot lighten a CSS variable, and would hide the part below the pointer
    still = {"emphasis": {"disabled": True}}
    return {
        "color": [
            "var(--agk-accent)",
            "#0d9488",
            "#c2740c",
            "#8b5cf6",
            "#db2777",
            "#6b8e23",
            "#64748b",
            "#a8693d",
        ],
        "textStyle": text,
        "title": {
            "left": 0,
            "top": 0,
            "padding": 0,
            "textStyle": {**text, "color": "var(--agk-text)", "fontSize": 14},
        },
        "legend": {"textStyle": text, "itemGap": 24},
        "grid": {"left": 4, "right": 4, "top": 16, "bottom": 0, "containLabel": True},
        "bar": {
            "barMaxWidth": 48,
            "itemStyle": {"borderRadius": [4, 4, 0, 0]},
            **still,
        },
        "line": {"symbol": "circle", "symbolSize": 6, **still},
        # Without its own colour, ECharts draws a white line around each label
        "pie": {"label": {**text, "textBorderWidth": 0}, **still},
        # No card draws one, but an application can
        "sankey": {"label": {**text, "color": "var(--agk-text)", "textBorderWidth": 0}},
        "categoryAxis": axis,
        "valueAxis": {**axis, "axisLine": {"show": False}},
        "timeAxis": axis,
        "logAxis": axis,
    }


def contrast(first: str, second: str) -> float:
    """Measure the contrast of two colours as WCAG 2.2 defines it.

    Args:
        first: A colour as `#rrggbb`.
        second: The other colour.

    Returns:
        The ratio, from 1 for the same colour to 21 for black on white.
    """
    dark, light = sorted((_luminance(first), _luminance(second)))
    return (light + 0.05) / (dark + 0.05)


def mix(first: str, second: str, share: float) -> str:
    """Mix two colours, as `color-mix` of CSS does in sRGB.

    Args:
        first: A colour as `#rrggbb`.
        second: The other colour.
        share: How much of the first colour the mix has, from 0 to 1.

    Returns:
        The mix as `#rrggbb`.
    """
    pairs = zip(_parts(first), _parts(second), strict=True)
    return "#" + "".join(f"{round(a * share + b * (1 - share)):02x}" for a, b in pairs)


def _luminance(color: str) -> float:
    """Return the relative luminance of a colour, from 0 for black to 1 for white."""
    red, green, blue = (
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in (part / 255 for part in _parts(color))
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _parts(color: str) -> tuple[int, int, int]:
    """Split a colour into red, green and blue."""
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _text_on(color: str) -> str:
    """Return white, or black where white could not be read on the colour."""
    return "#ffffff" if contrast("#ffffff", color) >= _TEXT_CONTRAST else "#000000"


def _readable(color: str, colors: dict[str, str]) -> str:
    """Return the shade closest to a colour that can be read on each ground of a mode.

    Raises:
        ValueError: Not even black or white can be read on all of them.
    """
    surface = colors["surface"]
    end = "#000000" if _luminance(surface) > 0.18 else "#ffffff"
    shade = color
    for step in range(21):
        shade = mix(end, color, step / 20)
        grounds = [colors[name] for name in _GROUNDS] + [mix(shade, surface, _TINT)]
        if min(contrast(shade, ground) for ground in grounds) >= _TEXT_CONTRAST:
            return shade
    raise ValueError(
        f"no shade of {color} can be read on page {colors['page']}, surface {surface} and "
        "the other grounds. Use lighter or darker ones"
    )


_DEFAULTS: dict[str, dict[str, str]] = {
    name: {role: color for mode, role, color in _DEFAULT.findall(_CSS) if mode == name}
    for name in _MODES
}
"""The colours of each mode, as `chat.css` writes them."""
