"""Starts the image of the web chat and uses it, before it is published.

    python scripts/check_image.py <image>

It starts the Compose file of the guide with the image, under a project name of its own and
on a free port, and removes only that. The chat container then sends messages to an agent in
the same network, which is the Shop Assistant, and to a scripted agent on this computer. The
second one also stands for the model server, so no real model is asked. At the end it starts
the gallery, uploads an app and deletes it. It needs only the standard library and Docker.

Usage: python scripts/check_image.py <image>
"""

import base64
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FILES = ROOT / "docs/snippets/run-in-docker"
PASSWORD = "check-image-password"
TOKEN = "check-image-token"
KEY = "check-image-key"
# Compose reads the file again for each command, and wants its variables
ANY = {"AG_UI_KIT_PASSWORD": "-", "AGENT_TOKEN": "-"}
SHOP = "http://shop-assistant:8000/"
# Signs that Compose changes in a value without single quotes
HARD = "pa$word #1"
# Puts the image of this check and a free port into the Compose file of the guide
OVERRIDE = """
services:
  chat:
    image: {image}
    ports: !override
      - "127.0.0.1:0:8080"
  shop-assistant:
    image: {image}
"""
# Sends a message as the chat does, with its headers, and keeps the conversation in the same file
TALK = """
import asyncio, os, sys
from ag_ui_kit import ChatSession, ConversationStore
from ag_ui_kit.cli._common import read_headers
from ag_ui_kit.client.items import MessageItem
async def talk():
    store = ConversationStore(os.environ["AG_UI_KIT_CONVERSATIONS"])
    session = ChatSession(
        sys.argv[1], conversations=store, user="ann", headers=read_headers(None)
    )
    await session.send("Which orders are late?")
    print([i.text for i in session.items if isinstance(i, MessageItem)][-1])
asyncio.run(talk())
"""
LIST = """
import os
from ag_ui_kit import ConversationStore
store = ConversationStore(os.environ["AG_UI_KIT_CONVERSATIONS"])
print(len(store.list_conversations("ann")), len(store.list_conversations("bob")))
"""

# An app of the standard library, whose packages need no network
APP = """
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(f"I use {os.environ['LLM_MODEL']}.".encode())

ThreadingHTTPServer(("127.0.0.1", int(os.environ[NAME])), Page).serve_forever()
"""
# The packages of the examples, with the client of each provider
PACKAGES = (
    "import psycopg, uvicorn, ag_ui_kit.web, pydantic_ai.ui.ag_ui;"
    "import pydantic_ai.models.openai, pydantic_ai.models.anthropic;"
    "import pydantic_ai.models.google; print(1)"
)


class _Scripted(BaseHTTPRequestHandler):
    """An AG-UI agent at `/`, and a model server at `/v1/chat/completions`."""

    def do_POST(self) -> None:
        """Answer with the same words every time."""
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/chat/completions":
            part = {
                "id": "a",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": body["model"],
            }
            delta = {"role": "assistant", "content": f"I am {body['model']}."}
            lines = [
                {**part, "choices": [{"index": 0, "delta": delta}]},
                {
                    **part,
                    "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                },
            ]
        else:
            run = {"threadId": body["threadId"], "runId": body["runId"]}
            text = {"messageId": "m"}
            words = "I am on the host."
            if self.headers["Authorization"] == f"Bearer {TOKEN}":
                words = f"I know {self.headers['X-Client']}."
            lines = [
                {"type": "RUN_STARTED", **run},
                {"type": "TEXT_MESSAGE_START", **text, "role": "assistant"},
                {"type": "TEXT_MESSAGE_CONTENT", **text, "delta": words},
                {"type": "TEXT_MESSAGE_END", **text},
                {"type": "RUN_FINISHED", **run},
            ]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for line in lines:
            self.wfile.write(f"data: {json.dumps(line)}\n\n".encode())
        if self.path != "/":
            self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, format: str, *args: Any) -> None:
        """Print nothing for a request."""


class Project:
    """The Compose project of this check."""

    def __init__(self, image: str, folder: Path) -> None:
        """Prepare it.

        Args:
            image (str): The image.
            folder (Path): Where to write the file that puts the image in.
        """
        self.image = image
        self.name = f"agk-check-{uuid.uuid4().hex[:8]}"
        self.folder = folder
        self._files = ["compose.yaml"]
        (folder / "image.yaml").write_text(OVERRIDE.format(image=image))

    def docker(
        self,
        *arguments: str,
        check: bool = True,
        settings: dict[str, str] | None = None,
        folder: Path | None = None,
        timeout: float | None = None,
    ) -> str:
        """Run a docker command.

        Args:
            *arguments (str): Its arguments.
            check (bool): Whether an error of the command ends the check.
            settings (dict[str, str] | None): Variables for the Compose file.
            folder (Path | None): Where to run it.
            timeout (float | None): After how many seconds to give up.

        Returns:
            str: What it printed.
        """
        # A variable of the shell would otherwise change the Compose file
        names = ("AG_UI_KIT_", "AGENT_", "LLM_", "COMPOSE_")
        plain = {k: v for k, v in os.environ.items() if not k.startswith(names)}
        done = subprocess.run(
            ["docker", *arguments],
            capture_output=True,
            text=True,
            check=False,
            env={**plain, **(settings or {})},
            cwd=folder,
            timeout=timeout,
        )
        if check and done.returncode:
            sys.exit(f"docker {' '.join(arguments[:8])} failed: {done.stderr}")
        return done.stdout + done.stderr

    def compose(
        self,
        *arguments: str,
        check: bool = True,
        settings: dict[str, str] | None = None,
    ) -> str:
        """Run a command of Docker Compose for this project only.

        Args:
            *arguments (str): Its arguments.
            check (bool): Whether an error of the command ends the check.
            settings (dict[str, str] | None): Variables for the Compose file.

        Returns:
            str: What it printed.
        """
        names = [FILES / name for name in self._files] + [self.folder / "image.yaml"]
        files = [part for name in names for part in ("--file", str(name))]
        place = ("--project-directory", str(self.folder))
        return self.docker(
            *("compose", "--project-name", self.name, *place, *files, *arguments),
            check=check,
            settings=settings,
        )

    def start(self, *files: str, **settings: str) -> str:
        """Start both containers, and wait until Docker calls them healthy.

        Args:
            *files (str): The files of the guide that follow the first one.
            **settings (str): Variables for the Compose file.

        Returns:
            str: The address of the chat.
        """
        self._files = ["compose.yaml", *files]
        self.compose(
            "up", "--detach", "--wait", "--wait-timeout", "90", settings=settings
        )
        port = self.docker("port", f"{self.name}-chat-1", "8080").split()[0]
        return f"http://{port}"

    def run_in_chat(self, code: str, *arguments: str) -> str:
        """Run Python code in the container of the chat.

        Args:
            code (str): The code.
            *arguments (str): Its arguments.

        Returns:
            str: What it printed.
        """
        return self.docker(
            *("exec", f"{self.name}-chat-1", "python", "-c", code, *arguments)
        ).strip()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Shows the answer to the login itself."""

    def redirect_request(self, *_: Any) -> None:
        """Follow nothing."""


def ask(address: str, form: dict[str, str] | None = None, **headers: str) -> Any:
    """Send a request to the chat, as a browser does.

    Args:
        address (str): The address.
        form (dict[str, str] | None): The login, for a POST.
        **headers (str): More headers.

    Returns:
        Any: The answer, whatever its status.
    """
    data = urllib.parse.urlencode(form).encode() if form else None
    request = urllib.request.Request(address, data, {"Accept": "text/html", **headers})
    try:
        return urllib.request.build_opener(_NoRedirect).open(request, timeout=10)
    except urllib.error.HTTPError as error:
        return error


def expect(what: str, found: Any, wanted: Callable[[Any], bool]) -> None:
    """Print what was checked, or end the check.

    Args:
        what (str): The claim.
        found (Any): What was found.
        wanted (Callable[[Any], bool]): Whether it is right.
    """
    if not wanted(found):
        raise AssertionError(f"{what}: found {found!r}")
    print(f"ok  {what}")


def check_env(project: Project) -> None:
    """Give Compose each `.env` of the guide, with secrets that hold signs of its own.

    Args:
        project (Project): The Compose project, of which nothing is started.
    """
    pages = [
        ROOT / "docs/server" / name for name in ("docker.md", "login-and-https.md")
    ]
    guide = "".join(page.read_text(encoding="utf-8") for page in pages)
    blocks = re.findall(r"```bash\n(COMPOSE_PATH_SEPARATOR=.*?)```", guide, re.DOTALL)
    expect("the guide combines its files", len(blocks), lambda n: n == 3)
    folder = project.folder / "guide"
    shutil.copytree(FILES, folder)
    # The second one goes on with the token of the first
    settings = ""
    place = ("--project-name", project.name, "--project-directory", str(folder))

    def read(block: str) -> dict[str, Any]:
        """Return the services as Compose reads them with an `.env`."""
        (folder / ".env").write_text(block)
        # Compose looks for the files that `.env` names in the folder that it runs in
        found = project.docker(
            *("compose", *place, "config", "--format", "json"), folder=folder
        )
        services: dict[str, Any] = json.loads(found)["services"]
        return services

    # Compose writes each dollar twice, as its own files need it
    for block in blocks[:2]:
        settings += re.sub(r"'.*'", f"'{HARD}'", block)
        chat = read(settings)["chat"]["environment"]
        values = {name: str(text).replace("$$", "$") for name, text in chat.items()}
        line = values["AG_UI_KIT_HEADERS"].partition("\n")[0]
        expect(
            "the token of the guide stays whole",
            line,
            lambda text: text == f"Authorization: Bearer {HARD}",
        )
    expect(
        "so does the password",
        values["AG_UI_KIT_PASSWORD"],
        lambda text: text == HARD,
    )
    services = read(re.sub(r"'.*'", f"'{HARD}'", blocks[2]))
    expect(
        "and the hash of the login proxy",
        services["proxy"]["environment"]["PASSWORD_HASH"].replace("$$", "$"),
        lambda text: text == HARD,
    )
    expect(
        "behind the login proxy the chat has no port",
        services["chat"].get("ports"),
        lambda ports: not ports,
    )


def check(project: Project, port: int) -> None:
    """Use the image as the guide does.

    Args:
        project (Project): The Compose project.
        port (int): The port of the scripted agent on this computer.
    """
    name = f"{project.name}-refused"
    try:
        refused = project.docker(
            *("run", "--rm", "--name", name, project.image),
            *("ag-ui-kit", "serve", "http://agent/"),
            check=False,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        project.docker("rm", "--force", name, check=False)
        refused = "it started, and went on"
    expect(
        "without a login the image does not start",
        refused,
        lambda text: "AG_UI_KIT_ALLOW_NO_LOGIN" in text,
    )

    check_env(project)

    chat = project.start()
    expect("the chat of the guide opens", ask(chat).status, lambda s: s == 200)
    user = project.run_in_chat("import os; print(os.getuid())")
    expect("it runs without root", user, lambda text: text == "1000")
    notice = project.run_in_chat(
        "print(open('/usr/share/doc/ag-ui-kit/LICENSES.md').read())"
    )
    expect("it holds the licence", notice, lambda text: "latex2mathml" in text)
    host = f"http://host.docker.internal:{port}"
    answer = project.run_in_chat(TALK, SHOP)
    expect(
        "an agent in the network says what to set", answer, lambda t: "LLM_MODEL" in t
    )
    answer = project.run_in_chat(TALK, f"{host}/")
    expect("an agent on the host answers", answer, lambda t: t == "I am on the host.")

    chat = project.start(
        "login.yaml",
        AG_UI_KIT_PASSWORD=PASSWORD,
        LLM_MODEL="scripted:1b",
        LLM_BASE_URL=f"{host}/v1",
    )
    answer = project.run_in_chat(TALK, SHOP)
    expect(
        "the agent asks the model of LLM_MODEL",
        answer,
        lambda t: t == "I am scripted:1b.",
    )
    kept = project.run_in_chat(LIST)
    expect("conversations outlive the container", kept, lambda text: text == "3 0")
    expect("a login is asked for", ask(chat).status, lambda s: s == 401)
    health = ask(f"{chat}/health").read()
    expect("the health needs none", health, lambda b: json.loads(b) == {"status": "ok"})
    wrong = ask(chat, {"user": "ann", "password": "x"}).status
    expect("a wrong password is refused", wrong, lambda s: s == 401)
    entered = ask(chat, {"user": "ann", "password": PASSWORD})
    cookie = str(entered.headers["Set-Cookie"]).partition(";")[0]
    inside = ask(chat, Cookie=cookie)
    expect("the right one opens the chat", inside.status, lambda s: s == 200)
    form, secure = {"user": "ann", "password": PASSWORD}, {"X-Forwarded-Proto": "https"}
    claimed = str(ask(chat, form, **secure).headers["Set-Cookie"])
    expect("a stranger is not believed", claimed, lambda text: "Secure" not in text)
    logs = project.compose("logs", settings={"AG_UI_KIT_PASSWORD": PASSWORD})
    expect("no log holds the password", PASSWORD in logs, lambda found: not found)

    # Compose makes the network again only without its containers
    project.compose("down", settings=ANY)
    chat = project.start("login.yaml", "proxy.yaml", AG_UI_KIT_PASSWORD=PASSWORD)
    entered = str(ask(chat, form, **secure).headers["Set-Cookie"])
    expect("the proxy of the guide is", entered, lambda text: "Secure" in text)
    project.compose("down", settings=ANY)

    (project.folder / "users.txt").write_text(f"ann:a\nbob:{PASSWORD}\n")
    chat = project.start("users.yaml")
    entered = ask(chat, {"user": "bob", "password": PASSWORD})
    expect("a user of the file logs in", entered.status, lambda s: s == 303)

    chat = project.start("headers.yaml", AGENT_TOKEN=TOKEN)
    answer = project.run_in_chat(TALK, f"{host}/")
    expect("the agent gets the headers", answer, lambda t: t == "I know ag-ui-kit.")
    logs = project.compose("logs", settings={"AGENT_TOKEN": TOKEN})
    expect("no log holds the token", TOKEN in logs, lambda found: not found)

    started = time.monotonic()
    project.compose("stop", "--timeout", "30", settings={"AGENT_TOKEN": TOKEN})
    seconds = round(time.monotonic() - started)
    expect(f"both stop in time, after {seconds} s", seconds, lambda s: s < 20)


def check_gallery(project: Project) -> None:
    """Start the gallery, upload an app, open it and delete it.

    Args:
        project (Project): Gives the image and a name.
    """
    name = f"{project.name}-gallery"
    login = base64.b64encode(f"user:{PASSWORD}".encode()).decode()

    def call(method: str, path: str, body: bytes | None = None) -> Any:
        """Call the API of the gallery."""
        request = urllib.request.Request(
            f"{address}/api/apps{path}", body, method=method
        )
        request.add_header("Authorization", f"Basic {login}")
        with urllib.request.urlopen(request, timeout=60) as answer:
            text = answer.read()
        return json.loads(text) if text else None

    def wait(what: str, look: Callable[[], bool]) -> None:
        """Wait for a change of the gallery."""
        for _ in range(120):
            if look():
                print(f"ok  {what}")
                return
            time.sleep(0.5)
        raise AssertionError(f"{what}: {project.docker('logs', name)}")

    try:
        settings = project.folder / "gallery.yaml"
        settings.write_text(f"title: Our Apps\nusers: {{user: {PASSWORD}}}\n")
        project.docker(
            *("run", "--detach", "--name", name, "--publish", "127.0.0.1:0:8080"),
            *("--volume", f"{settings}:/etc/gallery.yaml:ro"),
            *("--env", "AG_UI_KIT_GALLERY_CONFIG=/etc/gallery.yaml"),
            *("--add-host", "host.docker.internal:host-gateway"),
            *(project.image, "ag-ui-kit", "gallery"),
        )
        address = f"http://{project.docker('port', name, '8080').split()[0]}"

        def is_up() -> bool:
            try:
                return bool(ask(f"{address}/health").status == 200)
            except OSError:
                return False

        wait("the gallery starts", is_up)
        expect("it asks for a login", ask(address).status, lambda s: s == 401)
        titles = [app["title"] for app in call("GET", "")["apps"]]
        expect("it lists the three examples", titles, lambda found: len(found) == 3)
        found = project.docker("exec", name, "python", "-c", PACKAGES).strip()
        expect("the image has their packages", found, lambda text: text == "1")

        with io.BytesIO() as file:
            with zipfile.ZipFile(file, "w") as made:
                spec = (
                    "title: Own App\nenv: {llm_model: my-cloud:own, llm_api_key: %s}\n"
                )
                made.writestr("app.yaml", spec % KEY)
                made.writestr("requirements.txt", "")
                made.writestr("agent.py", f"NAME = 'AGENT_PORT'\n{APP}")
                made.writestr("web.py", f"NAME = 'WEB_PORT'\n{APP}")
            uploaded = call("POST", "", file.getvalue())
        expect("it takes an app", uploaded["name"], lambda text: text == "own-app")
        wait(
            "it installs the packages",
            lambda: call("GET", "/own-app")["status"] == "ready",
        )
        entered = ask(address, {"user": "user", "password": PASSWORD})
        cookie = str(entered.headers["Set-Cookie"]).partition(";")[0]
        ask(f"{address}/open/own-app", Cookie=cookie)
        wait(
            "it runs the app with its own model",
            lambda: (
                ask(f"{address}/apps/own-app/", Cookie=cookie).read()
                == b"I use my-cloud:own."
            ),
        )
        call("DELETE", "/own-app")

        with io.BytesIO() as file:
            with zipfile.ZipFile(file, "w") as made:
                spec = "title: Far\nagent: http://127.0.0.1:1/\nheaders: {X-Key: %s}\n"
                made.writestr("app.yaml", spec % KEY)
            call("POST", "", file.getvalue())
        ask(f"{address}/open/far", Cookie=cookie)
        wait(
            "it makes the chat of an agent elsewhere",
            lambda: call("GET", "/far")["status"] == "running",
        )
        call("DELETE", "/far")
        left = project.docker("exec", name, "ls", "/data/gallery/apps").strip()
        expect("nothing is left of a deleted app", left, lambda text: text == "")
        logs = project.docker("logs", name)
        holds = PASSWORD in logs or KEY in logs
        expect("no log holds a password or a key", holds, lambda one: not one)
        started = time.monotonic()
        project.docker("stop", "--timeout", "30", name)
        seconds = round(time.monotonic() - started)
        expect(f"it stops in time, after {seconds} s", seconds, lambda s: s < 20)
    finally:
        project.docker("rm", "--force", "--volumes", name, check=False)


def main() -> None:
    """Check the image given on the command line, and remove what was started."""
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    # On Linux a container reaches this computer by the address of the Docker network.
    # Docker on a Mac or on Windows passes it on to 127.0.0.1
    address = "0.0.0.0" if platform.system() == "Linux" else "127.0.0.1"
    server = ThreadingHTTPServer((address, 0), _Scripted)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory() as folder:
        project = Project(sys.argv[1], Path(folder))
        try:
            check(project, server.server_port)
            check_gallery(project)
        except AssertionError as error:
            print(
                project.compose(
                    "logs",
                    "--tail",
                    "40",
                    check=False,
                    settings=ANY,
                )
            )
            sys.exit(f"failed: {error}")
        finally:
            project.compose("down", "--volumes", settings=ANY)
            server.shutdown()
    print(f"{sys.argv[1]} works.")


if __name__ == "__main__":
    main()
