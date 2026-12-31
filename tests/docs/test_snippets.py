"""Each example file of a guide runs, and its page shows what it prints or draws."""

import asyncio
import copy
import json
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

import httpx
import psycopg
import pytest
import yaml
from docs_helpers import FENCE, REPO, guide, load, pages
from example_chat import answer, tools
from nicegui import ui
from nicegui.testing import user_simulation
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.test import TestModel
from snippet_runs import (
    SNIPPETS,
    assert_on_page,
    example,
    press,
    run_file,
    screens,
    served,
)
from typer.testing import CliRunner

from ag_ui_kit import (
    A2UI,
    ChatSession,
    HttpAgent,
    Interaction,
    Labels,
    StoreError,
    check_stream,
    web,
)
from ag_ui_kit.cli import app
from ag_ui_kit.client.a2ui import InterfaceError, Interfaces, new_surface
from ag_ui_kit.client.items import ActivityItem, ToolItem
from ag_ui_kit.gallery.settings import read_settings
from ag_ui_kit.gallery.spec import AppError, read_app
from ag_ui_kit.mcp_server import build_server
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.cards.forms import CardBoxes

LATE = "Which orders are late?"
# The buttons that the user presses in the chat of each guide
CHATS = {
    "cards-and-widgets": [LATE, "Chart"],
    "shared-state": [LATE, "Cancel order 1042"],
    "approvals": ["Cancel order 1042.", "Approve"],
    "front-end-tools": ["Print the label of order 1042.", "Approve"],
}


@pytest.mark.parametrize("topic", CHATS)
async def test_the_chat_of_a_guide(topic, monkeypatch, tmp_path):
    module = example(topic)
    if topic == "front-end-tools":
        monkeypatch.setattr(module, "LABELS", tmp_path / "labels.txt")
    shown = await screens(ChatApp(module.agent, **module.options), CHATS[topic])
    if topic == "front-end-tools":
        assert module.LABELS.read_text() == "order 1042\n"
    for number, output in enumerate(shown, 1):
        assert_on_page(guide(topic), f"{topic}-{number}", output)


async def test_the_steps_of_shared_state(monkeypatch):
    module = example("shared-state", "progress")
    monkeypatch.setattr(module.agent, "_delay", 0)
    app = ChatApp(module.agent, **module.options)
    (output,) = await screens(app, ["Send order 1042 again."])
    assert_on_page("guides/agents/shared-state.md", "shared-state-steps", output)


async def test_the_guide_of_approvals_goes_on_after_deny():
    """The denied call has its end, so the next question works."""
    module = example("approvals")
    session = ChatSession(module.agent, cards=module.cards)
    for approve in (False, True):
        await session.send("Cancel order 1042.")
        assert session.status == "waiting"
        await answer(session, approve=approve)
        assert session.status == "idle"
    assert tools(session) == [("cancel_order", "denied"), ("cancel_order", "done")]


async def test_the_guide_of_shared_state_draws_nothing_before_the_orders():
    """The state of the start has no orders, and the function is not called."""
    module = example("shared-state")
    options = module.options
    session = ChatSession(module.agent, cards=options["cards"], state=options["state"])
    await session.start()
    assert session.items == []


@pytest.mark.parametrize("channel", ["web", "terminal"])
def test_the_steps_open_on_both_channels(channel, monkeypatch):
    path = SNIPPETS / "shared-state" / "progress.py"
    assert len(run_file(path, channel, monkeypatch=monkeypatch)) == 1


@pytest.mark.parametrize("channel", ["web", "terminal"])
@pytest.mark.parametrize(
    "topic",
    [*CHATS, "connect-an-agent", "conversations", "attachments", "several-agents"],
)
def test_a_guide_opens_on_both_channels(topic, channel, monkeypatch, tmp_path):
    # One keeps a file in the current folder
    monkeypatch.chdir(tmp_path)
    path = SNIPPETS / topic / "example.py"
    assert len(run_file(path, channel, monkeypatch=monkeypatch)) == 1


@pytest.mark.parametrize("channel", ["web", "terminal"])
@pytest.mark.parametrize("name", ["settings", "usage"])
def test_an_option_of_both_channels_opens_on_both(name, channel, monkeypatch):
    path = SNIPPETS / "web-channel" / f"{name}.py"
    assert len(run_file(path, channel, monkeypatch=monkeypatch)) == 1


async def test_the_agent_answers_with_the_model_of_the_settings():
    """The choice of the user reaches the agent, and the fixed value goes along."""
    options = example("web-channel", "settings").options
    options = {name: options[name] for name in ("settings", "forwarded_props")}
    agent = served(example("web-channel", "settings_agent"))
    session = ChatSession(agent, **options)
    await session.send(LATE)
    assert session.items[-1].text == "Orders 1041 and 1042."
    # `include_usage` lets the agent report its tokens
    assert session.usage.total_tokens
    await session.set_settings({"model": "large-model", "short": False})
    await session.send(LATE)
    assert session.items[-1].text == "Orders 1041 and 1042 are late."
    scripted = example("web-channel", "settings").agent
    session = ChatSession(scripted, **options)
    await session.set_settings({"model": "large-model", "short": True})
    await session.send(LATE)
    shown = session.items[-1].text
    assert shown == "A short answer from **large-model** for Main Street."


async def test_the_tokens_of_a_user_are_counted():
    module = example("web-channel", "usage")
    session = ChatSession(module.agent, on_usage=module.options["on_usage"], user="ann")
    await session.send(LATE)
    await session.send(LATE)
    assert module.TOKENS == {"ann": 2 * 1204}


async def test_the_inspector_shows_the_tokens_of_the_page():
    session = ChatSession(example("inspector").agent, inspector=True)
    await session.send(LATE)
    labels = Labels()
    lines = labels.usage_of_models(session.inspector.runs[-1].usage)
    total = labels.usage(session.usage)
    lines.append(labels.inspector_conversation.format(count=total))
    assert_on_page("guides/debug-and-test/inspector.md", "tokens", "\n".join(lines))


def test_ask_prints_the_answer_of_the_page(monkeypatch):
    """The command asks the agent of First Chat, over HTTP."""
    transport = httpx.ASGITransport(app=example("getting-started", "agent").app)
    monkeypatch.setattr(
        HttpAgent, "_client", lambda self: httpx.AsyncClient(transport=transport)
    )
    result = CliRunner().invoke(app, ["ask", "http://127.0.0.1:8000", LATE])
    assert result.exit_code == 0
    assert_on_page("cli/ask.md", "ask", result.stdout.rstrip())


@pytest.mark.parametrize(
    "file",
    [
        "docs/snippets/getting-started/web.py",
        "docs/snippets/getting-started/terminal.py",
        "docs/snippets/connect-an-agent/http_agent.py",
        "docs/snippets/cards-and-widgets/action.py",
        "docs/snippets/conversations/users.py",
        "docs/snippets/conversations/own_store.py",
        "docs/snippets/agent-interfaces/example.py",
        "docs/snippets/widget-catalog/example.py",
        "docs/snippets/cards-and-widgets/own_widget.py",
        "docs/snippets/agent-pages/example.py",
        "docs/snippets/agent-pages/packing.py",
        "docs/snippets/inspector/example.py",
        "docs/snippets/several-agents/headers.py",
        "docs/snippets/terminal-channel/example.py",
        "docs/snippets/terminal-channel/own_app.py",
        "docs/snippets/terminal-channel/own_style.py",
        "docs/snippets/web-channel/example.py",
        "docs/snippets/gallery/invoices/web.py",
        "docs/snippets/theme-and-layout/example.py",
        "docs/snippets/web-channel/answers.py",
        "docs/snippets/web-channel/commands.py",
        "docs/snippets/web-channel/voice.py",
        "docs/snippets/web-channel/users.py",
        "examples/support_desk/web.py",
        "examples/support_desk/terminal.py",
        "examples/warehouse_operations/web.py",
        "examples/warehouse_operations/terminal.py",
        "examples/delivery_dispatch/web.py",
        "examples/delivery_dispatch/terminal.py",
    ],
)
def test_a_file_opens_its_chat(file, monkeypatch, tmp_path):
    # Some keep a file in the current folder
    monkeypatch.chdir(tmp_path)
    # The examples look for their tables before they open
    monkeypatch.setattr(psycopg, "connect", MagicMock())
    assert len(run_file(REPO / file, monkeypatch=monkeypatch)) == 1


@pytest.mark.parametrize("channel", ["web", "terminal"])
@pytest.mark.parametrize(
    "file",
    [
        "connect-an-agent/renewed_token.py",
        "approvals/agent_card.py",
        "approvals/mcp_tools.py",
        "catalog-functions/example.py",
        "catalog-functions/agent_function.py",
    ],
)
def test_a_part_of_a_guide_opens_on_both_channels(file, channel, monkeypatch):
    assert len(run_file(SNIPPETS / file, channel, monkeypatch=monkeypatch)) == 1


async def test_a_token_is_renewed_before_it_ends(monkeypatch):
    """Two requests share a token, and the third gets a new one."""
    module = example("connect-an-agent", "renewed_token")
    tokens = iter(
        [{"text": "one", "ends": time.time() + 600}, {"text": "two", "ends": 0}]
    )
    users, sent = [], []

    async def fetch(user):
        users.append(user)
        return next(tokens)

    def answered(request):
        sent.append(request.headers["authorization"])
        return httpx.Response(401)

    monkeypatch.setattr(module, "fetch_token", fetch)
    monkeypatch.setattr(
        HttpAgent,
        "_client",
        lambda self: httpx.AsyncClient(transport=httpx.MockTransport(answered)),
    )
    session = ChatSession(
        "http://127.0.0.1:8000", headers=module.options["headers"], user="ann"
    )
    await session.send(LATE)
    await session.send(LATE)
    module.TOKENS["ann"]["ends"] = time.time() + 5
    await session.send(LATE)
    assert sent == ["Bearer one", "Bearer one", "Bearer two"]
    assert users == ["ann", "ann"]


async def test_a_card_of_the_agent_answers_its_question():
    """A button picks the refund, and another one keeps the order."""
    module = example("approvals", "agent_card")
    last = []
    for button in ("Voucher", "Keep the order"):
        app = ChatApp(served(module), **module.options)
        asked, answered = await screens(app, ["Cancel order 1042.", button])
        assert "Order 1042 cost $48." in asked
        last.append(answered)
    assert "Order 1042 is cancelled. The refund goes to a voucher." in last[0]
    assert "is cancelled" not in last[1]


@pytest.mark.parametrize("approve", [True, False])
async def test_the_tools_of_an_mcp_server_ask_first(approve, monkeypatch):
    """The stock is read at once, and pieces are ordered only after Approve."""
    module = example("approvals", "mcp_tools")
    monkeypatch.setitem(module.STOCK, "Wool scarf", 2)
    session = ChatSession(served(module), cards=module.cards)
    await session.send("Do we have enough wool scarves?")
    assert session.status == "waiting"
    assert tools(session)[0] == ("read_stock", "done")
    assert session.state == {"stock": {"Wool scarf": 2, "Rain jacket": 14}}
    await answer(session, approve=approve)
    assert module.STOCK["Wool scarf"] == (22 if approve else 2)
    assert session.state["stock"]["Wool scarf"] == module.STOCK["Wool scarf"]
    end = "I ordered 20 wool scarves." if approve else "I ordered nothing."
    assert session.messages[-1].content == end


async def test_a_card_calls_the_functions_of_the_application():
    """The stock is worked out again after an order, which the shelf has to have space for."""
    module = example("catalog-functions")
    session = ChatSession(module.agent, a2ui=module.options["a2ui"])
    await session.send("Show the scarves.")

    def card():
        found = [i for i in session.items if getattr(i, "card", None) is not None]
        return found[-1]

    _, stock, count, order = card().card.widgets
    assert stock.items[0].value == 4
    for pieces, now in ((50, 4), (30, 34)):
        click = Interaction(
            item_id=card().id, widget_id=order.id, values={count.id: pieces}
        )
        await session.interact(click)
        assert module.SHELVES["scarf"] == now
        assert card().card.widgets[1].items[0].value == now
    assert "Ordered 30 pieces. The new stock is 34." in card().card.model_dump_json()


async def test_the_agent_calls_a_function_of_the_application():
    module = example("catalog-functions")
    session = ChatSession(module.agent, a2ui=module.options["a2ui"])
    await session.send("How many cups are there?")
    assert session.items[-1].text == "There are **31 cups** in the warehouse."


async def test_a_card_calls_the_functions_of_the_agent():
    module = example("catalog-functions", "agent_function")
    app = ChatApp(module.agent, **module.options)
    shown, reserved = await screens(app, ["Show the scarf.", "Reserve one"])
    assert "$48" in shown
    assert "One scarf is reserved until Friday." in reserved


async def test_the_page_of_the_packing_tells_the_agent():
    """The text of the page goes along with the next message, and its state is kept."""
    module = example("agent-pages", "packing")
    session = ChatSession(module.agent, apps=module.options["apps"])
    await session.send("Pack order 1042.")
    (item,) = (item for item in session.items if session.is_page(item))
    page = await session.open_page(item)
    for method in (
        "ui/update-model-context",
        "ui/set-view-state",
        "ui/download-file",
        "ui/request-display-mode",
    ):
        assert method in page.html
    text = {"type": "text", "text": "Packed: Tea cup"}
    session.set_page_context(item, {"content": [text]})
    await session.save_page_state(item, {"state": {"packed": ["Tea cup"]}})
    await session.send("What is packed?")
    assert "Packed: Tea cup" in session.items[-1].text
    assert item.view_state == {"packed": ["Tea cup"]}


async def test_a_failed_call_shows_the_reason_and_no_card():
    module = example("chat-components", "failed_call")
    session = ChatSession(module.agent, cards=module.options.get("cards"))
    await session.send(LATE)
    (call,) = (item for item in session.items if isinstance(item, ToolItem))
    assert (call.status, call.card) == ("failed", None)
    assert call.text == "The order service does not answer."


async def test_a_store_of_ones_own():
    """It does each step of the list, and refuses a change that somebody else overtook."""
    module = example("conversations", "own_store")
    store = module.MemoryStore()
    session = ChatSession(module.agent, conversations=store, user="ann")
    for text in ("Which orders are late?", "What sold best?"):
        await session.send(text)
        await session.new()
    late, sold = "Which orders are late?", "What sold best?"

    async def titles(**options):
        return [entry.title for entry in await session.list_conversations(**options)]

    assert await titles() == [sold, late]
    assert await titles(limit=1) == [sold]
    assert await titles(search="1042 LATE?") == [late]
    first = (await session.list_conversations())[-1].id
    await session.pin(first)
    assert await titles() == [late, sold]
    await session.rename(first, " Late ")
    await session.open(first)
    await session.send("And now?")
    assert await titles() == ["Late", sold]
    assert "And now?" in (await session.export(first)).text
    await session.branch(session.items[-1].id)
    assert len(await titles()) == 3
    revision, content = store.load("ann", first)
    assert store.load("ann", first, after=revision) is None
    assert not store.save("ann", first, content, revision=revision - 1)
    assert store.list_conversations("bob") == []
    with pytest.raises(StoreError):
        store.pin("bob", first)
    await session.delete_all()
    assert await titles() == []


async def test_a_rating_finds_the_trace_of_its_answer(monkeypatch):
    """The agent and the chat make the same id. The package langfuse is a stand-in here,
    which takes what its version 5 takes."""
    traces, scores = [], []

    class Langfuse:
        def create_trace_id(self, *, seed):
            return f"trace of {seed}"

        @contextmanager
        def start_as_current_observation(self, *, name, trace_context):
            traces.append(trace_context["trace_id"])
            yield

        def create_score(self, **score):
            scores.append(score)

    stand_in = ModuleType("langfuse")
    stand_in.get_client = Langfuse
    monkeypatch.setitem(sys.modules, "langfuse", stand_in)
    monkeypatch.setattr("pydantic_ai.Agent.instrument_all", lambda: None)
    chat = example("web-channel", "langfuse_chat")
    agent = served(example("web-channel", "langfuse_agent"))
    session = ChatSession(agent, on_rating=chat.rated)
    await session.send("Which orders are late?")
    answer = session.items[-1]
    assert answer.text == "Orders 1041 and 1042 are late."
    await session.rate(answer.id, "down", "Order 1044 is missing.")
    await session.rate(answer.id, None)
    assert [score["trace_id"] for score in scores] == traces * 2
    shown = [(score["value"], score["comment"]) for score in scores]
    assert shown == [("bad", "Order 1044 is missing."), ("taken back", None)]
    assert len({(score["score_id"], score["timestamp"]) for score in scores}) == 1


async def test_each_user_sends_their_own_token(monkeypatch):
    sent = []
    monkeypatch.setattr(
        web, "chat", lambda *_, headers, **options: sent.append(headers)
    )
    async with user_simulation(main_file=SNIPPETS / "web-channel" / "users.py") as user:
        await user.open("/")
        await user.should_see("Log in")
        assert sent == []
        user.find(ui.input).type("token-of-ann")
        user.find(ui.button).click()
        async with asyncio.timeout(5):
            while not sent:
                await asyncio.sleep(0.02)
    assert sent == [{"Authorization": "Bearer token-of-ann"}]


async def test_the_app_of_the_gallery(monkeypatch, tmp_path):
    """The gallery takes its folder once the reader has written a model, and the agent has
    this model."""
    folder = SNIPPETS / "gallery" / "invoices"
    with pytest.raises(AppError, match="llm_model is a placeholder"):
        read_app(folder)
    copied = shutil.copytree(folder, tmp_path / "invoices")
    file = copied / "app.yaml"
    text = file.read_text(encoding="utf-8")
    assert text.count("<provider>:<model>") == 1
    text = text.replace("<provider>:<model>", "ollama:qwen3.5:4b")
    file.write_text(text, encoding="utf-8")
    spec = read_app(copied)
    assert not spec.is_agent_elsewhere
    for name, value in spec.env.items():
        monkeypatch.setenv(name, value.get_secret_value())
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:1/v1")
    module = example("gallery", "invoices/agent")
    assert module.agent.model.model_name == "qwen3.5:4b"
    session = ChatSession(served(module))
    with module.agent.override(model=TestModel()):
        await session.send("Which invoices are late?")
    assert tools(session) == [("unpaid_invoices", "done")]


def test_the_connected_agent_of_the_gallery():
    """One file is enough for an agent that already runs."""
    folder = SNIPPETS / "gallery" / "order-assistant"
    assert [file.name for file in folder.iterdir()] == ["app.yaml"]
    spec = read_app(folder)
    assert spec.is_agent_elsewhere
    assert not spec.has_own_chat


def test_the_change_to_0_7_0(tmp_path):
    """The Changelog shows a file that is refused now, and one that is taken."""
    for name in ("agent.py", "web.py", "requirements.txt"):
        (tmp_path / name).touch()
    for name in ("before", "after"):
        file = SNIPPETS / "gallery" / "upgrading" / f"{name}.yaml"
        shutil.copy(file, tmp_path / "app.yaml")
        if name == "before":
            with pytest.raises(AppError, match="llm_model") as refused:
                read_app(tmp_path)
            assert "variables: write each variable under env" in str(refused.value)
    spec = read_app(tmp_path)
    assert spec.api_key == "the-key"
    assert set(spec.env) == {"LLM_MODEL", "LLM_API_KEY", "INVOICE_DB"}


def test_the_settings_of_the_gallery():
    """Compose gives the file of the page to the gallery, which takes it."""
    settings = read_settings(SNIPPETS / "gallery" / "gallery.yaml")
    assert settings.title == "Apps of the Shop"
    assert settings.passwords["user"] == "password"
    compose = yaml.safe_load((SNIPPETS / "gallery" / "compose.yaml").read_text())
    gallery = compose["services"]["gallery"]
    assert gallery["command"].endswith("--config /run/gallery.yaml")
    assert "./gallery.yaml:/run/gallery.yaml:ro" in gallery["volumes"]


async def test_getting_started():
    agent = served(example("getting-started", "agent"))
    app = ChatApp(agent, title="Shop Assistant", suggestions=[LATE])
    (output,) = await screens(app, [LATE])
    assert_on_page("get-started/first-chat.md", "getting-started", output)


@pytest.mark.parametrize("token", [True, False])
async def test_connect_an_agent(token):
    module = example("connect-an-agent")
    options = module.options | {"suggestions": [LATE]}
    headers = options.pop("headers")
    app = ChatApp(served(module, headers if token else None), **options)
    (output,) = await screens(app, [LATE])
    name = "connect-answer" if token else "connect-refused"
    assert_on_page("guides/agents/connect-an-agent.md", name, output)


async def test_an_interface_made_by_the_agent():
    """The scripted agent and the one with Pydantic AI show and take the same form."""
    for agent in (
        example("agent-interfaces").agent,
        served(example("agent-interfaces", "agent")),
    ):
        session = ChatSession(agent, a2ui=A2UI())
        await session.send("I want to return order 1042.")
        (form,) = (item for item in session.items if isinstance(item, ActivityItem))
        _, tabs = form.card.widgets
        (inputs, (chart,)) = (tab.widgets for tab in tabs.tabs)
        kinds = [widget.type for widget in inputs]
        assert kinds == ["select", "date_input", "input", "button"]
        assert chart.type == "bar_chart"
        note, send = inputs[2].id, inputs[3].id
        await session.interact(Interaction(item_id=form.id, widget_id=send))
        assert "Write a few words." in form.card.model_dump_json()
        values = {note: "The box is wet"}
        await session.interact(
            Interaction(item_id=form.id, widget_id=send, values=values)
        )
        assert session.items[-1].text.startswith("Thank you.")


async def test_a_card_that_the_agent_writes_with_the_catalog():
    """The slider's answer comes back, and the page shows what a mistake gives."""
    module = example("widget-catalog")
    session = ChatSession(module.agent, a2ui=module.interfaces)
    await session.send("How many packers do we need tomorrow?")
    (card,) = (item for item in session.items if isinstance(item, ActivityItem))
    kinds = [widget.type for widget in card.card.widgets]
    assert kinds == ["header", "bar_chart", "slider", "button"]
    packers, plan = card.card.widgets[2].id, card.card.widgets[3].id
    click = Interaction(item_id=card.id, widget_id=plan, values={packers: 4})
    await session.interact(click)
    assert session.items[-1].text == "I planned **4 packers** for tomorrow."

    broken = copy.deepcopy(module.COMPONENTS)
    broken[2]["series"][0]["values"] = [18, "9 min", 7]
    shown = Interfaces(module.interfaces, Labels())
    shown.apply(new_surface("shift", broken, module.DATA, module.catalog))
    with pytest.raises(InterfaceError) as refused:
        shown.draw()
    refusal = (SNIPPETS / "widget-catalog" / "refusal.txt").read_text().strip()
    assert refusal in str(refused.value)


async def test_a_widget_of_the_application():
    """The web draws the shelves, and the terminal shows the text of the widget."""
    module = example("cards-and-widgets", "own_widget")
    app = ChatApp(module.agent, cards=module.cards, suggestions=["Where is space?"])
    (output,) = await screens(app, ["Where is space?"])
    assert "Free: A2, B1" in output
    file = SNIPPETS / "cards-and-widgets" / "own_widget.py"
    async with user_simulation(main_file=file) as user:
        await user.open("/")
        await user.should_see("Where is space?", retries=100)
        user.find("Where is space?").click()
        await user.should_see("A1 full", retries=100)


@pytest.mark.parametrize("name", ["example", "agent"])
async def test_the_page_of_an_mcp_server(name):
    """Both agents show the page, which reads the server and calls its tool."""
    module = example("agent-pages", name)
    agent = served(module) if name == "agent" else module.agent
    session = ChatSession(agent, apps=example("agent-pages").apps)
    await session.send("Where is order 1042?")
    (item,) = (item for item in session.items if session.is_page(item))
    page = await session.open_page(item)
    assert page.is_app
    assert "ui/initialize" in page.html
    assert page.arguments == {"order": 1042}
    assert page.result["structuredContent"]["place"]
    result = await session.call_page_tool(item, "track_parcel", {"order": 1042})
    assert result["structuredContent"]["step"] > 1


def test_the_inspector_saves_the_events(tmp_path):
    command = [sys.executable, str(SNIPPETS / "inspector" / "save.py")]
    done = subprocess.run(
        command, cwd=tmp_path, capture_output=True, text=True, timeout=120, check=True
    )
    assert "events, finished" in done.stdout
    (file,) = tmp_path.glob("events-*.sse")
    assert check_stream(file.read_text(encoding="utf-8")).valid


async def test_the_second_answer_of_the_inspector_breaks_a_rule():
    session = ChatSession(example("inspector").agent, inspector=True)
    for _ in range(2):
        await session.send("Go")
    run = session.inspector.runs[-1]
    (_, problem) = check_stream(run.as_stream()).errors
    assert run.end == "failed"
    assert problem.message.startswith("the stream ended")


def test_the_agent_as_an_object():
    assert example("connect-an-agent", "http_agent").agent is not None


async def test_the_terminal_channel():
    module = example("terminal-channel")
    question = "When does the carrier come?"
    app = ChatApp(module.agent, components=module.components, suggestions=[question])
    (output,) = await screens(app, [question])
    assert_on_page(
        "guides/chat-features/terminal-channel.md", "terminal-channel", output
    )


async def test_a_key_of_a_subclass():
    module = example("terminal-channel", "own_app")
    app = module.ShopApp(module.agent)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("f2")
        answer = "Orders 1041, 1042 and 1044 are late."
        async with asyncio.timeout(60):
            while [m.content for m in app.session.messages][-1:] != [answer]:
                await pilot.pause(0.02)


async def test_an_action_saves_the_note():
    module = example("cards-and-widgets", "action")
    app = ChatApp(module.agent, **module.options)
    async with app.run_test(size=(80, 40)):
        await press(app, "Show order 1042.")
        app.query_one("#conversation Input").value = "Call first"
        app.query_one(CardBoxes).choose("The customer called")
        await press(app, "Save")
    answers = {"reason": "The customer called", "note": "Call first", "day": None}
    assert module.NOTES == {1042: answers}
    assert "I saved a note on order 1042." in [m.content for m in app.session.messages]


def _run(*command, code=0):
    done = subprocess.run(
        command,
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == code, done.stdout + done.stderr
    return done.stdout


def test_how_it_works():
    output = _run(sys.executable, "docs/snippets/how-it-works/example.py")
    assert_on_page("how-it-works.md", "how-it-works", output)


def test_the_tests_of_the_guide_pass():
    path = "docs/snippets/test-an-interface/test_orders.py"
    output = _run(sys.executable, "-m", "pytest", path, "-q", "-p", "no:cacheprovider")
    assert "3 passed" in output


@pytest.mark.parametrize(
    ("page", "name", "file"),
    [
        ("cards-and-widgets", "validate", "card.json"),
        ("test-an-interface", "check", "broken.sse"),
    ],
)
def test_a_command_finds_the_mistake(page, name, file):
    command = Path(sys.executable).with_name("ag-ui-kit")
    output = _run(str(command), name, f"docs/snippets/{page}/{file}", code=1)
    assert_on_page(guide(page), name, output)


async def test_the_mcp_server_returns_what_the_page_shows(monkeypatch):
    monkeypatch.chdir(REPO)
    toolset = MCPToolset(build_server(allow_changes=False))
    file = "docs/snippets/cards-and-widgets/card.json"
    async with toolset:
        result = await toolset.direct_call_tool("validate_card", {"file": file})
    assert_on_page("ai/mcp-server.md", "validate-card", json.dumps(result, indent=2))


def test_each_file_of_the_guides_is_on_a_page():
    generated = load("widget_pages", REPO / "scripts" / "widget_pages.py").pages()
    shown = "".join([*(page.read_text() for page in pages()), *generated.values()])
    files = [p for p in SNIPPETS.rglob("*.*") if p.is_file() and p.suffix != ".pyc"]
    # What opens the examples of the widgets and of the parts of the chat
    files = [path for path in files if path.stem not in {"show", "open_chat"}]
    names = [str(path.relative_to(REPO)) for path in files]
    assert [name for name in names if name not in shown] == []


def test_each_output_has_a_run():
    """A new output on a page needs a test that makes it."""
    counts = {}
    for page in pages():
        blocks = FENCE.findall(page.read_text())
        # A requirements.txt is a file, not an output
        if count := sum(
            language == "text" and "requirements.txt" not in "".join(rest)
            for language, *rest in blocks
        ):
            counts[page.relative_to(REPO / "docs").as_posix()] = count
    assert counts == {
        "ai/mcp-server.md": 1,
        "cli/ask.md": 1,
        "examples/run-without-the-gallery.md": 1,
        "get-started/first-chat.md": 1,
        "guides/agents/approvals.md": 2,
        "guides/results-and-interfaces/cards-and-widgets.md": 3,
        "guides/agents/connect-an-agent.md": 2,
        "guides/agents/front-end-tools.md": 2,
        "guides/debug-and-test/inspector.md": 1,
        "guides/agents/shared-state.md": 3,
        "guides/chat-features/terminal-channel.md": 1,
        "guides/debug-and-test/test-an-interface.md": 3,
        "guides/results-and-interfaces/widget-catalog.md": 1,
        "how-it-works.md": 1,
    }


def test_the_readme_shows_outputs_of_the_pages():
    shown = "".join(page.read_text() for page in pages())
    for language, _, body in FENCE.findall((REPO / "README.md").read_text()):
        if language == "text":
            lines = [line for line in body.splitlines() if "Approve" not in line]
            assert "\n".join(lines) in shown
