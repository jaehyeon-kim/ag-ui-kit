"""The signs of an application in its chat: a logo and pictures of the speakers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from html import escape
from pathlib import Path

from nicegui import app, helpers, ui

# An address is written into a style, where a quote, a bracket or a space would end it
_ADDRESS = re.compile(
    r"https?://[^\s\"'()<>\\]+|data:image/(png|jpeg|gif|webp);base64,[A-Za-z0-9+/=]+"
)
_PICTURES = frozenset({".gif", ".ico", ".jpeg", ".jpg", ".png", ".svg", ".webp"})
_INITIALS = re.compile(r"[^\s\"\\<>./]{1,3}")
OWN = "ag-ui-kit"
"""Stands for the icon of this package, where a picture is asked for."""
_OWN_ICON = Path(__file__).with_name("icon.png")


@dataclass(frozen=True, kw_only=True)
class Brand:
    """The logo of an application and the pictures of the speakers. Every value is optional.

    A picture is the path of a file on the server, or an address that starts with https://,
    http:// or data:image/. Only the named file is served, never its folder. The logo and
    the icon are those of ag-ui-kit until they are set, and None shows none.

    Example:
        ```python
        brand = web.Brand(logo="logo.svg", assistant="SA")
        web.run("http://127.0.0.1:8000/", title="Shop Assistant", brand=brand)
        ```
    """

    logo: str | Path | None = "ag-ui-kit"
    """The picture before the title, and above the greeting of an empty chat."""
    logo_dark: str | Path | None = None
    """The logo in dark mode, when the first one cannot be seen on a dark ground."""
    icon: str | Path | None = "ag-ui-kit"
    """The icon of the browser tab, for `web.run`: a picture, an emoji or up to three letters."""
    assistant: str | Path | None = None
    """What stands beside the answers: a picture, or up to three letters."""
    user: str | Path | None = None
    """What stands beside the user's messages: a picture, or up to three letters."""

    def __post_init__(self) -> None:
        """Check the pictures.

        Raises:
            ValueError: A picture is no address, no file or no kind of picture that a
                browser shows, or `logo_dark` is given without `logo`.
        """
        for name in ("logo", "logo_dark", "icon", "assistant", "user"):
            value = getattr(self, name)
            may_be_text = name in ("icon", "assistant", "user")
            if value in (None, OWN) or (may_be_text and _is_text(value)):
                continue
            _check_picture(name, value)
        if self.logo_dark is not None and self.logo in (None, OWN):
            raise ValueError("logo_dark needs logo, which the light mode shows")

    def variables(self) -> dict[str, str]:
        """Write the pictures of the speakers as CSS variables for the element of a chat.

        Returns:
            The variables, by name.
        """
        found: dict[str, str] = {}
        for name in ("assistant", "user"):
            value = getattr(self, name)
            if value is None:
                continue
            if _is_text(value):
                found[f"--agk-{name}-text"] = f'"{value}"'
            else:
                found[f"--agk-{name}-picture"] = f'url("{address(value)}")'
        return found

    def classes(self) -> str:
        """Return the CSS classes that make room for the pictures of the speakers."""
        names = [n for n in ("assistant", "user") if getattr(self, n) is not None]
        return " ".join(f"agk-with-{name}" for name in names)


def favicon(brand: Brand | None = None) -> str | Path:
    """Return the icon of the browser tab for a page of your own, such as one with `web.chat`.

    `web.run` sets the icon itself.

    Args:
        brand: The signs of the application. Without it, the icon is that of ag-ui-kit.

    Returns:
        An address, a file, or a text as a drawing, because NiceGUI draws one character only.

    Example:
        ```python
        ui.run(favicon=web.favicon())
        ```
    """
    brand = brand or Brand()
    if brand.icon is None:
        return "data:,"  # an empty icon, because NiceGUI shows its own without one
    if brand.icon == OWN:
        return _OWN_ICON
    if not isinstance(brand.icon, str) or not _is_text(brand.icon):
        return brand.icon
    size = 100
    if brand.icon.isascii():
        size = {1: 100, 2: 80}.get(len(brand.icon), 56)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">'
        '<text x="64" y="64" text-anchor="middle" dominant-baseline="central" '
        f'font-family="sans-serif" font-size="{size}">{escape(brand.icon)}</text>'
        "</svg>"
    )


def address(picture: str | Path) -> str:
    """Return the address of a picture that `Brand` has checked, and serve it if it is a file.

    Args:
        picture: An address or the path of a file.

    Returns:
        The address, which cannot be guessed for a file. Behind a proxy that gives the chat
        a path, it starts with that path.
    """
    if isinstance(picture, str) and _ADDRESS.fullmatch(picture):
        return picture
    return path_of_page() + _serve(file_of(picture).resolve())


def file_of(picture: str | Path) -> Path:
    """Return the file of a picture that is no address.

    Args:
        picture: The path of a file, or the name of this package for its icon.

    Returns:
        The file.
    """
    return _OWN_ICON if picture == OWN else Path(picture)


def path_of_page() -> str:
    """Return the path before each address of the current page, as NiceGUI finds it."""
    try:
        request = ui.context.client.request
    except RuntimeError:  # a page that NiceGUI builds before anybody asks for it
        return ""
    root: str = request.scope.get("root_path", "")
    return helpers.get_forwarded_prefix(request) + root


@cache
def _serve(file: Path) -> str:
    """Serve one file. Each page shows the same file, so it gets one address."""
    return app.add_static_file(local_file=file)


def _is_text(value: str | Path) -> bool:
    """Tell whether a value is letters or an emoji, and not a picture."""
    return isinstance(value, str) and _INITIALS.fullmatch(value) is not None


def _check_picture(name: str, value: str | Path) -> None:
    """Refuse what is neither an address nor a file with a picture."""
    if isinstance(value, str) and _ADDRESS.fullmatch(value):
        return
    if isinstance(value, str) and ":" in value.split("/")[0][2:]:
        raise ValueError(
            f"{name} is {value[:80]!r}. An address of a picture starts with https://, "
            "http:// or data:image/ and holds no space, quote or bracket"
        )
    file = Path(value)
    if not file.is_file():
        raise ValueError(f"{name} is {str(value)[:80]!r}, and there is no such file")
    if file.suffix.lower() not in _PICTURES:
        raise ValueError(
            f"{name} is {str(value)!r}. Use a file that ends in "
            f"{', '.join(sorted(_PICTURES))}"
        )
