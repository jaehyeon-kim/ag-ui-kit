"""Tests of `ag-ui-kit serve --user-header`: only the login proxy says who the user is."""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from nicegui import core
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from typer.testing import CliRunner

from ag_ui_kit import web
from ag_ui_kit.cli import app
from ag_ui_kit.web import login, proxy_login
from ag_ui_kit.web.proxy_login import ADDRESSES, ProxyGate, TrustedAddresses

AGENT = "http://127.0.0.1:9/"
HEADER = "X-Forwarded-User"
PROXY = "172.30.0.2"
PASSWORD = "a-pass-word-nobody-may-see"


@pytest.fixture(autouse=True)
def _no_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Take away the settings of the shell that runs the tests."""
    for name in list(os.environ):
        if name.startswith("AG_UI_KIT_"):
            monkeypatch.delenv(name)
    monkeypatch.delenv(ADDRESSES, raising=False)


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Keep what the command would start, and start nothing."""
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(web, "run", lambda agent, **options: calls.append(options))
    monkeypatch.setattr(
        core.app,
        "add_middleware",
        lambda kind, **given: calls.append({"kind": kind, **given}),
    )
    return calls


class _Inner:
    """The app behind the gate, which keeps whom it was opened by."""

    def __init__(self) -> None:
        self.users: list[str] = []
        self.clients: list[Any] = []

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "lifespan":
            return
        self.users.append(scope["ag_ui_kit.login"].user)
        self.clients.append((scope["scheme"], scope["client"][0]))
        if scope["type"] == "http":
            user = Request(scope).scope["ag_ui_kit.login"].user
            await PlainTextResponse(f"in: {user}")(scope, receive, send)
            return
        await receive()
        await send({"type": "websocket.accept"})
        while (await receive())["type"] != "websocket.disconnect":
            pass


def _gate(inner: _Inner, trusted: str = "172.30.0.0/24") -> ProxyGate:
    return ProxyGate(inner, user_header=HEADER, trusted=TrustedAddresses(trusted))


async def _open(
    gate: ProxyGate, kind: str, client: str | None, *headers: tuple[str, str]
) -> int:
    """Send a request or open a websocket, and return its status. 101 is an open socket."""
    sent: list[Any] = []
    coming: asyncio.Queue[Any] = asyncio.Queue()
    if kind == "websocket":
        await coming.put({"type": "websocket.connect"})
        await coming.put({"type": "websocket.disconnect", "code": 1000})
    else:
        await coming.put({"type": "http.request", "body": b""})

    async def send(message: Any) -> None:
        sent.append(message)

    scope = {
        "type": kind,
        "method": "POST" if kind == "post" else "GET",
        "scheme": "ws" if kind == "websocket" else "http",
        "path": "/_nicegui_ws/" if kind == "websocket" else "/",
        "query_string": b"",
        "client": None if client is None else (client, 5000),
        "headers": [
            (name.lower().encode(), value.encode())
            for name, value in (("host", "chat"), *headers)
        ],
    }
    scope["type"] = "websocket" if kind == "websocket" else "http"
    await asyncio.wait_for(gate(scope, coming.get, send), 2)
    if sent[0]["type"] == "websocket.close":
        assert sent == [{"type": "websocket.close", "code": 1008}]
        return 403
    return 101 if kind == "websocket" else int(sent[0]["status"])


@pytest.mark.parametrize("kind", ["get", "post", "websocket"])
async def test_only_the_proxy_sets_the_user(kind: str) -> None:
    """A page, a change and a websocket from any other address get nothing."""
    inner = _Inner()
    gate = _gate(inner)
    ann = (HEADER, "ann")
    for stranger in ("172.30.1.2", "127.0.0.1", "::1", "unix", "", None):
        assert await _open(gate, kind, stranger, ann) == 403
        # It says that it is the proxy, in the headers that a proxy sets
        lies = [("X-Forwarded-For", PROXY), ("X-Real-Ip", PROXY)]
        assert await _open(gate, kind, stranger, ann, *lies) == 403
    assert inner.users == []
    assert await _open(gate, kind, PROXY, ann) in (200, 101)
    # The address of the same proxy, for a server that listens on both kinds
    assert await _open(gate, kind, f"::ffff:{PROXY}", ann) in (200, 101)
    assert inner.users == ["ann", "ann"]


@pytest.mark.parametrize("kind", ["get", "websocket"])
@pytest.mark.parametrize(
    "headers",
    [
        [],
        [(HEADER, "")],
        [(HEADER, "  ")],
        [(HEADER, "ann"), (HEADER, "bob")],
        [("X_Forwarded_User", "ann")],
        [(HEADER, ":everybody")],
        [(HEADER, "a\tb")],
        [(HEADER, "x" * 201)],
    ],
)
async def test_a_request_without_one_user_is_refused(
    kind: str, headers: list[tuple[str, str]]
) -> None:
    """Also when the visitor and the proxy both sent the header."""
    inner = _Inner()
    assert await _open(_gate(inner), kind, PROXY, *headers) in (401, 403)
    assert inner.users == []


async def test_the_proxy_tells_the_visitor() -> None:
    """Its scheme and its address, and a name in any script."""
    inner = _Inner()
    headers = [
        (HEADER, "Zoë"),
        ("X-Forwarded-Proto", "https"),
        ("X-Forwarded-For", "203.0.113.9"),
    ]
    assert await _open(_gate(inner), "get", PROXY, *headers) == 200
    assert (inner.users, inner.clients) == (["Zoë"], [("https", "203.0.113.9")])


async def test_another_site_cannot_use_the_login_of_the_proxy() -> None:
    """The proxy knows the browser by a cookie, which the browser sends for other sites too."""
    inner = _Inner()
    gate, ann = _gate(inner), (HEADER, "ann")
    for elsewhere in (("sec-fetch-site", "cross-site"), ("origin", "http://evil")):
        for kind in ("post", "websocket"):
            assert await _open(gate, kind, PROXY, ann, elsewhere) == 403
    assert inner.users == []
    # A link on another site may open the chat
    assert await _open(gate, "get", PROXY, ann, ("sec-fetch-site", "cross-site")) == 200


async def test_the_health_needs_no_proxy() -> None:
    """Docker asks from inside the container."""
    transport = httpx.ASGITransport(_gate(_Inner()), client=("127.0.0.1", 1))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://chat"
    ) as program:
        assert (await program.get("/health")).json() == {"status": "ok"}
        refused = await program.get("/", headers={HEADER: "ann"})
        assert (refused.status_code, refused.headers["cache-control"]) == (
            403,
            "no-store",
        )


async def test_a_websocket_ends_after_the_time_of_a_login(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The browser connects again, and the proxy is asked again."""
    monkeypatch.setattr(login, "LIFETIME", 0)
    sent: list[Any] = []

    async def send(message: Any) -> None:
        sent.append(message)

    async def never() -> Any:
        await asyncio.Event().wait()

    scope = {
        "type": "websocket",
        "scheme": "ws",
        "path": "/",
        "client": (PROXY, 1),
        "headers": [(HEADER.lower().encode(), b"ann")],
    }
    await asyncio.wait_for(_gate(_Inner())(scope, never, send), 2)
    assert sent[0] == {"type": "websocket.close", "code": 1008}


@asynccontextmanager
async def _served(inner: _Inner) -> AsyncIterator[int]:
    """Serve the app with Uvicorn as NiceGUI does, and give the port."""
    gate = ProxyGate(inner, user_header=HEADER, trusted=TrustedAddresses.take())
    config = uvicorn.Config(gate, port=0, log_level="critical", lifespan="off")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    async with asyncio.timeout(5):
        while not server.started:
            await asyncio.sleep(0.01)
    try:
        yield server.servers[0].sockets[0].getsockname()[1]
    finally:
        server.should_exit = True
        await task


async def _status(port: int, *lines: str) -> int:
    """Send a request over a real connection, and return its status."""
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    head = ["GET / HTTP/1.1", "Host: chat", f"{HEADER}: ann", *lines, "", ""]
    writer.write("\r\n".join(head).encode())
    await writer.drain()
    async with asyncio.timeout(5):
        first = await reader.readline()
    writer.close()
    return int(first.split()[1])


UPGRADE = (
    "Connection: Upgrade",
    "Upgrade: websocket",
    "Sec-WebSocket-Version: 13",
    "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==",
)


async def test_a_real_connection_counts_and_not_what_it_says(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Uvicorn believes this computer by default, and would take over the address it names."""
    lie = f"X-Forwarded-For: {PROXY}"
    monkeypatch.setenv(ADDRESSES, PROXY)
    inner = _Inner()
    async with _served(inner) as port:
        assert await _status(port, lie, "Connection: close") == 403
        assert await _status(port, lie, *UPGRADE) == 403
    assert inner.users == []
    monkeypatch.setenv(ADDRESSES, "127.0.0.1")
    async with _served(inner) as port:
        assert await _status(port, lie, "Connection: close") == 200
        assert await _status(port, lie, *UPGRADE) == 101
    assert inner.users == ["ann", "ann"]


def _serve(*arguments: str, **variables: str) -> Any:
    return CliRunner().invoke(app, ["serve", AGENT, *arguments], env=variables)


@pytest.mark.parametrize("by_variable", [True, False])
def test_the_command_starts_the_gate(
    by_variable: bool, started: list[dict[str, Any]]
) -> None:
    """The header is a login, so other computers may reach the chat."""
    variables = {ADDRESSES: "172.30.0.0/24", "AG_UI_KIT_HOST": "0.0.0.0"}
    if by_variable:
        result = _serve(**variables, AG_UI_KIT_USER_HEADER=HEADER)
    else:
        result = _serve("--user-header", HEADER, **variables)
    assert result.exit_code == 0, result.output
    assert f"from the header {HEADER}, sent by 172.30.0.0/24" in result.stdout
    gate, chat = started
    assert gate["kind"] is ProxyGate
    assert gate["user_header"] == HEADER
    assert PROXY in gate["trusted"]
    assert chat["user"] is login.user_of_page


@pytest.mark.parametrize(
    ("header", "variables", "words"),
    [
        (HEADER, {}, "FORWARDED_ALLOW_IPS is not set"),
        (HEADER, {ADDRESSES: " , "}, "FORWARDED_ALLOW_IPS is not set"),
        (HEADER, {ADDRESSES: "*"}, "Write the address of the login proxy"),
        (HEADER, {ADDRESSES: "proxy"}, "Write the address of the login proxy"),
        (HEADER, {ADDRESSES: "172.30.0.2,0.0.0.0/0"}, "every address"),
        (HEADER, {ADDRESSES: "::/0"}, "every address"),
        ("X User", {ADDRESSES: PROXY}, "no name of a header"),
        (HEADER, {ADDRESSES: PROXY, "AG_UI_KIT_PASSWORD": PASSWORD}, "leave out"),
    ],
)
def test_a_setting_that_would_open_the_chat_is_refused(
    header: str,
    variables: dict[str, str],
    words: str,
    started: list[dict[str, Any]],
) -> None:
    """The command ends with one line that says what to do, and starts nothing."""
    result = _serve("--user-header", header, "--host", "0.0.0.0", **variables)
    assert result.exit_code == 2
    assert words in result.stderr
    assert PASSWORD not in result.output
    assert not started


def test_the_chat_offers_no_log_out_it_cannot_do(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The login belongs to the proxy, so a button of the chat would end nothing."""
    for can_leave, name in ((True, "ann"), (False, None)):
        found = login.Login("ann", can_leave=can_leave)
        monkeypatch.setattr(login, "_login_of_page", lambda found=found: found)
        assert login.user_of_page() == "ann"
        assert login.name_to_log_out() == name


def test_uvicorn_reads_the_same_variable() -> None:
    """The gate empties it, so its name has to be the one that Uvicorn looks at."""
    os.environ[proxy_login.ADDRESSES] = "192.0.2.1"
    try:
        config = uvicorn.Config("x:y")
        assert config.forwarded_allow_ips == "192.0.2.1"
    finally:
        del os.environ[proxy_login.ADDRESSES]
