"""The header that keeps the address of the chat from the servers of its media."""

from __future__ import annotations

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class ReferrerPolicy:
    """The middleware that adds `Referrer-Policy` to each page of `web.run`.

    HTML has a setting for a picture, and none for a video or a sound. Without the header, the
    browser would tell their servers where the chat runs.
    """

    def __init__(self, app: ASGIApp) -> None:
        """Wrap the application.

        Args:
            app: What answers the requests.
        """
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass a request on, and add the header to its answer.

        Args:
            scope: What the server knows about the request.
            receive: Gives the parts of the request.
            send: Takes the parts of the answer.
        """

        async def add(message: Message) -> None:
            if message["type"] == "http.response.start":
                # A page of the agent has a stricter one, which stays
                MutableHeaders(scope=message).setdefault(
                    "Referrer-Policy", "same-origin"
                )
            await send(message)

        await self._app(scope, receive, add if scope["type"] == "http" else send)
