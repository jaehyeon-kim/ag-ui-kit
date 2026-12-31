"""The login of `ag-ui-kit serve`, and the address that says whether the server runs.

Both stand in front of the whole NiceGUI app, so without the login a browser gets neither a page
nor a script nor a websocket. A page keeps the name of its user from the request it was
loaded with.
"""

from __future__ import annotations

import asyncio
import base64
import hmac
import ipaddress
import mimetypes
import secrets
import time
from collections.abc import Callable, Mapping
from html import escape
from pathlib import Path
from string import Template
from typing import Any
from urllib.parse import parse_qs, urlsplit

from nicegui import ui
from starlette.datastructures import Headers
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ag_ui_kit.web.brand import file_of
from ag_ui_kit.web.mode import chosen_mode
from ag_ui_kit.web.theme import Theme

HEALTH = "/health"
"""The address that answers without a login. It says only that the server runs."""
LIFETIME = 7 * 24 * 60 * 60
"""Seconds until a user has to log in again."""
WRONG_LOGIN_WAIT = 0.5
"""Seconds before a wrong login is answered, which slows down a program that guesses."""
WRONG_LOGIN_WINDOW = 60
"""Seconds that a wrong password counts in the limits below."""
MAX_WRONG_FROM_ONE = 10
"""Wrong passwords from one address, or from one browser that its user has logged in with."""
MAX_WRONG_FOR_NAME = 20
"""Wrong passwords for one name from all addresses. Above it, each address has one try, so a
stranger can hardly guess on, and a user with the right password still gets in."""
MAX_WRONG = 100
"""The same for all names together."""

_SCOPE = "ag_ui_kit.login"
_MAX_FORM = 4096
_FORM = "application/x-www-form-urlencoded"
_PAGE = Template(Path(__file__).with_name("login.html").read_text(encoding="utf-8"))
# The page has no script, and sends its form to no other server
_POLICY = (
    "default-src 'none'; style-src 'unsafe-inline'; img-src data: http: https:; "
    "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
)


class Login:
    """One browser that has logged in, until it logs out or its time is over."""

    def __init__(self, user: str, *, can_leave: bool = True) -> None:
        """Start the login of a user.

        Args:
            user: The name.
            can_leave: Whether the chat can end the login. It cannot end that of a proxy.
        """
        self.user = user
        self.can_leave = can_leave
        self.ends_at = time.monotonic() + LIFETIME
        self.is_left = False
        self.ended = asyncio.Event()

    @property
    def is_valid(self) -> bool:
        """Whether the browser may still see something."""
        return not self.is_left and time.monotonic() < self.ends_at


class Gate:
    """The middleware that lets only a browser with a login through."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        passwords: Mapping[str, str],
        page: str,
        accepts: Callable[[str], bool] | None = None,
        for_programs: str | None = None,
        with_forms: tuple[str, ...] = (),
    ) -> None:
        """Stand in front of an app.

        Args:
            app: The app.
            passwords: The password of each user. Without any, everybody passes.
            page: The login page, from `draw_page`, with a place for the error.
            accepts: Tells whether a chat without passwords answers to a host name. Without
                it, the chat answers to every name.
            for_programs: The start of the paths at which a program can send the name and
                the password with each request, as `Authorization: Basic`. No other path
                takes them.
            with_forms: The starts of the paths whose forms belong to the app. A form of a
                user who has logged in goes there, and every other one is a login.
        """
        self._app = app
        self._passwords = passwords
        self._page = page
        self._accepts = accepts
        self._for_programs = for_programs
        self._with_forms = with_forms
        self._logins: dict[str, Login] = {}
        # When, from where and for which name a wrong password came
        self._wrong: list[tuple[float, str, str]] = []
        self._key = secrets.token_bytes(32)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Answer a request, or pass it on with the login that it belongs to."""
        if scope["type"] not in ("http", "websocket"):
            await self._app(scope, receive, send)
            return
        is_page = scope["type"] == "http"
        if is_page and scope["path"] == HEALTH:
            await JSONResponse({"status": "ok"})(scope, receive, send)
            return
        headers = Headers(scope=scope)
        if not self._passwords:
            if self._accepts is None or self._accepts(_host_name(headers)):
                await self._app(scope, receive, send)
            elif is_page:
                # Another site can let its name lead to this computer, and read the chat
                await PlainTextResponse(_WRONG_HOST, 403)(scope, receive, send)
            else:
                await send({"type": "websocket.close", "code": 1008})
            return
        login = self._logins.get(_cookies(headers).get(_cookie_name(headers), ""))
        is_for_programs = self._for_programs and scope["path"].startswith(
            self._for_programs
        )
        if is_page and is_for_programs and (given := _read_basic(headers)):
            user, password = given
            source = self._source(scope, headers, user)
            is_right = self._may_try(source, user) and await self._is_right(
                source, user, password
            )
            login = Login(user, can_leave=False) if is_right else None
        is_inside = login is not None and login.is_valid
        is_of_app = is_inside and scope["path"].startswith(self._with_forms)
        if is_page and _is_form(scope, headers) and not is_of_app:
            answer = await self._log_in(scope, headers, receive)
            await answer(scope, receive, send)
        elif (
            login is not None and login.is_valid and not from_elsewhere(headers, scope)
        ):
            await pass_on(self._app, login, scope, receive, send)
        elif is_page:
            await self._refuse(headers)(scope, receive, send)
        else:
            # Before it is accepted, so the browser sees the status 403
            await send({"type": "websocket.close", "code": 1008})

    async def _log_in(
        self, scope: Scope, headers: Headers, receive: Receive
    ) -> Response:
        """Check the form of the login page."""
        if from_elsewhere(headers, scope):
            return PlainTextResponse("A page of another site cannot log in", 403)
        user, password = await _read_form(receive)
        source = self._source(scope, headers, user)
        if not self._may_try(source, user):
            text = "Too many wrong passwords. Try again in a minute."
            return self._ask(headers, text, 429)
        if not await self._is_right(source, user, password):
            return self._ask(headers, "The user name or the password is wrong.")
        self._logins = {key: one for key, one in self._logins.items() if one.is_valid}
        key = secrets.token_urlsafe(32)
        self._logins[key] = Login(user)
        # The same address without its query. It holds behind a path of a proxy too
        answer = Response(status_code=303, headers={"Location": "?"})
        name = _cookie_name(headers)
        for cookie, value in ((name, key), (f"{name}_known", self._sign(user))):
            answer.set_cookie(
                cookie,
                value,
                max_age=LIFETIME,
                httponly=True,
                samesite="lax",
                secure=scope["scheme"] == "https",
            )
        return answer

    async def _is_right(self, source: str, user: str, password: str) -> bool:
        """Compare a password, and note a wrong one."""
        # Every comparison takes the same time, also for a name that nobody has
        expected = self._passwords.get(user, "")
        if secrets.compare_digest(password.encode(), expected.encode()) and expected:
            return True
        self._wrong.append((time.monotonic(), source, user))
        await asyncio.sleep(WRONG_LOGIN_WAIT)
        return False

    def _may_try(self, source: str, user: str) -> bool:
        """Tell whether a password is looked at, or too many before it were wrong."""
        start = time.monotonic() - WRONG_LOGIN_WINDOW
        self._wrong = [one for one in self._wrong if one[0] > start]
        own = sum(one[1] == source for one in self._wrong)
        for_name = sum(one[2] == user for one in self._wrong)
        is_guessed = for_name >= MAX_WRONG_FOR_NAME or len(self._wrong) >= MAX_WRONG
        # A browser that its user has logged in with before is no stranger
        if is_guessed and not source.startswith(_KNOWN):
            return own == 0
        return own < MAX_WRONG_FROM_ONE

    def _source(self, scope: Scope, headers: Headers, user: str) -> str:
        """Name where a login comes from: a browser that the user knows, or an address."""
        mark = _cookies(headers).get(f"{_cookie_name(headers)}_known", "")
        if hmac.compare_digest(mark.encode(), self._sign(user).encode()):
            return _KNOWN + user
        address = str((scope.get("client") or [""])[0])
        try:
            found = ipaddress.ip_address(address)
        except ValueError:
            return address
        if isinstance(found, ipaddress.IPv6Address):
            if found.ipv4_mapped is not None:
                return str(found.ipv4_mapped)
            # One computer has all addresses that begin with the same 64 bits
            return found.packed[:8].hex()
        return address

    def _sign(self, user: str) -> str:
        """Return the mark of a browser that a user has logged in with."""
        return hmac.new(self._key, user.encode(), "sha256").hexdigest()

    def _refuse(self, headers: Headers) -> Response:
        """Ask a person to log in, and tell a program that it has to."""
        if "text/html" in headers.get("accept", ""):
            return self._ask(headers)
        return PlainTextResponse("Log in first", 401, {"Cache-Control": "no-store"})

    def _ask(self, headers: Headers, error: str = "", status: int = 401) -> Response:
        """Show the login page, in the mode that the user has chosen in the chat."""
        line = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
        page = self._page.replace(_ERROR, line)
        if mode := chosen_mode(_cookies(headers)):
            page = page.replace("<html ", f'<html data-mode="{mode}" ', 1)
        return HTMLResponse(
            page,
            # NiceGUI loads an open page again when it finds this status
            status_code=status,
            headers={
                "Content-Security-Policy": _POLICY,
                "Cache-Control": "no-store",
                "Referrer-Policy": "same-origin",
                "X-Content-Type-Options": "nosniff",
            },
        )


_ERROR = "<!-- error -->"
_KNOWN = "known:"
_WRONG_HOST = "This chat has no login, so it answers only on this computer, as localhost or 127.0.0.1"


def draw_page(title: str, theme: Theme, logo: str | None) -> str:
    """Write the login page in the colours of the chat.

    Args:
        title: The title of the chat.
        theme: The colours of the chat.
        logo: The address or the file of the logo, which `Brand` has checked.

    Returns:
        The page, without an error.
    """
    light, dark = (
        "".join(f"--{role}: {color}; " for role, color in theme.colors(mode).items())
        for mode in ("light", "dark")
    )
    if theme.mode == "system":
        colors = (
            f":root {{ {light}color-scheme: light; }}\n"
            "      @media (prefers-color-scheme: dark) "
            f"{{ :root {{ {dark}color-scheme: dark; }} }}\n"
            f'      :root[data-mode="light"] {{ {light}color-scheme: light; }}\n'
            f'      :root[data-mode="dark"] {{ {dark}color-scheme: dark; }}'
        )
    else:
        chosen = light if theme.mode == "light" else dark
        colors = f":root {{ {chosen}color-scheme: {theme.mode}; }}"
    picture = f'<img src="{escape(_picture(logo))}" alt="">' if logo else ""
    return _PAGE.substitute(title=escape(title), colors=colors, logo=picture)


async def pass_on(
    app: ASGIApp, login: Login, scope: Scope, receive: Receive, send: Send
) -> None:
    """Pass a request on with its login. A websocket closes when the login ends.

    Args:
        app: The app behind the gate.
        login: The login that the request belongs to.
        scope: The request, which keeps the login for `user_of_page`.
        receive: Gives the messages of the browser.
        send: Takes the messages for the browser.
    """
    scope[_SCOPE] = login
    if scope["type"] == "websocket":
        receive = _until_the_end(login, receive, send)
    await app(scope, receive, send)


def user_of_page() -> str | None:
    """Return the user that the current page was loaded by, or None without a login."""
    login = _login_of_page()
    return login.user if login is not None else None


def user_of_request(scope: Scope) -> str | None:
    """Return the user that a request belongs to, or None without a login.

    Args:
        scope: The request, which has passed the gate.
    """
    login = scope.get(_SCOPE)
    return login.user if isinstance(login, Login) else None


def cookies_of_login(scope: Scope) -> tuple[str, str]:
    """Return the names of the cookies that hold the login of a browser.

    Args:
        scope: The request.
    """
    name = _cookie_name(Headers(scope=scope))
    return name, f"{name}_known"


def name_to_log_out() -> str | None:
    """Return the user of the current page if the chat can end their login, or None."""
    login = _login_of_page()
    return login.user if login is not None and login.can_leave else None


def log_out() -> None:
    """End the login of the current page, in every tab of its browser."""
    login = _login_of_page()
    if login is None:
        return
    login.is_left = True
    ui.navigate.reload()
    # The other tabs hold a connection. This one needs its own for the line above
    asyncio.get_running_loop().call_later(1, login.ended.set)


def _login_of_page() -> Login | None:
    """Find the login that the gate gave to the request of the current page."""
    request = ui.context.client.request
    found = request.scope.get(_SCOPE) if request is not None else None
    return found if isinstance(found, Login) else None


def _picture(logo: str) -> str:
    """Return an address that shows a logo without a login. A file goes into the page."""
    if logo.startswith(("http://", "https://", "data:")):
        return logo
    kind = mimetypes.guess_type(logo)[0] or "image/png"
    data = base64.b64encode(file_of(logo).read_bytes()).decode()
    return f"data:{kind};base64,{data}"


def _is_form(scope: Scope, headers: Headers) -> bool:
    """Tell whether a request is the form of the login page."""
    return scope["method"] == "POST" and headers.get("content-type", "").startswith(
        _FORM
    )


async def _read_form(receive: Receive) -> tuple[str, str]:
    """Read the name and the password, or two empty texts from a form that is too long."""
    body = b""
    while True:
        message = await receive()
        body += message.get("body", b"")
        if len(body) > _MAX_FORM or message["type"] == "http.disconnect":
            return "", ""
        if not message.get("more_body"):
            break
    try:
        fields = parse_qs(body.decode(), max_num_fields=10)
    except ValueError:
        return "", ""
    return fields.get("user", [""])[0], fields.get("password", [""])[0]


def _read_basic(headers: Headers) -> tuple[str, str] | None:
    """Read the name and the password that a program sends with a request."""
    kind, _, value = headers.get("authorization", "").partition(" ")
    if kind.lower() != "basic":
        return None
    try:
        user, _, password = base64.b64decode(value).decode().partition(":")
    except ValueError:
        return None
    return user, password


def _cookies(headers: Headers) -> dict[str, str]:
    """Read the cookies of a request.

    `SimpleCookie` stops at a cookie that breaks its rules, which another program on the
    same computer may have set, and the login after it would be lost.
    """
    pairs = (pair.partition("=") for pair in headers.get("cookie", "").split(";"))
    return {name.strip(): value.strip() for name, _, value in pairs}


def _host_name(headers: Headers) -> str:
    """Return the name that the browser found this server by, without the port."""
    try:
        return urlsplit(f"//{headers.get('host', '')}").hostname or ""
    except ValueError:
        return ""


def _cookie_name(headers: Headers) -> str:
    """Name the cookie by the port, because a browser shares cookies between the ports of a
    computer, and two chats would log each other out."""
    try:
        port = urlsplit(f"//{headers.get('host', '')}").port
    except ValueError:
        port = None
    return f"ag_ui_kit_{port or 'login'}"


def from_elsewhere(headers: Headers, scope: Scope) -> bool:
    """Tell whether a page of another site sends a change or opens a websocket.

    A program that is no browser sends neither of the two headers that tell it.

    Args:
        headers: The headers of the request.
        scope: The request.

    Returns:
        Whether the request comes from a page of another site.
    """
    if scope["type"] == "http" and scope["method"] in ("GET", "HEAD"):
        return False
    site = headers.get("sec-fetch-site")
    if site is not None:
        return site not in ("same-origin", "none")
    origin = headers.get("origin")
    if origin is None:
        return False
    try:
        return urlsplit(origin).netloc != headers.get("host")
    except ValueError:
        # No browser writes an address that cannot be read
        return True


def _until_the_end(login: Login, receive: Receive, send: Send) -> Receive:
    """Close a websocket when its login ends, by a log out or by its time."""

    async def hear() -> Message:
        # Looked at for each message too, so a page that sends all the time ends as well
        left = login.ends_at - time.monotonic()
        if left > 0 and not login.ended.is_set():
            hearing: asyncio.Future[Any] = asyncio.ensure_future(receive())
            ending: asyncio.Future[Any] = asyncio.ensure_future(login.ended.wait())
            try:
                await asyncio.wait(
                    {hearing, ending},
                    timeout=left,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if hearing.done():
                    message: Message = hearing.result()
                    return message
            finally:
                hearing.cancel()
                ending.cancel()
        await send({"type": "websocket.close", "code": 1008})
        return {"type": "websocket.disconnect", "code": 1008}

    return hear
