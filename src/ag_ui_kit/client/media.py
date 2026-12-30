"""From which servers a chat may load pictures and maps."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True, kw_only=True)
class Media:
    """The servers that a chat loads pictures of a terminal and the images of a map from.

    Example:
        ```python
        media = Media(
            picture_hosts=["images.example.com"],
            map_tiles="https://tiles.example.com/{z}/{x}/{y}.png",
            map_credit="Example Maps",
        )
        web.run("http://127.0.0.1:8000/", media=media)
        ```
    """

    picture_hosts: Sequence[str] = ()
    """The servers whose pictures the terminal draws, such as `images.example.com`. Of another
    picture it shows the description and the address. A browser loads each picture of a card
    itself."""
    map_tiles: str | None = None
    """The address of the images of a map, with `{z}`, `{x}` and `{y}`. The server sees which
    part of the world a user looks at. Without it, a `Map` is a list of its places."""
    map_credit: str = ""
    """Whom the map shows as its source, as most servers ask for."""
    map_credit_url: str | None = None
    """The page that the source leads to."""

    def __post_init__(self) -> None:
        """Check the servers.

        Raises:
            ValueError: A server is written as an address, or an address is none.
        """
        check_hosts(self.picture_hosts)
        if self.map_tiles is not None and not (
            _is_web(self.map_tiles)
            and all(part in self.map_tiles for part in ("{z}", "{x}", "{y}"))
        ):
            raise ValueError(
                f"map_tiles is {self.map_tiles!r}. Write an address such as "
                "https://tiles.example.com/{z}/{x}/{y}.png"
            )
        if self.map_credit_url is not None and not _is_web(self.map_credit_url):
            raise ValueError(
                f"map_credit_url is {self.map_credit_url!r}. Write an address such as "
                "https://example.com/copyright"
            )


def check_hosts(hosts: Sequence[str]) -> None:
    """Check the names of servers from which pictures may come.

    Args:
        hosts: The names.

    Raises:
        ValueError: One is an address and not the name of a server.
    """
    if isinstance(hosts, str):
        raise ValueError('`picture_hosts` takes a list, such as ["example.com"]')  # noqa: TRY004
    for host in hosts:
        if not host or "/" in host or ":" in host:
            raise ValueError(
                f"{host!r} is not the name of a server. Write it as example.com"
            )


def _is_web(address: str) -> bool:
    """Tell whether a text is an address on the web."""
    parts = urlsplit(address)
    return parts.scheme in ("http", "https") and bool(parts.hostname)
