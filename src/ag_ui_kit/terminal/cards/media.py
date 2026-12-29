"""Draws pictures, films, sounds, links and maps."""

from __future__ import annotations

from typing import Any, ClassVar

from textual.binding import Binding, BindingType
from textual.containers import VerticalGroup
from textual.content import Content
from textual.widget import Widget
from textual.widgets import Static

from ag_ui_kit import models
from ag_ui_kit.terminal.cards.base import Draw, Drawing, muted
from ag_ui_kit.terminal.pictures import PicturePlace
from ag_ui_kit.terminal.text import content, plain


class CardLink(Static, can_focus=True):
    """An address of a card, which the browser of the user opens."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("enter", "open", show=False)]

    def __init__(self, text: Content, url: str) -> None:
        """
        Draw the link.

        Args:
            text (Content): What stands for it.
            url (str): The address, which the model allows for the web only.
        """
        super().__init__(text, classes="card-link")
        self._url = plain(url)

    def on_click(self) -> None:
        """Open the address with the mouse."""
        self.action_open()

    def action_open(self) -> None:
        """Open the address."""
        self.app.open_url(self._url)


def _image(widget: models.Image, drawing: Drawing) -> Widget:
    return _picture(widget, drawing)


def _picture(picture: models.Picture, drawing: Drawing) -> Widget:
    """The picture where the terminal draws it, and what it shows."""
    lines = [f"[{drawing.labels.image}] {picture.alt}"]
    if picture.caption:
        lines.append(picture.caption)
    if not picture.url.lower().startswith("data:"):
        lines.append(picture.url)
    text = muted("\n".join(lines))
    return PicturePlace(text, url=picture.url, hosts=drawing.media.picture_hosts)


def _gallery(widget: models.Gallery, drawing: Drawing) -> Widget:
    pictures = [_picture(picture, drawing) for picture in widget.images]
    return VerticalGroup(*pictures, classes="card-widgets")


def _video(widget: models.Video, drawing: Drawing) -> Widget:
    return _player(drawing.labels.video, widget.title, widget.url)


def _audio(widget: models.Audio, drawing: Drawing) -> Widget:
    return _player(drawing.labels.audio, widget.title, widget.url)


def _player(kind: str, name: str, url: str) -> Widget:
    """The title of a film or a sound, and its address."""
    return VerticalGroup(
        Static(content(f"[{kind}] {name}")), CardLink(content(url), url)
    )


def _links(widget: models.Links, drawing: Drawing) -> Widget:
    lines: list[Widget] = []
    for number, item in enumerate(widget.items, start=1):
        start = f"{number}. " if widget.numbered else "• "
        name = Content(start) + content(item.title or item.url)
        if item.source:
            name += content(f"  {item.source}").stylize("dim")
        parts: list[Widget] = [Static(name)] if item.title else []
        address = Content(start if not item.title else " " * len(start))
        parts.append(CardLink(address + content(item.url), item.url))
        if item.text:
            parts.append(_below(item.text, start))
        lines += parts
    return VerticalGroup(*lines)


def _below(text: str, start: str) -> Widget:
    """Draw the line below an entry, where the words after its sign begin."""
    line = muted(text)
    line.styles.padding = (0, 0, 0, len(start))
    return line


def _map(widget: models.Map, drawing: Drawing) -> Widget:
    """The places as a list, because a map needs a finer drawing than a terminal has."""
    lines: list[Widget] = []
    for number, place in enumerate(widget.places, start=1):
        start = f"{number}. " if widget.route else "• "
        name = Content(start) + content(place.label)
        name += content(f"  {place.coordinates}").stylize("dim")
        lines.append(Static(name))
        if place.text:
            lines.append(_below(place.text, start))
    return VerticalGroup(*lines)


DRAW: dict[type[Any], Draw] = {
    models.Image: _image,
    models.Gallery: _gallery,
    models.Video: _video,
    models.Audio: _audio,
    models.Links: _links,
    models.Map: _map,
}
