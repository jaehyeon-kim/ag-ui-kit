"""The proxy, the API and the commands, over a real server on this computer."""

import asyncio
import io
import json
import threading
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from gallery_apps import MakeApp
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response, StreamingResponse
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocket, WebSocketDisconnect
from typer.testing import CliRunner

from ag_ui_kit.cli import app as command
from ag_ui_kit.gallery import proxy as proxy_module
from ag_ui_kit.gallery import routes
from ag_ui_kit.gallery.archive import pack
from ag_ui_kit.gallery.keeper import Keeper
from ag_ui_kit.gallery.library import Library
from ag_ui_kit.gallery.proxy import AppProxy
from ag_ui_kit.gallery.routes import API, APPS, Routes
from ag_ui_kit.web.login import Gate


class Server(uvicorn.Server):
    """A server in a thread, on a free port."""

    def __init__(self, app: Any) -> None:
        super().__init__(
            uvicorn.Config(
                app,
                port=0,
                log_level="warning",
                proxy_headers=False,
                timeout_graceful_shutdown=5,
            )
        )
        self.thread = threading.Thread(target=self.run, daemon=True)

    def open(self) -> str:
        self.thread.start()
        while not self.started:
            assert self.thread.is_alive()
        port = self.servers[0].sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{port}"

    def close(self) -> None:
        self.should_exit = True
        self.thread.join(20)
        assert not self.thread.is_alive()


# An app that shows what the proxy gave it


async def show(request: Request) -> Response:
    body = await request.body()
    found = {
        "path": request.scope["raw_path"].decode(),
        "query": request.url.query,
        "headers": dict(request.headers),
        "body": body.decode(),
    }
    answer = Response(json.dumps(found), 201, {"X-Own": "yes"}, "application/json")
    answer.set_cookie("login", "1", domain="example.com")
    answer.set_cookie("other", "2", path="/deep")
    return answer


async def stream(request: Request) -> Response:
    async def parts() -> AsyncIterator[bytes]:
        yield b"first\n"
        await asyncio.sleep(30)
        yield b"second\n"

    return StreamingResponse(parts())


async def slow(request: Request) -> Response:
    await asyncio.sleep(30)
    return PlainTextResponse("late")


async def echo(socket: WebSocket) -> None:
    await socket.accept("chat" if "chat" in socket.scope["subprotocols"] else None)
    try:
        while True:
            message = await socket.receive()
            if (text := message.get("text")) == "leave":
                await socket.close(4001)
                return
            if text is not None:
                await socket.send_text(text.upper())
            elif message["type"] == "websocket.disconnect":
                return
            else:
                await socket.send_bytes(message["bytes"][::-1])
    except WebSocketDisconnect:
        return


async def hang(socket: WebSocket) -> None:
    await asyncio.sleep(5)


@pytest.fixture(scope="module")
def shown() -> Iterator[int]:
    """Serve the app, and return its port."""
    server = Server(
        Starlette(
            routes=[
                Route("/stream", stream),
                Route("/slow", slow),
                WebSocketRoute("/ws", echo),
                WebSocketRoute("/hang", hang),
                Route("/{path:path}", show, methods=["GET", "POST"]),
            ]
        )
    )
    address = server.open()
    yield int(address.rpartition(":")[2])
    server.close()


class OneApp:
    """Stands for the keeper, with one app that runs and one that does not."""

    def __init__(self, port: int, apps: Any) -> None:
        self.port, self.apps = port, apps
        self._runs: dict[str, Any] = {}

    def port_of(self, name: str) -> int | None:
        return self.port if name == "one" else None

    used = Keeper.used


@pytest.fixture
def gallery(shown: int, make_app: MakeApp, tmp_path: Path) -> Iterator[str]:
    """Serve the gallery in front of the app, with a login, and return its address."""
    for name in ("One", "Two"):
        make_app(name, folder=tmp_path / "examples" / name)
    apps = Library(tmp_path / "data", tmp_path / "examples").read()

    async def rest(request: Request) -> Response:
        return PlainTextResponse("the list")

    proxy = AppProxy()

    @asynccontextmanager
    async def close(app: Any) -> AsyncIterator[None]:
        yield
        await proxy.close()

    ways = [Route("/{path:path}", rest, methods=["GET", "POST"])]
    inner = Starlette(routes=ways, lifespan=close)
    keeper: Any = OneApp(shown, apps)
    inner.add_middleware(Routes, keeper=keeper, proxy=proxy)
    inner.add_middleware(
        Gate,
        passwords={"Zoë": "secret"},
        page="log in",
        for_programs=API,
        with_forms=(API, APPS),
    )
    server = Server(inner)
    yield server.open()
    server.close()


@pytest.fixture
def visitor(gallery: str) -> Iterator[httpx.Client]:
    """Return a client that has logged in, as a browser does."""
    with httpx.Client(base_url=gallery, trust_env=False) as client:
        client.post("/", data={"user": "Zoë", "password": "secret"})
        yield client


def test_an_app_gets_the_request_without_the_login(visitor: httpx.Client) -> None:
    visitor.cookies.set("own", "3")

    answer = visitor.post(
        "/apps/one/a%2Fb/%C3%BC?q=1&q=%20",
        content="question",
        headers={"X-Forwarded-User": "admin", "X-Forwarded-For": "1.2.3.4"},
    )

    found = answer.json()
    assert (answer.status_code, answer.headers["x-own"]) == (201, "yes")
    assert (found["path"], found["query"]) == ("/a%2Fb/%C3%BC", "q=1&q=%20")
    assert found["body"] == "question"
    headers = found["headers"]
    assert headers["cookie"] == "own=3"
    assert headers["x-forwarded-prefix"] == "/apps/one"
    assert headers["x-forwarded-proto"] == "http"
    assert headers["x-forwarded-user"] == "Zo%C3%AB"
    assert headers["x-forwarded-for"] == "127.0.0.1"
    assert headers["host"] == str(visitor.base_url.netloc.decode())


def test_a_path_cannot_name_another_server(visitor: httpx.Client, shown: int) -> None:
    """`http://127.0.0.1:1%2F@other/` is an address of `other`."""
    answer = visitor.get(f"/apps/one%2F@127.0.0.1:{shown}/page")

    assert (answer.status_code, answer.text) == (502, "The app does not answer")


async def test_an_app_that_ignores_a_websocket_is_let_go(
    visitor: httpx.Client, gallery: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import aiohttp

    monkeypatch.setattr(proxy_module, "_HANDSHAKE_SECONDS", 0.2)
    jar = {name: value for name, value in visitor.cookies.items()}
    async with aiohttp.ClientSession(cookies=jar) as session:
        with pytest.raises(aiohttp.WSServerHandshakeError):
            await session.ws_connect(f"{gallery}/apps/one/hang")


def test_an_app_gets_its_own_forms(visitor: httpx.Client, gallery: str) -> None:
    form = {"user": "Zoë", "password": "of the app"}

    assert visitor.post("/apps/one/login", data=form).json()["path"] == "/login"
    with httpx.Client(base_url=gallery, trust_env=False) as stranger:
        assert stranger.post("/apps/one/login", data=form).status_code == 401


def test_the_cookies_of_an_app_stay_on_its_path(visitor: httpx.Client) -> None:
    lines = visitor.get("/apps/one/").headers.get_list("set-cookie")

    assert len(lines) == 2
    for line in lines:
        assert "Path=/apps/one/" in line
        assert "omain" not in line


def test_a_stream_arrives_in_parts(visitor: httpx.Client) -> None:
    with visitor.stream("GET", "/apps/one/stream") as answer:
        assert next(answer.iter_raw()) == b"first\n"


async def test_a_visitor_who_leaves_early_is_no_error(shown: int) -> None:
    """The servers in front of the proxy report a request that gets no answer at all."""
    sent: list[Any] = []

    async def receive() -> Any:
        await asyncio.sleep(0.2)
        return {"type": "http.disconnect"}

    async def send(message: Any) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "method": "GET",
        "scheme": "http",
        "path": "/apps/one/slow",
        "query_string": b"",
        "headers": [],
    }
    proxy = AppProxy()
    try:
        async with asyncio.timeout(10):
            await proxy.pass_on(shown, "/apps/one", scope, receive, send)
    finally:
        await proxy.close()
    assert [message["type"] for message in sent] == [
        "http.response.start",
        "http.response.body",
    ]


async def test_passes_a_websocket_on(visitor: httpx.Client, gallery: str) -> None:
    import aiohttp

    jar = {name: value for name, value in visitor.cookies.items()}
    async with aiohttp.ClientSession(cookies=jar) as session:
        address = f"{gallery}/apps/one/ws"
        async with session.ws_connect(address, protocols=["chat"]) as socket:
            assert socket.protocol == "chat"
            await socket.send_str("hello")
            assert await socket.receive_str() == "HELLO"
            await socket.send_bytes(b"abc")
            assert await socket.receive_bytes() == b"cba"
            await socket.send_str("leave")
            await socket.receive()
            assert socket.close_code == 4001
        with pytest.raises(aiohttp.WSServerHandshakeError):
            await session.ws_connect(
                address, headers={"Origin": "https://evil.example.com"}
            )
        with pytest.raises(aiohttp.WSServerHandshakeError):
            await session.ws_connect(f"{gallery}/apps/two/ws")


def test_an_app_that_does_not_run_is_opened_by_the_gallery(
    visitor: httpx.Client,
) -> None:
    page = visitor.get("/apps/two/deep", headers={"Accept": "text/html"})
    file = visitor.get("/apps/two/picture.png", headers={"Accept": "image/*"})

    assert 'window.top.location.replace("/open/two")' in page.text
    assert file.status_code == 503
    assert visitor.get("/apps/three/").status_code == 404
    assert visitor.get("/other").text == "the list"


def test_an_app_that_hangs_up_is_a_bad_gateway(
    visitor: httpx.Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(OneApp, "port_of", lambda self, name: 1)

    assert visitor.get("/apps/one/").status_code == 502


def test_nothing_is_there_without_a_login(gallery: str, visitor: httpx.Client) -> None:
    with httpx.Client(base_url=gallery, trust_env=False) as stranger:
        assert stranger.get("/apps/one/").status_code == 401
        assert stranger.get(API).status_code == 401
        assert stranger.get(API, auth=("Zoë", "wrong")).status_code == 401
        # A program logs in at its own addresses only
        assert stranger.get("/apps/one/", auth=("Zoë", "secret")).status_code == 401
    answer = visitor.post(API, headers={"Sec-Fetch-Site": "cross-site"})
    assert answer.status_code == 401


class TestCommands:
    """The commands, against the API of a real gallery without a login."""

    @pytest.fixture
    def address(
        self,
        make_app: MakeApp,
        variables: dict[str, str],
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> Iterator[str]:
        make_app(
            "Shop",
            folder=tmp_path / "examples/shop",
            more="env: {llm_model: ollama:x}\n",
        )
        library = Library(tmp_path / "data", tmp_path / "examples")
        keeper = Keeper(library, variables)

        @asynccontextmanager
        async def open_and_close(app: Any) -> AsyncIterator[None]:
            keeper.open()
            yield
            await keeper.close()

        inner = Starlette(lifespan=open_and_close)
        inner.add_middleware(Routes, keeper=keeper, proxy=AppProxy())
        inner.add_middleware(
            Gate,
            passwords={"user": "secret"},
            page="",
            for_programs=API,
            with_forms=(API, APPS),
        )
        server = Server(inner)
        address = server.open()
        monkeypatch.setenv("AG_UI_KIT_GALLERY_URL", address)
        monkeypatch.setenv("AG_UI_KIT_PASSWORD", "secret")
        monkeypatch.delenv("AG_UI_KIT_USER", raising=False)
        yield address
        server.close()

    def run(self, *words: str) -> Any:
        return CliRunner().invoke(command, ["apps", *words])

    def test_uploads_lists_and_deletes(
        self, address: str, make_app: MakeApp, tmp_path: Path
    ) -> None:
        folder = make_app()

        made = self.run("upload", str(folder))
        assert made.exit_code == 0, made.output
        assert f"uploaded My App as my-app: {address}/open/my-app" in made.output
        listed = self.run("list")
        assert listed.output.splitlines() == [
            "NAME    STATUS  MODEL     TITLE",
            "shop    ready   ollama:x  Shop",
            "my-app  ready   -         My App",
        ]
        found = json.loads(self.run("list", "--json").output)
        assert [one["group"] for one in found] == ["examples", "custom"]

        assert self.run("delete", "my-app").output == "deleted my-app\n"
        wrong = self.run("delete", "my-app")
        assert (wrong.exit_code, "there is no app my-app" in wrong.output) == (2, True)
        wrong = self.run("delete", "shop")
        assert "Shop is an example, which cannot be deleted" in wrong.output

    def test_finds_the_gallery_in_app_yaml(
        self, address: str, make_app: MakeApp, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("AG_UI_KIT_GALLERY_URL")
        monkeypatch.delenv("AG_UI_KIT_PASSWORD")
        login = f"gallery: {{url: '{address}', password: secret}}\n"
        secrets = "env: {llm_model: my-cloud:x, llm_api_key: key-of-the-app}\n"
        folder = make_app(more=login + secrets)

        made = self.run("upload", str(folder))

        assert made.exit_code == 0, made.output
        assert f"uploaded My App as my-app: {address}/open/my-app" in made.output
        answer = httpx.get(f"{address}{API}", auth=("user", "secret"), trust_env=False)
        assert "my-cloud:x" in answer.text
        assert "key-of-the-app" not in answer.text + made.output

    def test_an_option_and_a_variable_come_before_app_yaml(
        self, address: str, make_app: MakeApp, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        more = "gallery: {url: 'http://127.0.0.1:1', user: ana, password: wrong}\n"
        folder = str(make_app(more=more))

        # The fixture has set the address and the password, and here also the name
        monkeypatch.setenv("AG_UI_KIT_USER", "user")
        assert self.run("upload", folder, "--no-wait").exit_code == 0
        monkeypatch.delenv("AG_UI_KIT_GALLERY_URL")
        assert self.run("upload", folder, "--no-wait", "--url", address).exit_code == 0
        assert "no gallery answers at http://127.0.0.1:1" in (
            self.run("upload", folder).output
        )
        monkeypatch.delenv("AG_UI_KIT_PASSWORD")
        wrong = self.run("upload", folder, "--url", address)
        assert "the gallery needs a login" in wrong.output
        assert "app.yaml can hold both" in wrong.output

    def test_refuses_a_bad_upload(
        self, address: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        file = tmp_path / "app.zip"
        file.write_text("no zip file")
        assert "not a zip file" in self.run("upload", str(file)).output
        monkeypatch.setattr(routes, "MAX_ZIP", 5)
        assert "larger than" in self.run("upload", str(file)).output

    def test_takes_an_upload_that_calls_itself_a_form(
        self, address: str, make_app: MakeApp
    ) -> None:
        """curl and urllib send this type when nobody names one."""
        file = io.BytesIO()
        pack(make_app(), file)

        answer = httpx.post(
            f"{address}{API}",
            content=file.getvalue(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            auth=("user", "secret"),
            trust_env=False,
        )

        assert (answer.status_code, answer.json()["name"]) == (202, "my-app")

    def test_asks_for_the_login(
        self, address: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("AG_UI_KIT_PASSWORD")

        found = self.run("list")

        assert found.exit_code == 2
        assert "the gallery needs a login. Set AG_UI_KIT_PASSWORD" in found.output

    def test_shows_why_an_installation_failed(
        self, address: str, make_app: MakeApp
    ) -> None:
        folder = make_app()
        (folder / "requirements.txt").write_text("no-such-package==1.0\n")
        (folder / "wheels").mkdir()
        (folder / "wheels" / "note").write_text("")

        found = self.run("upload", str(folder))

        assert found.exit_code == 1
        assert "cannot be installed" in found.output
        assert "no-such-package" in found.output

    def test_checks_a_folder(self, make_app: MakeApp) -> None:
        good = self.run("check", str(make_app()))
        assert (good.exit_code, "is an app for the gallery" in good.output) == (0, True)
        bad = self.run("check", str(make_app("Bad", more="titel: x\n")))
        assert (bad.exit_code, "there is no such field" in bad.output) == (2, True)

    def test_names_the_address_that_does_not_answer(self) -> None:
        found = self.run("list", "--url", "http://127.0.0.1:1")

        assert found.exit_code == 2
        assert "no gallery answers at http://127.0.0.1:1" in found.output
