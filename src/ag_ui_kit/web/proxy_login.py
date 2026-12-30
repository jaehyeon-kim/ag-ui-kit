"""The login of a proxy in front of `ag-ui-kit serve`, which names the user in a header.

Everybody can send such a header. So a request is answered only when it comes straight from an
address that the operator named, and any other one gets neither a page nor a websocket. The
address is that of the connection. `X-Forwarded-For` says nothing about it, because it is a
header too.
"""

from __future__ import annotations

import ipaddress
import os

from starlette.datastructures import Headers
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from ag_ui_kit.web.login import HEALTH, Login, from_elsewhere, pass_on

ADDRESSES = "FORWARDED_ALLOW_IPS"
"""The variable with the addresses of the proxies, which Uvicorn reads too."""
_MAX_NAME = 200
_NOT_THE_PROXY = "This chat answers only to its login proxy"
_NO_USER = "The login proxy named no user"


class TrustedAddresses:
    """The addresses that a login proxy connects from."""

    def __init__(self, text: str) -> None:
        """Read the addresses.

        Args:
            text: Addresses and ranges such as `172.30.0.2` and `172.30.0.0/24`, with commas
                between them.

        Raises:
            ValueError: The text is empty, or a part is no address or stands for everybody.
        """
        self.text = text
        self._networks = []
        for part in filter(None, map(str.strip, text.split(","))):
            try:
                network = ipaddress.ip_network(part)
            except ValueError:
                raise ValueError(
                    f"{ADDRESSES} has {part!r}. Write the address of the login proxy, such "
                    "as 172.30.0.2, or a range such as 172.30.0.0/24"
                ) from None
            if network.prefixlen == 0:
                raise ValueError(
                    f"{ADDRESSES} has {part!r}, which is every address, so everybody could "
                    "claim to be any user"
                )
            self._networks.append(network)
        if not self._networks:
            raise ValueError(
                f"the variable {ADDRESSES} is not set. It names the address of the login "
                "proxy, the only one whose header the chat believes"
            )

    @classmethod
    def take(cls) -> TrustedAddresses:
        """Read the variable, and leave nothing of it for Uvicorn.

        Uvicorn would put the address in `X-Forwarded-For` in the place of that of the
        connection, before `ProxyGate` can look at it. An empty variable turns that off, and
        without one Uvicorn does it for this computer.

        Returns:
            The addresses.

        Raises:
            ValueError: The variable is not set, or a part of it is no address.
        """
        addresses = cls(os.environ.get(ADDRESSES, ""))
        os.environ[ADDRESSES] = ""
        return addresses

    def __contains__(self, address: object) -> bool:
        """Tell whether a connection comes from a proxy."""
        try:
            found = ipaddress.ip_address(str(address))
        except ValueError:
            return False
        if isinstance(found, ipaddress.IPv6Address) and found.ipv4_mapped is not None:
            # A server that listens on both kinds of address sees an IPv4 one like this
            found = found.ipv4_mapped
        return any(found in network for network in self._networks)


class ProxyGate:
    """The middleware that lets only the login proxy through, and takes the user from it."""

    def __init__(
        self, app: ASGIApp, *, user_header: str, trusted: TrustedAddresses
    ) -> None:
        """Stand in front of an app.

        Args:
            app: The app.
            user_header: The header with the name of the user.
            trusted: Where the proxy connects from.
        """
        # Reads the address and the scheme of the visitor, which only the proxy can tell
        self._app = ProxyHeadersMiddleware(app, trusted_hosts=trusted.text)  # type: ignore[arg-type]
        self._header = user_header.lower().encode("latin-1")
        self._trusted = trusted

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass a request of the proxy on with its user, and refuse every other one."""
        if scope["type"] not in ("http", "websocket"):
            await self._app(scope, receive, send)  # type: ignore[arg-type]
            return
        is_page = scope["type"] == "http"
        if is_page and scope["path"] == HEALTH:
            await JSONResponse({"status": "ok"})(scope, receive, send)
            return
        client = scope.get("client")
        user = ""
        if client is None or client[0] not in self._trusted:
            status, problem = 403, _NOT_THE_PROXY
        elif not (user := self._user_in(scope)):
            status, problem = 401, _NO_USER
        elif from_elsewhere(Headers(scope=scope), scope):
            status, problem = 403, "A page of another site cannot use this chat"
        else:
            login = Login(user, can_leave=False)
            await pass_on(self._app, login, scope, receive, send)  # type: ignore[arg-type]
            return
        if is_page:
            answer = PlainTextResponse(problem, status, {"Cache-Control": "no-store"})
            await answer(scope, receive, send)
        else:
            # Before it is accepted, so the browser sees the status 403
            await send({"type": "websocket.close", "code": 1008})

    def _user_in(self, scope: Scope) -> str:
        """Return the user that the proxy names, or an empty text."""
        values = [value for name, value in scope["headers"] if name == self._header]
        if len(values) != 1:
            # The visitor may have sent the other one
            return ""
        try:
            name: str = values[0].decode().strip()
        except UnicodeDecodeError:
            return ""
        # A colon at the start is for the names of the kit itself
        is_good = name.isprintable() and not name.startswith(":")
        return name if is_good and len(name) <= _MAX_NAME else ""
