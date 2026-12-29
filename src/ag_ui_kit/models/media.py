"""The widgets that show pictures, play media, and lead to other places."""

from __future__ import annotations

import re
from typing import Any, ClassVar, Literal

from pydantic import Field as PydanticField
from pydantic import field_validator

from ag_ui_kit.models.base import Model, Number, WebAddress

_IMAGE_URL = re.compile(
    r"(https?://|data:image/(png|jpeg|gif|webp);base64,)\S+", re.IGNORECASE
)


class Picture(Model):
    """The fields of a picture, alone or in a `Gallery`."""

    url: str = PydanticField(
        description="Address that starts with https:// or http://, or a data:image/ address "
        "with a PNG, JPEG, GIF or WebP picture in base64"
    )
    alt: str = PydanticField(
        description="What the picture shows, for a channel or a reader that cannot see it"
    )
    caption: str | None = PydanticField(
        default=None, description="A line below the picture"
    )

    @field_validator("url")
    @classmethod
    def _url_is_an_image_address(cls, url: str) -> str:
        """Refuse other kinds of address, because an agent could name a script or a local file."""
        if not _IMAGE_URL.fullmatch(url):
            raise ValueError(
                "expected an address that starts with https://, http:// or "
                "data:image/(png, jpeg, gif or webp);base64,"
            )
        return url


class Image(Picture):
    """A picture from the web, or one held in the card itself."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "image",
        "url": "https://example.com/orders/1042.png",
        "alt": "Photo of the damaged parcel",
        "caption": "Parcel of order 1042",
    }

    type: Literal["image"] = "image"


class Gallery(Model):
    """Several pictures in a row, each of which opens large."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "gallery",
        "images": [
            {
                "url": "https://example.com/orders/1042-front.png",
                "alt": "Front of the parcel",
                "caption": "Front",
            },
            {
                "url": "https://example.com/orders/1042-side.png",
                "alt": "Side of the parcel with a hole",
            },
        ],
    }

    type: Literal["gallery"] = "gallery"
    images: list[Picture] = PydanticField(
        min_length=1, description="The pictures, in order"
    )


class Video(Model):
    """A video from the web, which loads when the user starts it."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "video",
        "url": "https://example.com/orders/packing.mp4",
        "title": "How to pack a fragile order",
    }

    type: Literal["video"] = "video"
    url: WebAddress = PydanticField(
        description="Address of the file that starts with https:// or http://"
    )
    title: str = PydanticField(description="What the video shows, above it")


class Audio(Model):
    """A sound from the web, which loads when the user starts it."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "audio",
        "url": "https://example.com/orders/1042-call.mp3",
        "title": "Call of the customer",
    }

    type: Literal["audio"] = "audio"
    url: WebAddress = PydanticField(
        description="Address of the file that starts with https:// or http://"
    )
    title: str = PydanticField(description="What the sound is, above it")


class Link(Model):
    """One entry of a `Links` widget."""

    title: str = PydanticField(description="Text of the link")
    url: WebAddress = PydanticField(
        description="Address that starts with https:// or http://"
    )
    text: str | None = PydanticField(
        default=None, description="A smaller line below, such as a quotation"
    )
    source: str | None = PydanticField(
        default=None, description="Who wrote the page, such as the name of a site"
    )


class Links(Model):
    """Links to pages, such as the sources of an answer."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "links",
        "items": [
            {
                "title": "Returns of damaged parcels",
                "url": "https://example.com/returns",
                "source": "Shop handbook",
            },
            {"title": "Track order 1042", "url": "https://example.com/track/1042"},
        ],
        "numbered": True,
    }

    type: Literal["links"] = "links"
    items: list[Link] = PydanticField(min_length=1, description="The links, in order")
    numbered: bool = PydanticField(
        default=False,
        description="Whether each link has its number, as the sources of an answer do",
    )


class Place(Model):
    """One place of a `Map`."""

    label: str = PydanticField(description="Name of the place")
    latitude: Number = PydanticField(
        ge=-90, le=90, description="Degrees to the north, below zero to the south"
    )
    longitude: Number = PydanticField(
        ge=-180, le=180, description="Degrees to the east, below zero to the west"
    )
    text: str | None = PydanticField(
        default=None, description="A smaller line, such as the address"
    )

    @property
    def coordinates(self) -> str:
        """Both numbers as a map writes them, such as `53.55, 9.99`."""
        return f"{self.latitude:g}, {self.longitude:g}"


class Map(Model):
    """Places on a map, or as a list where the application names no server for maps."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "map",
        "places": [
            {"label": "Warehouse North", "latitude": 53.55, "longitude": 9.99},
            {
                "label": "Ann Lee",
                "latitude": 53.08,
                "longitude": 8.8,
                "text": "Stop 2, about 14:30",
            },
        ],
        "route": True,
    }

    type: Literal["map"] = "map"
    places: list[Place] = PydanticField(min_length=1, description="The places")
    route: bool = PydanticField(
        default=False,
        description="Whether a line joins the places in their order, which are then "
        "numbered",
    )
