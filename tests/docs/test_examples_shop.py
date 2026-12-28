"""The Shop Assistant, and the scripted model that every example runs on."""

import httpx
import pytest
from example_chat import answer, rows, session_of, tools
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from snippet_runs import assert_on_page, screens, served
from starlette.applications import Starlette
from starlette.routing import Route

from ag_ui_kit import ChatSession, HttpAgent
from ag_ui_kit.client.items import NoticeItem, StateItem
from ag_ui_kit.terminal import ChatApp
from examples.models import example_model, scripted_model
from examples.shop_assistant import agent as shop
from examples.shop_assistant import cards

QUESTION = "Which orders are late? Cancel order 1042."


@pytest.fixture(autouse=True)
def _orders(monkeypatch):
    """Give each test the orders of the start."""
    monkeypatch.setattr(shop, "ORDERS", shop._orders())


def _table(session):
    (item,) = [item for item in session.items if isinstance(item, StateItem)]
    return {row[0]: row[-1] for row in rows(item)}


async def test_the_table_shows_the_order_as_cancelled_after_approve():
    session = session_of(shop, cards)
    await session.send(QUESTION)
    assert session.status == "waiting"
    assert _table(session) == {1041: "late", 1042: "late", 1044: "late"}

    await answer(session, approve=True)
    assert session.status == "idle"
    assert _table(session) == {1041: "late", 1042: "cancelled", 1044: "late"}
    assert tools(session) == [("list_orders", "done"), ("cancel_order", "done")]
    assert session.messages[-1].content == "Order 1042 is cancelled."


async def test_the_order_stays_after_deny():
    session = session_of(shop, cards)
    await session.send(QUESTION)
    await answer(session, approve=False)
    assert shop.ORDERS[1042].status == "late"
    assert _table(session)[1042] == "late"
    assert ("cancel_order", "denied") in tools(session)
    assert session.messages[-1].content == "I left order 1042 as it is."


@pytest.mark.parametrize("approve", [True, False])
async def test_each_question_to_cancel_is_asked(approve):
    """The answer about one order is not taken for the next one."""
    session = session_of(shop, cards)
    await session.send("Cancel order 1042")
    await answer(session, approve=approve)
    await session.send("Cancel order 1041")
    assert session.status == "waiting"
    await answer(session, approve=True)
    assert session.messages[-1].content == "Order 1041 is cancelled."
    assert shop.ORDERS[1042].status == ("cancelled" if approve else "late")


async def test_an_order_that_does_not_exist():
    session = session_of(shop, cards)
    await session.send("Show order 9999")
    assert "There is no order 9999." in session.messages[-1].content

    await session.send("Cancel order 9999")
    await answer(session, approve=True)
    assert session.status == "idle"
    assert "There is no order 9999." in session.messages[-1].content
    assert not any(isinstance(item, NoticeItem) for item in session.items)


async def test_a_question_without_a_tool_gets_help():
    session = session_of(shop, cards)
    await session.send("Hello")
    assert tools(session) == []
    assert "Ask me which orders are late" in session.messages[-1].content


async def _chat_with(model):
    agent = Agent(model)

    async def run(request):
        return await AGUIAdapter.dispatch_request(request, agent=agent)

    app = Starlette(routes=[Route("/", run, methods=["POST"])])
    transport = httpx.ASGITransport(app, raise_app_exceptions=False)
    session = ChatSession(HttpAgent("http://agent/", transport=transport))
    await session.send("Hello")
    return session


async def test_the_adapter_needs_a_stream_function():
    """The reason that `scripted_model` passes one: the adapter streams the model."""
    whole = FunctionModel(lambda messages, info: ModelResponse(parts=[TextPart("Hi")]))
    session = await _chat_with(whole)
    assert any(isinstance(i, NoticeItem) and i.level == "error" for i in session.items)

    session = await _chat_with(scripted_model(lambda turn: "Hi"))
    assert session.messages[-1].content == "Hi"


def test_ollama_replaces_the_script_when_it_is_named(monkeypatch):
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    assert isinstance(example_model(lambda turn: ""), FunctionModel)
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:4b-instruct")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1")
    model = example_model(lambda turn: "")
    assert isinstance(model, OllamaModel)
    assert model.model_name == "qwen3:4b-instruct"


async def test_the_page_shows_the_end_of_the_chat():
    question = "Which orders are late? Cancel order 1042."
    app = ChatApp(served(shop), cards=cards.cards, suggestions=[question])
    output = (await screens(app, [question, "Approve"]))[-1]
    assert_on_page("examples/shop-assistant.md", "shop-assistant", output)
