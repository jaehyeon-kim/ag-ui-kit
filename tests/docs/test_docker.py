"""The guide Run in Docker, its Compose file and the example agent of the image. The image itself
is checked by `scripts/check_image.py`, because no test needs Docker."""

import re
from ipaddress import ip_address, ip_network

import pytest
import yaml
from docs_helpers import REPO, load
from pydantic_ai.models.openai import OpenAIChatModel
from typer.main import get_command

from ag_ui_kit import ChatSession, HttpAgent
from ag_ui_kit.cli import app
from ag_ui_kit.client.items import MessageItem
from examples.shop_assistant import agent as shop

GUIDE = (REPO / "docs" / "guides" / "run-in-docker.md").read_text()
IMAGE = (REPO / "docker" / "Dockerfile").read_text()
FILES = REPO / "docs" / "snippets" / "run-in-docker"
COMPOSE = yaml.safe_load((FILES / "compose.yaml").read_text())
serve_shop = load("serve_shop", REPO / "docker" / "serve_shop.py")


def _variables():
    """The variables of `ag-ui-kit serve`, the password included."""
    command = get_command(app).commands["serve"]
    return {p.envvar for p in command.params if p.envvar} | {
        "AG_UI_KIT_PASSWORD",
        "AG_UI_KIT_HEADERS",
    }


def test_the_guide_lists_every_variable():
    rows = set(re.findall(r"^\| `(AG_UI_KIT_\w+)` \|", GUIDE, re.MULTILINE))
    assert rows == _variables()


def test_every_option_has_a_variable():
    options = {
        name
        for p in get_command(app).commands["serve"].params
        for name in p.opts
        if name.startswith("--") and not p.envvar
    }
    assert options <= {"--help"}


def test_the_files_name_only_variables_that_exist():
    used = set(re.findall(r"AG_UI_KIT_\w+", IMAGE + GUIDE + str(COMPOSE)))
    assert used <= _variables()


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


async def test_the_example_agent_says_which_setting_is_missing(monkeypatch):
    import httpx

    monkeypatch.setattr(shop.agent, "_model", serve_shop.choose_model({}))
    transport = httpx.ASGITransport(app=shop.app)
    session = ChatSession(HttpAgent("http://agent/", transport=transport))
    await session.send("Which orders are late?")
    answer = [i.text for i in session.items if isinstance(i, MessageItem)][-1]
    assert "Set `LLM_MODEL`" in answer
    assert serve_shop.DEFAULT_BASE_URL in answer


@pytest.mark.parametrize(
    ("settings", "address"),
    [
        ({}, serve_shop.DEFAULT_BASE_URL),
        ({"LLM_BASE_URL": ""}, serve_shop.DEFAULT_BASE_URL),
        ({"LLM_BASE_URL": "http://models:1234/v1"}, "http://models:1234/v1"),
    ],
)
def test_the_example_agent_asks_the_model_server(settings, address):
    model = serve_shop.choose_model({"LLM_MODEL": "qwen3:4b", **settings})
    assert isinstance(model, OpenAIChatModel)
    assert model.model_name == "qwen3:4b"
    assert model.base_url.rstrip("/") == address
