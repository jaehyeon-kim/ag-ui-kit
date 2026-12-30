"""Passes requests and websockets on to an app, which has a path of the gallery.

An app runs as a server of its own at `/`, on a port that only this computer reaches. The
header `X-Forwarded-Prefix` tells it the path, and NiceGUI writes its addresses with it.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Collection
from urllib.parse import quote

import aiohttp
from nicegui import helpers
from starlette.datastructures import Headers
from starlette.requests import HTTPConnection
from starlette.types import Receive, Scope, Send
from yarl import URL

# They belong to one connection, and not to the message (RFC 9110, section 7.6.1)
_OF_CONNECTION = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "proxy-connection",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
}
_CHUNK = 64 * 1024
_CONNECT_SECONDS = 10
_HANDSHAKE_SECONDS = 30


class AppProxy:
    """The way from the gallery to its apps."""

    def __init__(self) -> None:
        """Start without a connection, which needs a running event loop."""
        self._session: aiohttp.ClientSession | None = None

    async def close(self) -> None:
        """Close every connection to an app."""
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def pass_on(
        self,
        port: int,
        prefix: str,
        scope: Scope,
        receive: Receive,
        send: Send,
        *,
        own_cookies: Collection[str] = (),
        user: str | None = None,
    ) -> None:
        """Pass a request or a websocket on, and its answer back.

        Args:
            port: The port of the app on this computer.
            prefix: The path of the app in the gallery, such as `/apps/support-desk`.
            scope: The request, whose path starts with the prefix.
            receive: Gives the messages of the browser.
            send: Takes the messages for the browser.
            own_cookies: The names of the cookies of the gallery. No app gets them, because
                an app is code of somebody else, and one of them is the login.
            user: The name of the user who has logged in, for `X-Forwarded-User`.

        Raises:
            aiohttp.ClientError: The app does not answer, or the path is not one of the
                app.
        """
        if self._session is None:
            self._session = aiohttp.ClientSession(
                auto_decompress=False,
                cookie_jar=aiohttp.DummyCookieJar(),
                connector=aiohttp.TCPConnector(limit=0),
                timeout=aiohttp.ClientTimeout(
                    total=None, sock_connect=_CONNECT_SECONDS
                ),
                skip_auto_headers=("Accept", "Accept-Encoding", "User-Agent"),
            )
        path = (scope.get("raw_path") or scope["path"].encode()).decode("latin-1")
        # The path was compared after it was decoded. As it was sent, a slash can be %2F
        if not path.startswith(f"{prefix}/"):
            raise aiohttp.InvalidURL(path)
        kind = "ws" if scope["type"] == "websocket" else "http"
        # Never from one text, in which a part of the path could name another computer
        address = URL.build(
            scheme=kind,
            host="127.0.0.1",
            port=port,
            path=path.removeprefix(prefix),
            query_string=scope["query_string"].decode("latin-1"),
            encoded=True,
        )
        # The gallery can stand behind a path of a proxy itself
        prefix = helpers.get_forwarded_prefix(HTTPConnection(scope)) + prefix  # type: ignore[arg-type]
        headers = _headers_for_app(scope, prefix, own_cookies, user)
        if kind == "ws":
            await _pass_websocket(self._session, address, headers, scope, receive, send)
        else:
            await _pass_request(
                self._session, address, headers, prefix, scope, receive, send
            )


def _headers_for_app(
    scope: Scope, prefix: str, own_cookies: Collection[str], user: str | None
) -> list[tuple[str, str]]:
    """Return the headers that the app gets, with those that tell where it stands."""
    found = Headers(scope=scope)
    dropped = _dropped(found.get("connection", ""))
    kept = [
        (name, value)
        for name, value in found.items()
        if name not in dropped
        and name != "cookie"
        and not name.startswith(("sec-websocket-", "x-forwarded-"))
    ]
    cookies = [
        pair.strip()
        for line in found.getlist("cookie")
        for pair in line.split(";")
        if pair.partition("=")[0].strip() not in own_cookies
    ]
    if any(cookies):
        kept.append(("cookie", "; ".join(cookies)))
    is_safe = scope["scheme"] in ("https", "wss")
    kept += [
        ("x-forwarded-prefix", prefix),
        ("x-forwarded-proto", "https" if is_safe else "http"),
    ]
    if scope.get("client"):
        kept.append(("x-forwarded-for", str(scope["client"][0])))
    if user is not None:
        # Uvicorn reads a header as Latin-1, and a name can have other letters
        kept.append(("x-forwarded-user", quote(user, safe=" @")))
    return kept


async def _pass_request(  # noqa: C901
    session: aiohttp.ClientSession,
    address: URL,
    headers: list[tuple[str, str]],
    prefix: str,
    scope: Scope,
    receive: Receive,
    send: Send,
) -> None:
    """Pass one request on, and end it in the app when the browser leaves."""
    read = asyncio.Event()
    started = False

    async def body() -> AsyncIterator[bytes]:
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                raise ConnectionResetError("the browser has left")
            if chunk := message.get("body"):
                yield chunk
            if not message.get("more_body"):
                read.set()
                return

    async def answer() -> None:
        nonlocal started
        async with session.request(
            scope["method"],
            address,
            headers=headers,
            data=body() if has_body else None,
            allow_redirects=False,
        ) as response:
            dropped = _dropped(response.headers.get("connection", ""))
            started = True
            await send(
                {
                    "type": "http.response.start",
                    "status": response.status,
                    "headers": [
                        (name, _own_path(value, prefix))
                        if name.lower() == b"set-cookie"
                        else (name, value)
                        for name, value in response.raw_headers
                        if name.decode("latin-1").lower() not in dropped
                    ],
                }
            )
            async for chunk in response.content.iter_chunked(_CHUNK):
                await send(
                    {"type": "http.response.body", "body": chunk, "more_body": True}
                )
            await send({"type": "http.response.body", "body": b""})

    async def left() -> None:
        # Only one of the two may read the messages of the browser at a time
        await read.wait()
        while (await receive())["type"] != "http.disconnect":
            pass
        if not started:
            # Nobody reads it, but the middleware of NiceGUI reports a request without an
            # answer as an error. 499 is the number that nginx writes for this case
            await send({"type": "http.response.start", "status": 499, "headers": []})
            await send({"type": "http.response.body", "body": b""})

    names = Headers(scope=scope)
    has_body = "content-length" in names or "transfer-encoding" in names
    if not has_body:
        read.set()
    await _first_of(answer(), left())


async def _pass_websocket(
    session: aiohttp.ClientSession,
    address: URL,
    headers: list[tuple[str, str]],
    scope: Scope,
    receive: Receive,
    send: Send,
) -> None:
    """Pass the messages of a websocket on in both directions, until one side closes it."""
    try:
        # Without a limit, an app that hangs would count as used for ever
        async with asyncio.timeout(_HANDSHAKE_SECONDS):
            opened = await session.ws_connect(
                address,
                headers=headers,
                protocols=scope.get("subprotocols") or (),
                max_msg_size=0,
                autoping=True,
            )
    except (aiohttp.WSServerHandshakeError, TimeoutError):
        # Before it is accepted, so the browser sees the status 403 as from the app
        await receive()
        await send({"type": "websocket.close", "code": 1008})
        return
    async with opened as app:
        await receive()
        await send({"type": "websocket.accept", "subprotocol": app.protocol})

        async def to_app() -> None:
            while True:
                message = await receive()
                if message["type"] == "websocket.disconnect":
                    await app.close()
                    return
                if (text := message.get("text")) is not None:
                    await app.send_str(text)
                else:
                    await app.send_bytes(message["bytes"])

        async def to_browser() -> None:
            async for message in app:
                if message.type is aiohttp.WSMsgType.TEXT:
                    await send({"type": "websocket.send", "text": message.data})
                elif message.type is aiohttp.WSMsgType.BINARY:
                    await send({"type": "websocket.send", "bytes": message.data})
            # 1006 stands for a connection that broke, and no program may send it
            code = app.close_code
            await send(
                {
                    "type": "websocket.close",
                    "code": code if code and code != 1006 else 1011,
                }
            )

        await _first_of(to_app(), to_browser())


async def _first_of(*works: object) -> None:
    """Run the works until one of them ends, stop the others, and raise what it raised."""
    tasks = [asyncio.ensure_future(work) for work in works]  # type: ignore[call-overload]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    for task in done:
        task.result()


def _dropped(connection: str) -> set[str]:
    """Return the headers that go no further: those of a connection, and those it names."""
    named = {name.strip().lower() for name in connection.split(",")}
    return _OF_CONNECTION | named


def _own_path(cookie: bytes, prefix: str) -> bytes:
    """Keep a cookie of an app to its path, so no other app and not the gallery gets it."""
    parts = [part.strip() for part in cookie.decode("latin-1").split(";")]
    names = ("path", "domain")
    kept = [
        part
        for number, part in enumerate(parts)
        if number == 0 or part.partition("=")[0].strip().lower() not in names
    ]
    return "; ".join([*kept, f"Path={prefix}/"]).encode("latin-1")
