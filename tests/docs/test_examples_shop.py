"""The Shop Assistant, and the scripted model that every example runs on."""

from datetime import date, timedelta

import httpx
import pytest
from example_chat import answer, click, rows, session_of, tools, widgets
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.models.ollama import OllamaModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from snippet_runs import assert_on_page, screens, served
from starlette.applications import Starlette
from starlette.routing import Route

from ag_ui_kit import ChatSession, HttpAgent, Image, Timeline
from ag_ui_kit.client.items import NoticeItem, StateItem, ToolItem
from ag_ui_kit.terminal import ChatApp
from examples.models import example_model, scripted_model
from examples.shop_assistant import agent as shop
from examples.shop_assistant import cards

QUESTION = "Which orders are late? Cancel order 1042."


@pytest.fixture(autouse=True)
def _orders(monkeypatch):
    """Give each test the orders of the start."""
    monkeypatch.setattr(shop, "ORDERS", shop._orders())
    monkeypatch.setattr(shop, "HISTORY", shop._history())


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


def _newest_card(session, tool):
    """The last call of a tool, which has a card."""
    return [i for i in session.items if isinstance(i, ToolItem) and i.name == tool][-1]


def _titles(item):
    (timeline,) = widgets(item, Timeline)
    return [event.title for event in timeline.events]


async def test_an_order_shows_its_way_and_its_photo():
    session = session_of(shop, cards)
    await session.send("Show order 1039.")
    delivered = _newest_card(session, "get_order")
    assert _titles(delivered)[-1] == "Delivered"
    assert len(widgets(delivered, Image)) == 1
    await session.send("Show order 1042.")
    late = _newest_card(session, "get_order")
    assert _titles(late) == ["Received", "Item not in stock"]
    assert widgets(late, Image) == []
    assert late.card.actions() == []


async def test_the_form_books_a_return():
    session = session_of(shop, cards)
    await session.send("Show order 1039.")
    await click(session, _newest_card(session, "get_order"), "Return this order")
    form = _newest_card(session, "return_form")
    assert [
        box.id for box in form.card.actions() if getattr(box, "required", False)
    ] == [
        "reason",
        "day",
    ]
    (day, tomorrow) = (form.card.actions()[1], date.today() + timedelta(days=1))
    assert day.value == day.min == str(tomorrow)

    note = "Please cancel nothing late, I do not return the box."
    values = {"reason": "Damaged", "day": str(tomorrow), "note": note}
    await click(session, form, "Book the return", values)
    booked = _newest_card(session, "return_order")
    assert _titles(booked)[-1] == f"Return booked for {tomorrow}"
    (timeline,) = widgets(booked, Timeline)
    assert timeline.events[-1].text == f"Damaged: {note}"
    assert shop.ORDERS[1039].status == "return booked"
    assert not any(isinstance(item, StateItem) for item in session.items)
    assert (
        session.messages[-1].content
        == f"The carrier collects order 1039 on {tomorrow}."
    )

    await session.send(f"Return order 1039. Reason: Damaged. Pick-up: {tomorrow}.")
    assert "not delivered" in session.messages[-1].content


async def test_cancel_in_the_form_books_nothing():
    session = session_of(shop, cards)
    await session.send("Return order 1039.")
    form = _newest_card(session, "return_form")
    assert {b.label: b.checks for b in form.card.actions() if b.type == "button"} == {
        "Book the return": True,
        "Cancel": False,
    }
    await click(session, form, "Cancel")
    assert session.messages[-1].content == "I booked no return for order 1039."
    assert shop.ORDERS[1039].status == "delivered"


async def test_a_return_without_the_form_of_this_example():
    """`ag-ui-kit run` opens the same agent, and offers it no tool."""
    session = ChatSession(served(shop))
    await session.send("Return order 1039.")
    assert "Reason: Damaged. Pick-up: " in session.messages[-1].content
    await session.send("Return order 1039. Reason: Damaged. Pick-up: 2020-01-31.")
    assert "Choose a later one" in session.messages[-1].content
    assert shop.ORDERS[1039].status == "delivered"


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
