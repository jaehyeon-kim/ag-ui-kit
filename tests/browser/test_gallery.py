"""The gallery in a browser: open an example, go back, open another, upload and delete."""

import os
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Page, expect

AGENT = """
import os
import uvicorn
from ag_ui.core import (
    RunFinishedEvent, RunStartedEvent, TextMessageContentEvent, TextMessageEndEvent,
    TextMessageStartEvent,
)
from ag_ui.encoder import EventEncoder
from starlette.applications import Starlette
from starlette.responses import StreamingResponse
from starlette.routing import Route

async def answer(request):
    asked = await request.json()
    ids = {"thread_id": asked["threadId"], "run_id": asked["runId"]}
    text = os.environ["LLM_MODEL"]
    events = [
        RunStartedEvent(**ids),
        TextMessageStartEvent(message_id="one"),
        TextMessageContentEvent(message_id="one", delta=f"I am {text}"),
        TextMessageEndEvent(message_id="one"),
        RunFinishedEvent(**ids),
    ]
    return StreamingResponse(
        (EventEncoder().encode(event) for event in events),
        media_type="text/event-stream",
    )

app = Starlette(routes=[Route("/", answer, methods=["POST"])])
uvicorn.run(app, port=int(os.environ["AGENT_PORT"]))
"""
WEB = """
import os
from ag_ui_kit import web

web.run(
    os.environ["AGENT_URL"],
    title="{title}",
    brand=web.Brand(logo="icon.svg", assistant="icon.svg"),
    port=int(os.environ["WEB_PORT"]),
    show=False,
)
"""
# An upload has packages of its own, and none here, so it is a page of the standard library
PLAIN = """
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<title>Own</title><h1>Uploaded Page</h1>")

HTTPServer(("127.0.0.1", int(os.environ[NAME])), Page).serve_forever()
"""
ICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8">'
    '<rect width="8" height="8" fill="{color}"/></svg>'
)


@pytest.fixture(scope="session")
def gallery(server: str, tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """Serve a gallery with two examples, and return its address."""
    folder = tmp_path_factory.mktemp("gallery")
    for title, color in (("Shop", "green"), ("Desk", "navy")):
        app = folder / "examples" / title.lower()
        app.mkdir(parents=True)
        (app / "app.yaml").write_text(
            f"title: {title}\nicon: icon.svg\n"
            f"env:\n  llm_model: ollama:{title.lower()}-model\n"
        )
        (app / "icon.svg").write_text(ICON.format(color=color))
        (app / "agent.py").write_text(AGENT)
        (app / "web.py").write_text(WEB.format(title=title))
        (app / "requirements.txt").write_text("ag-ui-kit[web]\n")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    names = ("PYTEST_", "NICEGUI_", "AG_UI_KIT_", "LLM_", "OLLAMA_")
    plain = {k: v for k, v in os.environ.items() if not k.startswith(names)}
    # Nothing listens there, so the page says what to do
    plain |= {"AG_UI_KIT_PASSWORD": "secret", "OLLAMA_BASE_URL": "http://127.0.0.1:1"}
    command = [sys.executable, "-c", "from ag_ui_kit.cli import app; app()", "gallery"]
    options = ["--data", "data", "--examples", "examples", "--port", str(port)]
    with (folder / "log").open("w") as log:
        process = subprocess.Popen(
            [*command, *options],
            stdout=log,
            stderr=subprocess.STDOUT,
            cwd=folder,
            env=plain,
        )
        address = f"http://127.0.0.1:{port}"
        try:
            _wait_for(address, process, folder / "log")
            yield address
        finally:
            process.terminate()
            process.wait(timeout=30)
    assert "Traceback" not in (folder / "log").read_text()


def _wait_for(address: str, process: subprocess.Popen[bytes], log: Path) -> None:
    for _ in range(300):
        assert process.poll() is None, log.read_text()
        try:
            urllib.request.urlopen(f"{address}/health", timeout=5)
        except urllib.error.URLError:
            time.sleep(0.1)
        else:
            return
    raise AssertionError(f"the gallery does not start: {log.read_text()}")


@pytest.fixture
def listed(page: Page, gallery: str) -> Page:
    """Log in, and return the page with the list."""
    page.context.route(f"{gallery}/**", lambda route: route.continue_())
    # The login page answers with 401, which Chrome writes into its console
    page.request.post(gallery, form={"user": "user", "password": "secret"})
    page.goto(gallery)
    expect(page.get_by_role("heading", name="Gallery")).to_be_visible()
    return page


def entry(page: Page, title: str) -> Any:
    return page.get_by_role("listitem").filter(
        has=page.get_by_role("link", name=title, exact=True)
    )


def test_opens_one_app_after_the_other(listed: Page, gallery: str) -> None:
    page = listed
    for title, model in (("Shop", "shop-model"), ("Desk", "desk-model")):
        page.get_by_role("link", name=title, exact=True).click()
        expect(page).to_have_url(f"{gallery}/open/{title.lower()}")
        expect(page).to_have_title(title)
        frame = page.frame_locator("iframe")
        frame.get_by_label("Message", exact=True).fill("Who are you?")
        frame.get_by_label("Message", exact=True).press("Enter")
        expect(frame.get_by_text(f"I am ollama:{model}")).to_be_visible()
        # The logo and the picture of the assistant stand behind the path of the app
        sizes = frame.locator("img").evaluate_all(
            "(all) => all.map((one) => one.naturalWidth)"
        )
        assert sizes and all(sizes)
        page.get_by_role("button", name="All apps").click()
        expect(entry(page, title)).to_contain_text("Running")


def _answer_late(page: Page) -> None:
    """Hold the answer to an upload back until the page knows of the app."""
    chrome = page.context.new_cdp_session(page)

    def go_on(event: dict[str, Any]) -> None:
        time.sleep(0.5)
        chrome.send("Fetch.continueRequest", {"requestId": event["requestId"]})

    chrome.on("Fetch.requestPaused", go_on)
    answers = {"urlPattern": "*/upload/*", "requestStage": "Response"}
    chrome.send("Fetch.enable", {"patterns": [answers]})


def test_uploads_and_deletes_with_the_keyboard(listed: Page, tmp_path: Path) -> None:
    page = listed
    file = tmp_path / "own.zip"
    with zipfile.ZipFile(file, "w") as made:
        made.writestr("app.yaml", "title: Own\ndescription: From a file\nicon: 📦\n")
        made.writestr("agent.py", f"NAME = 'AGENT_PORT'\n{PLAIN}")
        made.writestr("web.py", f"NAME = 'WEB_PORT'\n{PLAIN}")
        made.writestr("requirements.txt", "")
    expect(page.get_by_text("No app yet.")).to_be_visible()
    wrong = tmp_path / "wrong.zip"
    wrong.write_text("no zip file")

    def send(path: Path) -> None:
        button = page.get_by_role("button", name="Upload")
        button.focus()
        with page.expect_file_chooser() as chooser:
            button.press("Enter")
        with page.expect_request_finished(
            lambda request: "/upload/" in request.url, timeout=10_000
        ):
            chooser.value.set_files(path)

    _answer_late(page)
    send(wrong)
    expect(page.get_by_text(re.compile("^The file is not a zip file"))).to_be_visible()
    send(file)
    expect(page.get_by_text("Own is added as own.")).to_be_visible()
    expect(entry(page, "Own")).to_contain_text("Ready")
    expect(page.get_by_text("No app yet.")).to_be_hidden()
    page.get_by_role("link", name="Own", exact=True).press("Enter")
    heading = page.frame_locator("iframe").get_by_role("heading")
    expect(heading).to_have_text("Uploaded Page")
    page.get_by_role("button", name="All apps").press("Enter")

    page.get_by_role("button", name="Delete Own, own").press("Enter")
    question = page.get_by_role("dialog")
    expect(question).to_contain_text("Tables that it made in a database stay.")
    expect(question.get_by_role("button", name="Keep")).to_be_focused()
    page.keyboard.press("Escape")
    expect(question).to_be_hidden()
    expect(entry(page, "Own")).to_be_visible()
    page.get_by_role("button", name="Delete Own, own").click()
    page.get_by_role("dialog").get_by_role("button", name="Delete").click()

    expect(page.get_by_text("Own is deleted.")).to_be_visible()
    expect(entry(page, "Own")).to_have_count(0)
    expect(page.get_by_role("button", name="Upload")).to_be_focused()


def _upload(page: Page, file: Path) -> None:
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="Upload").click()
    with page.expect_request_finished(
        lambda request: "/upload/" in request.url, timeout=10_000
    ):
        chooser.value.set_files(file)


def _delete(page: Page, title: str) -> None:
    page.get_by_role("button", name=f"Delete {title}, ").click()
    page.get_by_role("dialog").get_by_role("button", name="Delete").click()
    expect(page.get_by_text(f"{title} is deleted.")).to_be_visible()


def test_the_key_of_an_app_reaches_its_program_and_no_page(
    listed: Page, tmp_path: Path
) -> None:
    page = listed
    file = tmp_path / "keyed.zip"
    program = PLAIN.replace(
        'b"<title>Own</title><h1>Uploaded Page</h1>"',
        "f\"<h1>{len(os.environ['LLM_API_KEY'])} {os.environ['SHOP_NAME']}</h1>\".encode()",
    )
    assert program != PLAIN
    with zipfile.ZipFile(file, "w") as made:
        made.writestr(
            "app.yaml",
            "title: Keyed\nenv:\n  llm_model: anthropic:some-model\n"
            "  llm_api_key: key-of-a-browser-test\n  shop_name: Main Street\n",
        )
        made.writestr("agent.py", f"NAME = 'AGENT_PORT'\n{program}")
        made.writestr("web.py", f"NAME = 'WEB_PORT'\n{program}")
        made.writestr("requirements.txt", "")
    _upload(page, file)
    expect(entry(page, "Keyed")).to_contain_text("Ready")
    expect(entry(page, "Keyed")).to_contain_text("anthropic:some-model")
    assert "key-of-a-browser-test" not in page.content()
    page.get_by_role("link", name="Keyed", exact=True).click()
    heading = page.frame_locator("iframe").get_by_role("heading")
    expect(heading).to_have_text("21 Main Street")
    page.get_by_role("button", name="All apps").click()
    answer = page.request.get(f"{page.url.rstrip('/')}/api/apps")
    assert answer.ok
    assert "key-of-a-browser-test" not in answer.text()
    _delete(page, "Keyed")


@pytest.fixture
def agent_elsewhere(tmp_path: Path) -> Iterator[int]:
    """Run an agent outside the gallery, and return its port."""
    (tmp_path / "agent.py").write_text(AGENT)
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    names = {"AGENT_PORT": str(port), "LLM_MODEL": "elsewhere"}
    process = subprocess.Popen(
        [sys.executable, str(tmp_path / "agent.py")], env=os.environ | names
    )
    try:
        for _ in range(300):
            with socket.socket() as asked:
                if asked.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.1)
        yield port
    finally:
        process.terminate()
        process.wait(timeout=30)


def test_an_agent_that_already_runs_needs_one_file(
    listed: Page, agent_elsewhere: int, tmp_path: Path
) -> None:
    page = listed
    file = tmp_path / "elsewhere.zip"
    with zipfile.ZipFile(file, "w") as made:
        made.writestr(
            "app.yaml",
            f"title: Elsewhere\nagent: http://127.0.0.1:{agent_elsewhere}/\n"
            'colors: {primary: "#0f766e"}\n'
            "headers: {Authorization: Bearer token-of-a-browser-test}\n",
        )
    _upload(page, file)
    expect(entry(page, "Elsewhere")).to_contain_text("Ready")
    page.get_by_role("link", name="Elsewhere", exact=True).click()
    frame = page.frame_locator("iframe")
    frame.get_by_label("Message", exact=True).fill("Who are you?")
    frame.get_by_label("Message", exact=True).press("Enter")
    expect(frame.get_by_text("I am elsewhere")).to_be_visible()
    assert "token-of-a-browser-test" not in frame.locator("html").inner_html()
    page.get_by_role("button", name="All apps").click()
    assert "token-of-a-browser-test" not in page.content()
    _delete(page, "Elsewhere")


def test_a_double_click_and_two_uploads_in_a_row(listed: Page, tmp_path: Path) -> None:
    page = listed
    files = []
    for title in ("First", "Second"):
        file = tmp_path / f"{title}.zip"
        with zipfile.ZipFile(file, "w") as made:
            made.writestr("app.yaml", f"title: {title}\n")
            made.writestr("agent.py", f"NAME = 'AGENT_PORT'\n{PLAIN}")
            made.writestr("web.py", f"NAME = 'WEB_PORT'\n{PLAIN}")
            made.writestr("requirements.txt", "")
        files.append(file)
    _answer_late(page)
    for file in files:
        with page.expect_file_chooser() as chooser:
            page.get_by_role("button", name="Upload").click()
        with page.expect_request_finished(
            lambda request: "/upload/" in request.url, timeout=10_000
        ):
            chooser.value.set_files(file)
    for title in ("First", "Second"):
        expect(entry(page, title)).to_contain_text("Ready")
    page.wait_for_timeout(1500)
    expect(page.get_by_text("The file did not arrive.")).to_have_count(0)

    twice = "(button) => { button.click(); button.click(); }"
    for title in ("First", "Second"):
        name = f"Delete {title}, {title.lower()}"
        page.get_by_role("button", name=name).evaluate(twice)
        question = page.get_by_role("dialog")
        expect(question).to_have_count(1)
        question.get_by_role("button", name="Delete").evaluate(twice)
        expect(page.get_by_text(f"{title} is deleted.")).to_be_visible()
        page.wait_for_timeout(500)
        expect(page.get_by_text(f"{title} is deleted.")).to_be_visible()
        expect(question).to_have_count(0)
        expect(entry(page, title)).to_have_count(0)


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_fits_a_phone(listed: Page, mode: Any) -> None:
    page = listed
    page.emulate_media(color_scheme=mode)
    page.set_viewport_size({"width": 360, "height": 700})

    expect(page.get_by_text("OLLAMA_HOST=0.0.0.0")).to_be_visible()
    width = page.evaluate("document.documentElement.scrollWidth")
    assert width <= 360
