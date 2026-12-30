"""Draws pictures, films, sounds, links and maps."""

from __future__ import annotations

from html import escape
from typing import Any

from nicegui import ui

from ag_ui_kit import models
from ag_ui_kit.client.labels import fill
from ag_ui_kit.web.cards.base import Draw, Drawing, draw_title
from ag_ui_kit.web.elements import icon_button, switch


def _draw_image(widget: models.Image, drawing: Drawing) -> None:
    """Draw a picture with the text that replaces it for a reader who cannot see it."""
    with ui.column().classes("agk-figure"):
        _picture(widget, "agk-picture")
        if widget.caption:
            ui.label(widget.caption).classes("agk-small")


def _picture(picture: models.Picture, look: str, *, named: bool = True) -> ui.element:
    """Draw the picture alone. A button around it can have its name instead."""
    element = ui.element("img").classes(look)
    # Set as values, because a text for `props` would be read as several properties
    element.props["src"] = picture.url
    element.props["alt"] = picture.alt if named else ""
    element.props["referrerpolicy"] = "no-referrer"
    return element


def _draw_gallery(widget: models.Gallery, drawing: Drawing) -> None:
    """Draw a row of pictures. A click shows one large below the row."""
    labels = drawing.labels
    shown: int | None = None
    buttons: list[ui.element] = []

    def show(number: int | None) -> None:
        nonlocal shown
        # A second click closes the picture
        shown = None if number == shown else number
        for n, button in enumerate(buttons):
            button.props["aria-expanded"] = str(n == shown).lower()
            switch(button, "agk-thumb-open", on=n == shown)
        large.clear()
        large.set_visibility(shown is not None)
        if shown is None:
            return
        picture = widget.images[shown]
        with large:
            icon_button("sym_r_close", labels.smaller, lambda: show(None)).classes(
                "agk-large-close"
            )
            _picture(picture, "agk-picture")
            ui.label(picture.caption or picture.alt).classes("agk-small")

    with ui.element("ul").classes("agk-gallery") as row:
        # The row scrolls, and its buttons bring the keyboard to every picture
        row.props["role"] = "list"
        for number, picture in enumerate(widget.images):
            with (
                ui.element("li"),
                ui.element("button").classes("agk-thumb") as button,
            ):
                button.props["type"] = "button"
                button.props["aria-label"] = fill(labels.larger, name=picture.alt)
                button.props["aria-expanded"] = "false"
                button.on("click", lambda number=number: show(number))
                _picture(picture, "agk-thumb-picture", named=False)
                if picture.caption:
                    ui.label(picture.caption).classes("agk-small agk-thumb-caption")
            buttons.append(button)
    large = ui.column().classes("agk-figure agk-large")
    large.set_visibility(False)


def _draw_video(widget: models.Video, drawing: Drawing) -> None:
    """Draw a film that asks for nothing before the user starts it."""
    with ui.column().classes("agk-figure"):
        draw_title(widget.title)
        player = ui.video(widget.url).classes("agk-video")
        player.props["preload"] = "none"
        player.props["aria-label"] = widget.title


def _draw_audio(widget: models.Audio, drawing: Drawing) -> None:
    """Draw a sound that asks for nothing before the user starts it."""
    with ui.column().classes("agk-figure"):
        draw_title(widget.title)
        player = ui.audio(widget.url).classes("agk-audio")
        player.props["preload"] = "none"
        player.props["aria-label"] = widget.title


def _draw_links(widget: models.Links, drawing: Drawing) -> None:
    """Draw links that open in a tab of their own, so that the chat stays."""
    tag = "ol" if widget.numbered else "ul"
    look = "agk-links agk-links-numbered" if widget.numbered else "agk-links"
    with ui.element(tag).classes(look):
        for item in widget.items:
            with ui.element("li"):
                link = ui.link(item.title or item.url, item.url, new_tab=True)
                link.classes("agk-link")
                # A page that opens learns nothing of the chat, and cannot reach it
                link.props["rel"] = "noopener noreferrer"
                with link:
                    sign = ui.icon("sym_r_open_in_new").classes("agk-link-sign")
                    sign.props["role"] = "img"
                    sign.props["aria-label"] = drawing.labels.new_tab
                if item.source:
                    ui.label(item.source).classes("agk-small")
                if item.text:
                    ui.label(item.text).classes("agk-text agk-small")


def _draw_map(widget: models.Map, drawing: Drawing) -> None:
    """Draw the places on a map, if the application named a server, and as a list."""
    media = drawing.media
    if media.map_tiles is not None:
        _draw_leaflet(widget, drawing)
    tag = "ol" if widget.route else "ul"
    with ui.element(tag).classes("agk-places"):
        for place in widget.places:
            with ui.element("li"):
                ui.label(place.label).classes("agk-place-name")
                if place.text:
                    ui.label(place.text).classes("agk-text agk-small")
                if media.map_tiles is None:
                    ui.label(place.coordinates).classes("agk-small")


_FREE_NAMES = """(() => {
    const chart = getElement(%d);
    const show = () => {
        const shown = [];
        for (const name of chart.$el.querySelectorAll(".leaflet-tooltip")) {
            const box = name.getBoundingClientRect();
            const isCovered = shown.some((other) =>
                box.left < other.right && other.left < box.right &&
                box.top < other.bottom && other.top < box.bottom);
            name.style.visibility = isCovered ? "hidden" : "";
            if (!isCovered) shown.push(box);
        }
    };
    chart.map.on("zoomend", show);
    show();
})()"""
"""Hides a name that would cover one before it. The list below the map has all names."""


def _draw_leaflet(widget: models.Map, drawing: Drawing) -> None:
    """Draw the map with the images of the server that the application named."""
    media = drawing.media
    points = [[place.latitude, place.longitude] for place in widget.places]
    middle = (
        (min(p[0] for p in points) + max(p[0] for p in points)) / 2,
        (min(p[1] for p in points) + max(p[1] for p in points)) / 2,
    )
    # The wheel scrolls the chat, and the buttons and the keys + and - change the size
    options = {"scrollWheelZoom": False, "attributionControl": bool(media.map_credit)}
    chart = ui.leaflet(center=middle, zoom=9, options=options).classes("agk-map")
    chart.props["role"] = "application"
    chart.props["aria-label"] = drawing.labels.map
    # NiceGUI adds a server of its own, which the application did not name
    chart.clear_layers()
    credit = escape(media.map_credit)
    if media.map_credit_url is not None:
        address = escape(media.map_credit_url)
        credit = f'<a href="{address}" target="_blank" rel="noopener">{credit}</a>'
    chart.tile_layer(
        url_template=media.map_tiles or "",
        options={"attribution": credit, "maxZoom": 19, "referrerPolicy": "origin"},
    )
    if widget.route:
        look = {"color": "var(--agk-accent)", "weight": 3}
        chart.generic_layer(name="polyline", args=[points, look])
    layers = [
        chart.generic_layer(
            name="circleMarker",
            args=[
                point,
                {
                    "radius": 8,
                    "color": "#ffffff",
                    "weight": 2,
                    "fillColor": "var(--agk-accent)",
                    "fillOpacity": 1,
                },
            ],
        )
        for point in points
    ]

    def show() -> None:
        for number, (layer, place) in enumerate(
            zip(layers, widget.places, strict=True), start=1
        ):
            name = f"{number}. {place.label}" if widget.route else place.label
            # The name stands above the point, and not on it
            tip = {"permanent": True, "direction": "top", "offset": [0, -8]}
            # Leaflet reads the text as HTML
            layer.run_method("bindTooltip", escape(name), tip)
        chart.run_map_method(
            "fitBounds", points, {"padding": [40, 40], "maxZoom": 14, "animate": False}
        )
        chart.client.run_javascript(_FREE_NAMES % chart.id)

    chart.on("init", show)


DRAW: dict[type[Any], Draw] = {
    models.Image: _draw_image,
    models.Gallery: _draw_gallery,
    models.Video: _draw_video,
    models.Audio: _draw_audio,
    models.Links: _draw_links,
    models.Map: _draw_map,
}
