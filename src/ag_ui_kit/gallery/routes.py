"""The addresses of the gallery beside its own pages: the apps under `/apps/`, and the API.

`GET /api/apps` lists the apps, `POST /api/apps` takes a zip file, and `DELETE /api/apps/<name>`
removes an app. The commands `ag-ui-kit apps ...` use them.
"""

from __future__ import annotations

import json
import logging
import tempfile
from collections.abc import Mapping
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import aiohttp
from nicegui import helpers
from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ag_ui_kit.gallery.archive import MAX_ZIP, MEGABYTE
from ag_ui_kit.gallery.keeper import Keeper
from ag_ui_kit.gallery.library import App
from ag_ui_kit.gallery.proxy import AppProxy
from ag_ui_kit.gallery.spec import AppError
from ag_ui_kit.web.login import cookies_of_login, from_elsewhere, user_of_request

APPS = "/apps/"
API = "/api/apps"

_log = logging.getLogger(__name__)
# An app that does not run is opened by the page of the gallery, which shows how it starts.
# The page can be in the frame of the gallery, so it is the whole window that changes
_TO_GALLERY = """<!doctype html>
<meta charset="utf-8">
<title>{title}</title>
<script>window.top.location.replace("{address}")</script>
<p><a href="{address}" target="_top">{title}</a></p>
"""


class Routes:
    """The middleware that answers for the apps, and passes everything else on."""

    def __init__(self, app: ASGIApp, *, keeper: Keeper, proxy: AppProxy) -> None:
        """Stand in front of the pages of the gallery.

        Args:
            app: The pages.
            keeper: The apps.
            proxy: The way to them.
        """
        self._app = app
        self._keeper = keeper
        self._proxy = proxy

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Answer a request, or pass it on."""
        is_asked = scope["type"] in ("http", "websocket")
        if not is_asked or not scope["path"].startswith((APPS, API)):
            await self._app(scope, receive, send)
        elif from_elsewhere(Headers(scope=scope), scope):
            # An upload is a program that runs here, so no other site may send one, also
            # without a login
            if scope["type"] == "http":
                text = "A page of another site cannot use the gallery"
                await PlainTextResponse(text, 403)(scope, receive, send)
            else:
                await send({"type": "websocket.close", "code": 1008})
        elif scope["path"].startswith(APPS):
            await self._to_app(scope, receive, send)
        elif scope["type"] == "http":
            answer = await self._answer(Request(scope, receive))
            await answer(scope, receive, send)
        else:
            await send({"type": "websocket.close", "code": 1008})

    async def _to_app(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass a request on to its app."""
        name, slash, _ = scope["path"].removeprefix(APPS).partition("/")
        app, port = self._keeper.apps.get(name), self._keeper.port_of(name)
        is_page = scope["type"] == "http"
        if port is None or not slash:
            if not is_page:
                await send({"type": "websocket.close", "code": 1013})
                return
            await _instead(app, Request(scope))(scope, receive, send)
            return
        started = False

        async def note(message: Message) -> None:
            nonlocal started
            started = True
            await send(message)

        try:
            with self._keeper.used(name):
                await self._proxy.pass_on(
                    port,
                    f"{APPS}{name}",
                    scope,
                    receive,
                    note,
                    own_cookies=cookies_of_login(scope),
                    user=user_of_request(scope),
                )
        except aiohttp.ClientError as error:
            _log.info("%s does not answer: %s", name, error)
            if started:
                # The browser sees that the answer is not whole
                raise
            if is_page:
                text = "The app does not answer"
                await PlainTextResponse(text, 502)(scope, receive, send)
            else:
                await send({"type": "websocket.close", "code": 1013})

    async def _answer(self, request: Request) -> Response:
        """Answer a call of the API."""
        rest = request.url.path.removeprefix(API).strip("/")
        try:
            match (request.method, unquote(rest)):
                case ("GET", ""):
                    apps = self._keeper.apps.values()
                    return JSONResponse({"apps": [self._describe(app) for app in apps]})
                case ("GET", name):
                    return JSONResponse(self._describe(self._keeper.find(name)))
                case ("POST", ""):
                    return JSONResponse(self._describe(await self._take(request)), 202)
                case ("DELETE", name) if name:
                    await self._keeper.delete(name)
                    return Response(status_code=204)
        except AppError as error:
            return JSONResponse({"error": str(error)}, 400)
        return JSONResponse({"error": "there is no such address"}, 404)

    async def _take(self, request: Request) -> App:
        """Write the body into a file, and add it as an app."""
        with tempfile.TemporaryDirectory(prefix="ag-ui-kit-") as place:
            file = Path(place) / "app.zip"
            size = 0
            with file.open("wb") as target:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > MAX_ZIP:
                        limit = MAX_ZIP // MEGABYTE
                        raise AppError(f"the zip file is larger than {limit} MB")
                    target.write(chunk)
            return await self._keeper.add(file)

    def _describe(self, app: App) -> Mapping[str, Any]:
        """Write an app as JSON."""
        return {
            "name": app.name,
            "title": app.spec.title,
            "description": app.spec.description,
            "model": app.spec.model,
            "group": "examples" if app.is_example else "custom",
            "uploaded": app.uploaded.isoformat() if app.uploaded else None,
            "status": app.status,
            "reason": self._keeper.hint(app),
            "log": app.lines,
        }


def _instead(app: App | None, request: Request) -> Response:
    """Answer for an app that does not run."""
    if app is None:
        return PlainTextResponse("There is no such app", 404)
    if "text/html" not in request.headers.get("accept", ""):
        return PlainTextResponse("The app does not run", 503)
    address = f"{helpers.get_forwarded_prefix(request)}/open/{app.name}"
    page = _TO_GALLERY.format(
        title=escape(app.spec.title), address=escape(json.dumps(address)[1:-1])
    )
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})
