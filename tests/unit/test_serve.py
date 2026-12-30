"""Tests of `ag-ui-kit serve`: its settings, its login, and what a browser sees without one."""

import asyncio
import os
import subprocess
import sys
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from nicegui import ElementFilter, core, ui
from nicegui.testing import User, user_simulation
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from typer.testing import CliRunner

from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent, web
from ag_ui_kit.cli import app
from ag_ui_kit.client import session as client_session
from ag_ui_kit.client.agent import HttpAgent
from ag_ui_kit.client.scripted import say
from ag_ui_kit.web import login

AGENT = "http://127.0.0.1:9/"
PASSWORD = "a-pass-word-nobody-may-see"
HOSTILE = "<img src=x onerror=alert(1)>$title"
BROWSER = {"accept": "text/html", "sec-fetch-site": "same-origin"}


@pytest.fixture(autouse=True)
def _no_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Take away the settings of the shell that runs the tests."""
    for name in list(os.environ):
        if name.startswith("AG_UI_KIT_"):
            monkeypatch.delenv(name)


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Keep what the command would start, and start nothing."""
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        web, "run", lambda agent, **options: calls.append({"agent": agent, **options})
    )
    monkeypatch.setattr(
        core.app, "add_middleware", lambda kind, **given: calls.append(given)
    )
    return calls


def _serve(*arguments: str | Path, **settings: str) -> Any:
    """Run the command with variables."""
    variables = {f"AG_UI_KIT_{name}": value for name, value in settings.items()}
    return CliRunner().invoke(
        app, ["serve", *(str(argument) for argument in arguments)], env=variables
    )


def test_every_option_has_a_variable(
    started: list[dict[str, Any]], tmp_path: Path
) -> None:
    """The variables and the options start the same chat."""
    logo = tmp_path / "logo.svg"
    logo.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    values = {
        "TITLE": "Shop",
        "LOGO": str(logo),
        "COLORS": "primary=#0f766e, quiet=#eef6f5",
        "DARK_COLORS": "primary=#2dd4bf",
        "MODE": "dark",
        "HOST": "127.0.0.2",
        "PORT": "8099",
        "CONVERSATIONS": str(tmp_path / "chats.db"),
        "KEEP_DAYS": "30",
        "KEEP_RUNNING": "60",
    }
    options = [
        word
        for name, value in values.items()
        for word in (f"--{name.lower().replace('_', '-')}", value)
    ]
    for arguments, settings in (
        ([AGENT, *options, "--times", "--no-notices"], {}),
        ([], {"AGENT": AGENT, **values, "TIMES": "true", "NOTICES": "false"}),
    ):
        started.clear()
        result = _serve(*arguments, **settings)
        assert result.exit_code == 0, result.output
        _, chat = started
        assert chat["agent"] == AGENT
        assert (chat["title"], chat["host"], chat["port"]) == (
            "Shop",
            "127.0.0.2",
            8099,
        )
        assert chat["theme"].light.given() == {
            "primary": "#0f766e",
            "quiet": "#eef6f5",
        }
        assert chat["theme"].dark.given() == {"primary": "#2dd4bf"}
        assert chat["theme"].mode == "dark"
        assert chat["brand"].logo == str(logo)
        assert chat["conversations"].path == tmp_path / "chats.db"
        assert chat["conversations"]._keep_days == 30
        assert (chat["keep_running"], chat["times"], chat["notices"]) == (
            60,
            True,
            False,
        )
        assert chat["show"] is False


def test_an_empty_variable_is_none(started: list[dict[str, Any]]) -> None:
    """A Compose file passes an empty text for a variable that nobody set."""
    names = (
        "HEADERS HEADERS_FILE TITLE LOGO COLORS DARK_COLORS MODE HOST PORT USER "
        "USERS PASSWORD USER_HEADER ALLOW_NO_LOGIN CONVERSATIONS KEEP_DAYS "
        "KEEP_RUNNING TIMES NOTICES"
    )
    result = _serve(AGENT=AGENT, **dict.fromkeys(names.split(), ""))
    assert result.exit_code == 0, result.output
    gate, chat = started
    assert gate["passwords"] == {}
    assert chat["headers"] == {}
    assert (chat["keep_running"], chat["times"], chat["notices"]) == (3600, False, True)
    assert (chat["host"], chat["port"], chat["conversations"]) == (
        "127.0.0.1",
        8080,
        None,
    )


def test_the_days_need_a_file(started: list[dict[str, Any]], tmp_path: Path) -> None:
    """Otherwise the user would take the conversations for kept, or for deleted."""
    refused = _serve(AGENT, "--keep-days", "30")
    assert refused.exit_code == 2
    assert "--keep-days needs --conversations" in refused.stderr
    file = str(tmp_path / "chats.db")
    refused = _serve(AGENT, "--conversations", file, "--keep-days", "0")
    assert refused.exit_code == 2
    assert "Give days above 0" in refused.stderr
    assert not started


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.5", "my-computer"])
def test_others_need_a_login(host: str, started: list[dict[str, Any]]) -> None:
    """An address that others reach is refused without a login, unless a setting allows it."""
    refused = _serve(AGENT, "--host", host)
    assert refused.exit_code == 2
    assert "AG_UI_KIT_PASSWORD" in refused.stderr
    assert "AG_UI_KIT_ALLOW_NO_LOGIN=true" in refused.stderr
    assert not started
    assert _serve(AGENT, HOST=host, ALLOW_NO_LOGIN="false").exit_code == 2
    allowed = _serve(AGENT, HOST=host, ALLOW_NO_LOGIN="true")
    assert allowed.exit_code == 0
    assert "Everybody who reaches the port" in allowed.stdout
    with_login = _serve(AGENT, HOST=host, PASSWORD=PASSWORD)
    assert with_login.exit_code == 0
    assert "Login: needed" in with_login.stdout


def test_the_login_is_one_user_or_a_file(
    started: list[dict[str, Any]], tmp_path: Path
) -> None:
    """A password may hold a colon and a number sign, and an empty line is no user."""
    assert _serve(AGENT, PASSWORD="x").exit_code == 0
    assert started[0]["passwords"] == {"user": "x"}
    assert _serve(AGENT, "--user", "ann", PASSWORD="x").exit_code == 0
    assert started[2]["passwords"] == {"ann": "x"}
    file = tmp_path / "users"
    file.write_text("# the shop\nann:a:#1\n\nbob:b 2\n")
    assert _serve(AGENT, "--users", file).exit_code == 0
    assert started[4]["passwords"] == {"ann": "a:#1", "bob": "b 2"}


def test_a_password_is_shown_nowhere(
    started: list[dict[str, Any]], tmp_path: Path
) -> None:
    """No option takes it, and no message holds it, whatever is wrong with it."""
    assert "--password" not in _serve("--help").stdout
    assert _serve(AGENT, "--password", "x").exit_code == 2
    file = tmp_path / "users"
    results = [_serve(AGENT, HOST="0.0.0.0", PASSWORD=PASSWORD)]
    file.write_text(f"ann:{PASSWORD}")
    results.append(_serve(AGENT, USERS=str(file)))
    assert [result.exit_code for result in results] == [0, 0]
    results.append(_serve(AGENT, USERS=str(file), PASSWORD=PASSWORD))
    results.append(_serve(AGENT, USER="a:b", PASSWORD=PASSWORD))
    for text in (PASSWORD, f":{PASSWORD}", f"ann:{PASSWORD}\nann:{PASSWORD}"):
        file.write_text(text)
        results.append(_serve(AGENT, USERS=str(file)))
    results.append(_serve(f"http://ann:{PASSWORD}@agent/"))
    results.append(_serve(f"agent/?key={PASSWORD}"))
    results.append(_serve(f"http:///?key={PASSWORD}"))
    assert [result.exit_code for result in results[2:]] == [2] * 8
    results.append(_serve(f"http://agent/?key={PASSWORD}#{PASSWORD}"))
    assert "at http://agent/ on port" in results[-1].stdout
    assert all(PASSWORD not in result.output for result in results)


def test_the_agent_gets_headers(started: list[dict[str, Any]], tmp_path: Path) -> None:
    """From the variable or from a file, and never from the command line."""
    lines = "# the shop\r\nAuthorization: Bearer a:b=#1\r\n\n  X-Team :  shop one \n"
    wanted = {"Authorization": "Bearer a:b=#1", "X-Team": "shop one"}
    file = tmp_path / "headers"
    file.write_text(lines, newline="")
    ways: list[tuple[list[Any], dict[str, str]]] = [
        ([], {"HEADERS": lines}),
        (["--headers-file", file], {}),
        ([], {"HEADERS_FILE": str(file), "HEADERS": "\n"}),
    ]
    for options, variables in ways:
        result = _serve(AGENT, *options, **variables)
        assert result.exit_code == 0, result.output
        assert started[-1]["headers"] == wanted
        assert "a:b" not in result.output
    assert _serve(AGENT, "--headers", "A: b").exit_code == 2


@pytest.mark.parametrize(
    ("line", "words"),
    [
        (PASSWORD, "line 2 of"),
        (f"Bearer {PASSWORD}", "is not a header"),
        (f"Bad Name: {PASSWORD}", "is not a header"),
        (f": {PASSWORD}", "is not a header"),
        ("Authorization:", "is not a header"),
        (f"Authorization: {PASSWORD}\x1b[2J", "is not a header"),
        (f"Authorization: {PASSWORD}\u2028", "is not a header"),
        (f"Authorization: {PASSWORD}é", "is not a header"),
        (f"content-length: {PASSWORD}", "the chat sets"),
        (f"x-TEAM: {PASSWORD}", "a second time"),
    ],
)
def test_a_wrong_header_is_refused_without_its_value(
    line: str, words: str, started: list[dict[str, Any]], tmp_path: Path
) -> None:
    """The line may be the token alone, so the message has only its number."""
    text = f"X-Team: shop\n{line}"
    file = tmp_path / "headers"
    file.write_text(text, encoding="utf-8", newline="")
    for result in (_serve(AGENT, HEADERS=text), _serve(AGENT, HEADERS_FILE=str(file))):
        assert result.exit_code == 2
        assert words in result.stderr
        assert "line 2 of" in result.stderr
        assert PASSWORD not in result.output
        assert "Bearer" not in result.output
    inside = _serve(AGENT, HEADERS=f"Authorization: {PASSWORD}\rX: y")
    assert "line 1 of" in inside.stderr
    assert PASSWORD not in inside.output
    both = _serve(AGENT, HEADERS=text, HEADERS_FILE=str(file))
    assert "leave out AG_UI_KIT_HEADERS" in both.stderr
    assert PASSWORD not in both.output
    file.write_text("# none\n")
    assert "holds no header" in _serve(AGENT, HEADERS_FILE=str(file)).stderr
    assert not started


def test_a_crash_does_not_show_the_password() -> None:
    """The traceback of Typer has no values of variables."""
    code = """
from ag_ui_kit import web
from ag_ui_kit.cli import app
def run(*_, **__):
    raise RuntimeError("the start failed")
web.run = run
app(["serve", "http://127.0.0.1:9/"])
"""
    done = subprocess.run(
        [sys.executable, "-c", code],
        env={
            **os.environ,
            "AG_UI_KIT_PASSWORD": PASSWORD,
            "AG_UI_KIT_HEADERS": f"Authorization: Bearer {PASSWORD}",
        },
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert done.returncode == 1
    assert "the start failed" in done.stderr
    assert PASSWORD not in done.stdout + done.stderr


def test_the_scheme_of_an_address_may_have_capitals(
    started: list[dict[str, Any]],
) -> None:
    """RFC 3986 makes no difference between http and HTTP."""
    assert _serve("HTTP://shop:8000/").exit_code == 0
    assert started


@pytest.mark.parametrize(
    ("arguments", "words"),
    [
        (["shop:8000"], "is not an address"),
        (["http://shop:99999/"], "is not an address"),
        (["http://1.2.3.999/"], "is not an address"),
        (["http://"], "names no computer"),
        ([AGENT, "--colors", "main=#ffffff"], "one of primary, page"),
        ([AGENT, "--colors", "primary=teal"], "Write the colour as #rrggbb"),
        ([AGENT, "--mode", "blue"], "Use light, dark or system"),
        ([AGENT, "--logo", "missing.png"], "there is no such file"),
        ([AGENT, "--conversations", "missing/chats.db"], "cannot open"),
        ([AGENT, "--users", "missing"], "cannot be read"),
        ([AGENT, "--user", "ann"], "AG_UI_KIT_PASSWORD"),
    ],
)
def test_a_wrong_setting_is_named(
    arguments: list[str], words: str, started: list[dict[str, Any]]
) -> None:
    """The command ends with one line that says what to do."""
    result = _serve(*arguments)
    assert result.exit_code == 2
    assert words in result.stderr
    assert len(result.stderr.splitlines()) == 1
    assert not started


async def _hello(request: Request) -> PlainTextResponse:
    """Say who the gate let in."""
    return PlainTextResponse(f"in: {request.scope['ag_ui_kit.login'].user}")


def _gate(title: str = "Shop", **passwords: str) -> login.Gate:
    """Put the gate in front of a small app."""
    inner = Starlette(
        routes=[Route("/{path:path}", _hello, methods=["GET", "POST", "DELETE"])]
    )
    page = login.draw_page(title, web.Theme(), None)
    return login.Gate(inner, passwords=passwords or {"ann": PASSWORD}, page=page)


def _browser(gate: Any, address: str = "http://chat:8080") -> httpx.AsyncClient:
    """Open a browser with cookies of its own."""
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(gate), base_url=address, headers=BROWSER
    )


@pytest.fixture(autouse=True)
def _no_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """Answer a wrong login at once."""
    monkeypatch.setattr(login, "WRONG_LOGIN_WAIT", 0)


async def test_nothing_is_sent_without_the_login() -> None:
    """A page shows the form, a program gets the status, and only the health is open."""
    async with _browser(_gate()) as browser:
        for path in ("/", "/_nicegui/4/static/x.js", "/_ag_ui_kit/frame", "/health/x"):
            page = await browser.get(path)
            assert page.status_code == 401
            assert "in: ann" not in page.text
            assert 'type="password"' in page.text
            assert "default-src 'none'" in page.headers["content-security-policy"]
        program = await browser.get("/", headers={"accept": "*/*"})
        assert (program.status_code, program.text) == (401, "Log in first")
        assert (await browser.delete("/")).status_code == 401
        health = await browser.get("/health")
        assert (health.status_code, health.json()) == (200, {"status": "ok"})


@pytest.mark.parametrize("mode", ["light", "dark"])
async def test_the_login_page_keeps_the_mode_of_the_chat(mode: str) -> None:
    async with _browser(_gate()) as browser:
        browser.headers["accept"] = "text/html"
        assert "<html data-mode" not in (await browser.get("/")).text
        browser.cookies.set("agk-mode", mode)
        assert f'<html data-mode="{mode}"' in (await browser.get("/")).text
        browser.cookies.clear()
        # Anything else that stands in the cookie never reaches the page
        browser.cookies.set("agk-mode", "x><b>")
        assert "<html data-mode" not in (await browser.get("/")).text


async def test_the_right_password_opens_the_chat() -> None:
    """The cookie is no use to a script, and holds for one port only."""
    async with _browser(_gate()) as browser:
        form = {"user": "ann", "password": PASSWORD}
        answer = await browser.post("/?a=1", data=form)
        assert (answer.status_code, answer.headers["location"]) == (303, "?")
        cookie = answer.headers["set-cookie"]
        assert cookie.startswith("ag_ui_kit_8080=")
        assert "HttpOnly" in cookie
        assert "SameSite=lax" in cookie
        assert "Secure" not in cookie
        assert PASSWORD not in cookie
        assert (await browser.get("/")).text == "in: ann"
    async with _browser(_gate(), "https://chat") as browser:
        answer = await browser.post("/", data=form)
        assert "Secure" in answer.headers["set-cookie"]


@pytest.mark.parametrize(
    "form",
    [
        {"user": "ann", "password": "wrong"},
        {"user": "bob", "password": PASSWORD},
        {"user": "bob", "password": ""},
        {"user": "bob"},
        {"user": "ann", "password": "é\udcff".encode("utf-8", "replace")},
        {"user": "ann", "password": PASSWORD + "x" * 5000},
        {"user": HOSTILE, "password": HOSTILE},
    ],
)
async def test_a_wrong_login_stays_outside(form: dict[str, Any]) -> None:
    """The page says so, and repeats nothing that was typed."""
    async with _browser(_gate()) as browser:
        answer = await browser.post("/", data=form)
        kind = {"content-type": "application/x-www-form-urlencoded"}
        empty = await browser.post("/", content=b"\xff\xfe&" * 20, headers=kind)
        for page in (answer, empty):
            assert page.status_code == 401
            assert "is wrong" in page.text
            assert "set-cookie" not in page.headers
            assert HOSTILE not in page.text
        assert (await browser.get("/")).status_code == 401


def _stranger(gate: Any, address: str) -> httpx.AsyncClient:
    """Open a browser on another computer."""
    transport = httpx.ASGITransport(gate, client=(address, 1))
    return httpx.AsyncClient(
        transport=transport, base_url="http://chat:8080", headers=BROWSER
    )


async def test_one_address_cannot_guess_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """Many guesses at once are looked at one by one, and count together."""
    gate = _gate()
    async with _stranger(gate, "10.0.0.1") as guesser:
        guesses = [
            guesser.post("/", data={"user": f"u{n}", "password": "x"})
            for n in range(50)
        ]
        answers = await asyncio.gather(*guesses)
        assert [a.status_code for a in answers].count(401) == 10
        form = {"user": "ann", "password": PASSWORD}
        refused = await guesser.post("/", data=form)
        assert refused.status_code == 429
        assert "Try again in a minute" in refused.text
        now = login.time.monotonic()
        later = now + 61
        monkeypatch.setattr(login.time, "monotonic", lambda: later)
        assert (await guesser.post("/", data=form)).status_code == 303


@pytest.mark.parametrize("names", ["one name", "many names"])
async def test_many_addresses_cannot_guess_on(names: str) -> None:
    """Each one has a single try once a name, or all together, had too many."""
    gate = _gate()
    limit = 20 if names == "one name" else 100
    for number in range(limit):
        user = "ann" if names == "one name" else f"u{number}"
        async with _stranger(gate, f"10.0.1.{number}") as guesser:
            wrong = await guesser.post("/", data={"user": user, "password": "x"})
            assert wrong.status_code == 401
    form = {"user": "ann", "password": PASSWORD}
    async with _stranger(gate, "10.0.2.1") as guesser:
        wrong = await guesser.post("/", data={"user": "ann", "password": "x"})
        assert wrong.status_code == 401
        assert (await guesser.post("/", data=form)).status_code == 429
    async with _stranger(gate, "10.0.2.2") as ann:
        assert (await ann.post("/", data=form)).status_code == 303


async def test_a_stranger_does_not_lock_a_user_out() -> None:
    """Also not from the same address, such as that of a proxy, once Ann was here."""
    gate = _gate()
    form = {"user": "ann", "password": PASSWORD}
    async with _stranger(gate, "10.0.0.1") as ann:
        assert (await ann.post("/", data=form)).status_code == 303
        async with _stranger(gate, "10.0.0.1") as guesser:
            for _ in range(11):
                last = await guesser.post("/", data={"user": "ann", "password": "x"})
            assert last.status_code == 429
            made_up = {"cookie": "ag_ui_kit_8080_known=x"}
            last = await guesser.post("/", data=form, headers=made_up)
            assert last.status_code == 429
        wrong = await ann.post("/", data={"user": "ann", "password": "y"})
        assert wrong.status_code == 401
        assert (await ann.post("/", data=form)).status_code == 303
        # The mark is for the name that logged in, and opens nothing by itself
        for name in list(ann.cookies):
            if not name.endswith("_known"):
                del ann.cookies[name]
        assert (await ann.get("/")).status_code == 401
        other = await ann.post("/", data={"user": "bob", "password": "y"})
        assert other.status_code == 429


@pytest.mark.parametrize(
    ("first", "second", "is_one"),
    [
        ("2001:db8:0:1::1", "2001:db8:0:1::2", True),
        ("2001:db8:0:1::1", "2001:db8:0:2::1", False),
        ("::ffff:10.0.0.1", "10.0.0.1", True),
        ("::ffff:10.0.0.1", "::ffff:10.0.0.2", False),
        ("", "a-socket", False),
    ],
)
def test_an_address_stands_for_one_computer(
    first: str, second: str, is_one: bool
) -> None:
    """With IPv6, one computer has more addresses than a limit could count."""
    gate = _gate()
    headers = login.Headers({"host": "chat"})
    one, two = (
        gate._source({"client": (address, 1)}, headers, "ann")
        for address in (first, second)
    )
    assert (one == two) == is_one
    assert gate._source({}, headers, "ann") == ""


async def test_a_chat_of_one_computer_has_no_other_name(
    started: list[dict[str, Any]],
) -> None:
    """Without a login, another site could let its name lead here and read the chat."""

    async def inner(scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            await PlainTextResponse("in")(scope, receive, send)

    async def status(gate: Any, host: str) -> int:
        async with _browser(gate) as browser:
            return (await browser.get("/", headers={"host": host})).status_code

    assert _serve(AGENT).exit_code == 0
    gate = login.Gate(inner, **started[0])
    for host in ("localhost:8080", "LOCALHOST", "127.0.0.1:8080", "[::1]:8080"):
        assert await status(gate, host) == 200
    for host in ("evil.example:8080", "localhost.evil.example", "192.168.1.5", "[", ""):
        assert await status(gate, host) == 403
    async with _browser(gate) as browser:
        assert (await browser.get("/health")).status_code == 200
    _, sent, _ = await _connect(gate, {"host": "evil.example:8080"})
    assert sent == [{"type": "websocket.close", "code": 1008}]
    _, sent, _ = await _connect(gate, {"host": "localhost:8080"})
    assert sent == []
    # The containers of a network, and a proxy that is meant to be there
    for host in ("0.0.0.0", "127.0.0.1"):
        started.clear()
        assert _serve(AGENT, HOST=host, ALLOW_NO_LOGIN="true").exit_code == 0
        assert await status(login.Gate(inner, **started[0]), "chat:8080") == 200


async def test_another_site_cannot_use_the_login() -> None:
    """Neither to log somebody in, nor to change something with their cookie."""
    async with _browser(_gate()) as browser:
        form = {"user": "ann", "password": PASSWORD}
        elsewhere: list[dict[str, str]] = [
            {"sec-fetch-site": "cross-site"},
            {"sec-fetch-site": "same-site"},
        ]
        for headers in elsewhere:
            answer = await browser.post("/", data=form, headers=headers)
            assert answer.status_code == 403
        assert (await browser.post("/", data=form)).status_code == 303
        for headers in elsewhere:
            assert (await browser.post("/x", headers=headers)).status_code == 401
        assert (await browser.post("/x")).text == "in: ann"
        # An old browser sends the address of the page only
        del browser.headers["sec-fetch-site"]
        origin = {"origin": "http://chat:8080"}
        assert (await browser.post("/x", headers=origin)).text == "in: ann"
        for address in ("http://evil", "http://["):
            origin = {"origin": address}
            assert (await browser.post("/x", headers=origin)).status_code == 401


@pytest.mark.parametrize("other", ['g_state={"i_l":0}', "a[b]=1", "bad name=1", "x"])
async def test_the_cookie_of_another_program_does_not_hide_the_login(
    other: str,
) -> None:
    """A browser shares cookies between the ports of a computer."""
    async with _browser(_gate()) as browser:
        await browser.post("/", data={"user": "ann", "password": PASSWORD})
        own = f"ag_ui_kit_8080={browser.cookies['ag_ui_kit_8080']}"
        browser.cookies.clear()
        for cookie in (f"{other}; {own}", f"{own}; {other}"):
            page = await browser.get("/", headers={"cookie": cookie})
            assert page.text == "in: ann"


async def test_a_login_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    """After its time, and a made-up cookie opens nothing."""
    async with _browser(_gate()) as browser:
        await browser.post("/", data={"user": "ann", "password": PASSWORD})
        assert (await browser.get("/")).status_code == 200
        now = login.time.monotonic()
        monkeypatch.setattr(login.time, "monotonic", lambda: now + login.LIFETIME + 1)
        assert (await browser.get("/")).status_code == 401
    async with _browser(_gate()) as browser:
        for value in ("x", '"', "\\", ""):
            headers = {"cookie": f"ag_ui_kit_8080={value}"}
            assert (await browser.get("/", headers=headers)).status_code == 401


async def _connect(gate: Any, headers: dict[str, str]) -> tuple[Any, list[Any], Any]:
    """Open a websocket, and return its task, what it sent, and its messages to come."""
    sent: list[Any] = []
    coming: asyncio.Queue[Any] = asyncio.Queue()
    await coming.put({"type": "websocket.connect"})

    async def send(message: Any) -> None:
        sent.append(message)

    scope = {
        "type": "websocket",
        "path": "/_nicegui_ws/",
        "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
    }
    task = asyncio.create_task(gate(scope, coming.get, send))
    await asyncio.sleep(0.01)
    return task, sent, coming


async def test_a_websocket_needs_the_login_until_it_ends() -> None:
    """It is refused before it opens, and a log out in one tab closes it in the others."""
    heard: list[Any] = []
    logins: list[login.Login] = []

    async def echo(scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            await _hello(Request(scope))
            await PlainTextResponse("in")(scope, receive, send)
            return
        logins.append(scope["ag_ui_kit.login"])
        while (message := await receive())["type"] != "websocket.disconnect":
            heard.append(message)

    gate = login.Gate(echo, passwords={"ann": PASSWORD}, page="")
    refused = [{"type": "websocket.close", "code": 1008}]
    host = {"host": "chat:8080"}
    task, sent, _ = await _connect(gate, host)
    await asyncio.wait_for(task, 1)
    assert sent == refused
    async with _browser(gate) as browser:
        await browser.post("/", data={"user": "ann", "password": PASSWORD})
        cookie = f"ag_ui_kit_8080={browser.cookies['ag_ui_kit_8080']}"
    evil = {**host, "cookie": cookie, "origin": "http://evil"}
    task, sent, _ = await _connect(gate, evil)
    await asyncio.wait_for(task, 1)
    assert sent == refused
    task, sent, coming = await _connect(gate, {**host, "cookie": cookie})
    await coming.put({"type": "websocket.receive", "text": "hello"})
    async with asyncio.timeout(1):
        while len(heard) < 2:
            await asyncio.sleep(0.01)
    assert [message["type"] for message in heard] == [
        "websocket.connect",
        "websocket.receive",
    ]
    assert (task.done(), sent) == (False, [])
    logins[0].ended.set()
    await asyncio.wait_for(task, 1)
    assert sent == refused


@pytest.mark.parametrize("sends", [False, True])
async def test_a_websocket_closes_at_the_end_of_the_time(
    sends: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An open page stays no longer than the login, whether it is quiet or busy."""
    monkeypatch.setattr(login, "LIFETIME", 1)

    async def listen(scope: Any, receive: Any, send: Any) -> None:
        while (await receive())["type"] != "websocket.disconnect":
            pass

    gate = login.Gate(listen, passwords={"ann": PASSWORD}, page="")
    async with _browser(gate) as browser:
        answer = await browser.post("/", data={"user": "ann", "password": PASSWORD})
    cookie = answer.headers["set-cookie"].partition(";")[0]
    task, sent, coming = await _connect(gate, {"host": "chat:8080", "cookie": cookie})
    # Well before its end, also on a slow computer
    for _ in range(20):
        await asyncio.sleep(0.01)
        if sends:
            coming.put_nowait({"type": "websocket.receive", "text": "hello"})
    assert (task.done(), sent) == (False, [])
    if sends:
        # More messages than it can hear before its time is over
        for _ in range(200_000):
            coming.put_nowait({"type": "websocket.receive", "text": "hello"})
    await asyncio.wait_for(task, 2)
    assert sent == [{"type": "websocket.close", "code": 1008}]


def test_the_login_page_has_the_look_of_the_chat(tmp_path: Path) -> None:
    """A title is text, the logo needs no login, and the mode is that of the chat."""
    logo = tmp_path / "logo.svg"
    logo.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    theme = web.Theme(light=web.Colors(primary="#0f766e"))
    page = login.draw_page(HOSTILE, theme, str(logo))
    assert HOSTILE not in page
    assert "&lt;img src=x onerror=alert(1)&gt;$title" in page
    assert "--primary: #0f766e" in page
    assert "prefers-color-scheme: dark" in page
    assert '<img src="data:image/svg+xml;base64,' in page
    dark = login.draw_page("Shop", web.Theme(mode="dark"), "https://a.example/l.png")
    assert "prefers-color-scheme" not in dark
    assert "color-scheme: dark" in dark
    assert '<img src="https://a.example/l.png"' in dark


@asynccontextmanager
async def _chat(
    folder: Path, monkeypatch: pytest.MonkeyPatch, **settings: str
) -> AsyncIterator[User]:
    """Start the command in a simulated browser."""
    for name, value in settings.items():
        monkeypatch.setenv(f"AG_UI_KIT_{name}", value)
    script = folder / "start.py"
    script.write_text(
        "from ag_ui_kit.cli import app\n"
        f"app(['serve', {AGENT!r}], standalone_mode=False)\n"
    )
    async with user_simulation(main_file=script) as user:
        user.http_client.headers["host"] = "localhost"
        yield user


async def _until(check: Callable[[], bool]) -> None:
    """Wait until the page has what a test looks for."""
    for _ in range(300):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("the page did not change")


def _titles(user: User) -> list[str]:
    """List the conversations on the page."""
    with user:
        return [
            button.text
            for button in ElementFilter(kind=ui.button)
            if "agk-history-title" in button.classes
        ]


async def test_each_user_sees_only_their_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The name of the login chooses the conversations, and a log out ends it."""
    store = ConversationStore(tmp_path / "chats.db")
    for name in ("ann", "bob", ":everybody"):
        agent = ScriptedAgent([say("Yes.")])
        await ChatSession(agent, conversations=store, user=name).send(f"I am {name}")
    users = tmp_path / "users"
    users.write_text("ann:1\nbob:2\n")
    settings = {"USERS": str(users), "CONVERSATIONS": str(store.path)}
    async with _chat(tmp_path, monkeypatch, **settings) as user:
        browser = user.http_client
        browser.headers.update(BROWSER)
        for name, password in (("ann", "1"), ("bob", "2")):
            await browser.post("/", data={"user": name, "password": password})
            await user.open("/")
            await _until(lambda name=name: _titles(user) == [f"I am {name}"])  # type: ignore[misc]
            with user:
                (leave,) = [
                    button
                    for button in ElementFilter(kind=ui.button)
                    if button.props.get("aria-label") == f"Log out ({name})"
                ]
                login.log_out()
            assert leave.enabled
            assert (await browser.get("/")).status_code == 401


async def test_a_chat_without_a_login_has_no_log_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On this computer nobody has to log in, and the health is there too."""
    file = str(tmp_path / "chats.db")
    async with _chat(tmp_path, monkeypatch, CONVERSATIONS=file) as user:
        await user.open("/")
        await user.should_see("How can I help?")
        with user:
            names = [
                str(button.props.get("aria-label"))
                for button in ElementFilter(kind=ui.button)
            ]
        assert not [name for name in names if "Log out" in name]
        assert (await user.http_client.get("/health")).json() == {"status": "ok"}


@pytest.mark.parametrize(("mode", "count"), [("system", 1), ("dark", 0)])
async def test_a_chosen_mode_leaves_no_button_to_change_it(
    mode: str, count: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _chat(tmp_path, monkeypatch, MODE=mode) as user:
        await user.open("/")
        await user.should_see("How can I help?")
        with user:
            names = [
                button.props.get("aria-label")
                for button in ElementFilter(kind=ui.button)
            ]
        assert names.count("Light or dark") == count


async def test_no_page_shows_a_header(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The agent gets the token, and repeats it in its refusal."""
    asked: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(request.headers["authorization"])
        return httpx.Response(401, text=f"no user has {PASSWORD}, go away")

    def connect(url: str, **options: Any) -> HttpAgent:
        return HttpAgent(url, transport=httpx.MockTransport(answer), **options)

    monkeypatch.setattr(client_session, "HttpAgent", connect)
    token = f"Authorization: Bearer {PASSWORD}"
    async with _chat(tmp_path, monkeypatch, HEADERS=token) as user:
        await user.open("/")
        await user.should_see("How can I help?")
        user.find(kind=ui.textarea).type("Hello").trigger("keydown.enter.exact")
        await user.should_see("no user has [hidden], go away", retries=30)
        await user.should_not_see(PASSWORD)
    assert asked == [f"Bearer {PASSWORD}"]
    assert PASSWORD not in caplog.text


async def test_the_agent_may_start_later(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The chat opens without it, says that it does not answer, and then goes on."""
    agent = ScriptedAgent([say("Two orders are late.")], repeat=True)
    transports: list[Any] = [None]

    def connect(url: str, **options: Any) -> HttpAgent:
        found = HttpAgent(url, **options)
        transports[0] = found
        return found

    monkeypatch.setattr(client_session, "HttpAgent", connect)
    async with _chat(tmp_path, monkeypatch) as user:
        await user.open("/")
        await user.should_see("How can I help?")
        user.find(kind=ui.textarea).type("Which are late?").trigger(
            "keydown.enter.exact"
        )
        await user.should_see("cannot reach the agent at", retries=30)
        served: Any = agent.app
        transports[0]._transport = httpx.ASGITransport(app=served)
        user.find("Try again").click()
        await user.should_see(kind=ui.markdown, content="Two orders are late.")


def test_each_user_of_a_login_proxy_has_conversations_of_their_own(
    started: list[dict[str, Any]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The page asks for the user of its request, as it does behind the login page."""
    monkeypatch.setenv("FORWARDED_ALLOW_IPS", "127.0.0.1")
    result = _serve(
        AGENT=AGENT,
        USER_HEADER="X-Forwarded-User",
        CONVERSATIONS=str(tmp_path / "chats.db"),
    )
    assert result.exit_code == 0, result.output
    assert started[-1]["user"] is login.user_of_page
