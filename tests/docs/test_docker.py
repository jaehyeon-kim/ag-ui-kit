"""The pages of Server, their Compose files and the example agent of the image. The image itself
is checked by `scripts/check_image.py`, because no test needs Docker."""

import re
import runpy
from ipaddress import ip_address, ip_network

import pytest
import yaml
from docs_helpers import REPO, app_folder, load
from example_chat import answer, rows, tools
from pydantic_ai.models import infer_model
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.models.ollama import OllamaModel
from scripted_model import scripted_model
from snippet_runs import served
from starlette.testclient import TestClient
from typer.main import get_command

from ag_ui_kit import Card, ChatSession, ComponentRegistry, Table
from ag_ui_kit.cli import app
from ag_ui_kit.client.items import StateItem

GUIDE = "\n".join(
    (REPO / "docs" / "server" / f"{page}.md").read_text(encoding="utf-8")
    for page in ("docker", "gallery", "login-and-https", "settings")
)
IMAGE = (REPO / "docker" / "Dockerfile").read_text()
FILES = REPO / "docs" / "snippets" / "run-in-docker"
COMPOSE = yaml.safe_load((FILES / "compose.yaml").read_text())
shop = load("shop_agent", REPO / "docker" / "shop_agent.py")
serve_shop = load("serve_shop", REPO / "docker" / "serve_shop.py")
script = load("script_of_shop", REPO / "tests" / "docs" / "scripts" / "shop_agent.py")


def _variables():
    """The variables of the two servers and of `ag-ui-kit apps`, the password included."""
    commands = get_command(app).commands
    found = [*commands["serve"].params, *commands["gallery"].params]
    found += commands["apps"].commands["list"].params
    return {p.envvar for p in found if p.envvar} | {
        "AG_UI_KIT_PASSWORD",
        "AG_UI_KIT_HEADERS",
    }


def test_the_guide_lists_every_variable():
    rows = set(re.findall(r"^\| `(AG_UI_KIT_\w+)` \|", GUIDE, re.MULTILINE))
    # The gallery sets this one for an app
    assert rows - {"AG_UI_KIT_GALLERY"} == _variables()


def test_every_option_has_a_variable():
    commands = get_command(app).commands
    options = {
        name
        for p in [*commands["serve"].params, *commands["gallery"].params]
        for name in p.opts
        if name.startswith("--") and not p.envvar
    }
    assert options <= {"--help"}


def test_the_files_name_only_variables_that_exist():
    used = set(re.findall(r"AG_UI_KIT_\w+", IMAGE + GUIDE + str(COMPOSE)))
    # The gallery sets this one for an app
    assert used <= _variables() | {"AG_UI_KIT_GALLERY"}


def test_only_the_compose_file_allows_no_login():
    """The image refuses to start, and the file of the guide publishes to one computer."""
    set_in_image = re.findall(r"^\s*(?:ENV )?(\w+)=", IMAGE, re.MULTILINE)
    assert "AG_UI_KIT_HOST" in set_in_image
    assert "AG_UI_KIT_ALLOW_NO_LOGIN" not in set_in_image
    chat = COMPOSE["services"]["chat"]
    assert chat["environment"]["AG_UI_KIT_ALLOW_NO_LOGIN"] == "true"
    assert chat["ports"] == ["127.0.0.1:8080:8080"]
    assert "ports" not in COMPOSE["services"]["shop-assistant"]


def test_the_guide_combines_whole_files():
    """Each block is a file of its own, because a second `services` in one is refused.
    `scripts/check_image.py` gives the same `.env` to Compose."""
    shown = set(re.findall(r'title="docs/snippets/run-in-docker/([\w.-]+)', GUIDE))
    assert shown == {file.name for file in FILES.iterdir()}
    assert "compose.override.yaml" not in GUIDE
    for name in shown - {"compose.yaml"}:
        assert f"Save this file as `{name}`" in GUIDE
    lines = re.findall(r"^COMPOSE_FILE=(.+)$", GUIDE, re.MULTILINE)
    assert len(lines) == GUIDE.count("\nCOMPOSE_PATH_SEPARATOR=,\n") == 3
    for line in lines:
        first, *others = line.split(",")
        assert first == "compose.yaml"
        assert set(others) <= shown


def test_the_guide_quotes_each_secret():
    """Compose would change a password with a dollar or a number sign."""
    secrets = re.findall(
        r"^(?:AGENT_TOKEN|AG_UI_KIT_PASSWORD|PASSWORD_HASH)=(.*)$", GUIDE, re.MULTILINE
    )
    assert len(secrets) == 3
    assert all(re.fullmatch("'[^']+'", secret) for secret in secrets)


def test_the_chat_trusts_the_network_of_the_guide_only():
    """The image itself trusts nobody who says that a request came over HTTPS."""
    assert "FORWARDED_ALLOW_IPS" not in IMAGE
    proxy = yaml.safe_load((FILES / "proxy.yaml").read_text())
    (network,) = proxy["networks"]["default"]["ipam"]["config"]
    trusted = proxy["services"]["chat"]["environment"]["FORWARDED_ALLOW_IPS"]
    assert trusted == network["subnet"]


def test_the_chat_believes_the_login_proxy_only():
    """Whoever reaches the chat past the proxy could claim to be any user."""
    # `!reset` is a tag of Compose, which takes the ports of the first file away
    text = (FILES / "login-proxy.yaml").read_text()
    assert "ports: !reset []" in text
    files = yaml.safe_load(text.replace("!reset ", ""))
    chat = files["services"]["chat"]["environment"]
    proxy = files["services"]["proxy"]
    assert chat["FORWARDED_ALLOW_IPS"] == (proxy["networks"]["default"]["ipv4_address"])
    assert chat["AG_UI_KIT_ALLOW_NO_LOGIN"] == "false"
    # Docker gives another container the address of the proxy, unless it is out of the range
    (network,) = files["networks"]["default"]["ipam"]["config"]
    address = ip_address(chat["FORWARDED_ALLOW_IPS"])
    assert address in ip_network(network["subnet"])
    assert address not in ip_network(network["ip_range"])
    caddy = (FILES / "Caddyfile").read_text()
    header = chat["AG_UI_KIT_USER_HEADER"]
    assert f"header_up {header} {{http.auth.user.id}}" in caddy
    assert "{$PASSWORD_HASH}" in caddy
    assert "PASSWORD_HASH" in proxy["environment"]


def test_the_example_agent_says_which_setting_is_missing(monkeypatch):
    """The program of the image, up to the start of its server."""
    for name in ("LLM_MODEL", "LLM_BASE_URL", "OLLAMA_BASE_URL"):
        monkeypatch.setenv(name, "")
    started = []
    monkeypatch.setattr("uvicorn.run", lambda app, **_: started.append(app))
    monkeypatch.syspath_prepend(REPO / "docker")
    with app_folder(REPO / "docker"):
        runpy.run_path(str(REPO / "docker" / "serve_shop.py"), run_name="__main__")
    (app,) = started
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        request = {
            "threadId": "t",
            "runId": "r",
            "messages": [{"id": "m", "role": "user", "content": "Which are late?"}],
            "state": {},
            "tools": [],
            "context": [],
            "forwardedProps": {},
        }
        assert "Set `LLM_MODEL`" in client.post("/", json=request).text


@pytest.mark.parametrize(
    ("settings", "model", "address"),
    [
        ({"LLM_MODEL": "ollama:qwen3.5:4b"}, "qwen3.5:4b", serve_shop.DEFAULT_BASE_URL),
        ({"LLM_MODEL": "qwen3:4b"}, "qwen3:4b", serve_shop.DEFAULT_BASE_URL),
        (
            {"LLM_MODEL": "ollama:a", "LLM_BASE_URL": "http://models:1234/v1"},
            "a",
            "http://models:1234/v1",
        ),
    ],
)
def test_the_example_agent_asks_the_model_server(settings, model, address, monkeypatch):
    settings = dict(settings)
    serve_shop.prepare(settings)
    monkeypatch.setenv("OLLAMA_BASE_URL", settings["OLLAMA_BASE_URL"])
    found = infer_model(settings["LLM_MODEL"])
    assert isinstance(found, OllamaModel)
    assert found.model_name == model
    assert found.base_url.rstrip("/") == address


def test_a_cloud_model_keeps_its_name():
    settings = {"LLM_MODEL": "openai:gpt-5"}
    serve_shop.prepare(settings)
    assert settings["LLM_MODEL"] == "openai:gpt-5"


cards = ComponentRegistry()


@cards.state("/orders")
def _orders(orders):
    """Show the numbers and the states of the orders."""
    return Card(
        widgets=[
            Table.from_records(orders, columns={"id": "Order", "status": "Status"})
        ]
    )


@pytest.mark.parametrize("approve", [True, False])
async def test_the_example_agent_cancels_after_approve(approve, monkeypatch):
    """The state that the guides describe changes with the order."""
    monkeypatch.setattr(shop, "ORDERS", shop.start_orders())
    with shop.agent.override(model=scripted_model(script.answer)):
        session = ChatSession(served(shop), cards=cards)
        await session.send("Cancel order 1042")
        assert session.status == "waiting"
        await answer(session, approve=approve)
    end = "cancelled" if approve else "late"
    assert shop.ORDERS[1042].status == end
    (shown,) = [item for item in session.items if isinstance(item, StateItem)]
    assert rows(shown) == [[1041, "late"], [1042, end], [1044, "late"]]
    assert tools(session)[:2] == [
        ("list_orders", "done"),
        ("cancel_order", "done" if approve else "denied"),
    ]


async def test_the_example_agent_answers_in_a_long_conversation():
    """Pydantic AI counts the requests of all of it, and stops at 50 by default."""

    async def fine(messages, info):
        yield "Fine."

    with shop.agent.override(model=FunctionModel(stream_function=fine)):
        session = ChatSession(served(shop))
        for number in range(52):
            await session.send(f"Message {number}")
    assert not [item.text for item in session.items if item.kind == "notice"]
