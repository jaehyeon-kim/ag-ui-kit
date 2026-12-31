"""The Support Desk, on a stand-in for its database and with fixed answers for its model."""

import asyncio
import base64
import io
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
import scripted_model
from ag_ui.core import (
    EventType,
    ReasoningMessageContentEvent,
    RunErrorEvent,
    RunStartedEvent,
    TextMessageContentEvent,
)
from docs_helpers import app_folder, example_app, load
from example_chat import answer, click, rows, widgets
from nicegui import app, ui
from nicegui.testing.user_simulation import user_simulation
from PIL import Image as Picture
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from snippet_runs import assert_on_page, screens
from support_desk_database import filled

from ag_ui_kit import (
    AgUiKitError,
    Attachment,
    BarChart,
    Button,
    Carousel,
    ChatSession,
    Gallery,
    Header,
    HttpAgent,
    Image,
    Markdown,
    PasswordInput,
    Rating,
    Section,
    Select,
    Text,
    TimelineEvent,
)
from ag_ui_kit.client.items import ApprovalItem, NoticeItem, ToolItem
from ag_ui_kit.models import Timeline
from ag_ui_kit.models.card import walk
from ag_ui_kit.terminal import ChatApp

APP = example_app("support_desk")
desk, database, chat = APP.agent, APP.database, APP.chat
ANA = "ana@example.com"
OPTIONS = chat.options_for("user")


@pytest.fixture(autouse=True)
def _desk(monkeypatch, tmp_path):
    """Give each test the database after the simulated run."""
    monkeypatch.setattr(database, "_opened", filled(tmp_path / "desk.db"))
    database.prepare()


def _query(text):
    with database._opened() as db:
        return [tuple(row.values()) for row in db.execute(text)]


def _agent(headers=None):
    """The endpoint of the example, without a network."""
    given = OPTIONS["headers"] if headers is None else headers
    transport = httpx.ASGITransport(desk.app)
    return HttpAgent("http://agent/", transport=transport, headers=given)


def _session():
    left_out = ("title", "suggestions", "headers")
    given = {name: value for name, value in OPTIONS.items() if name not in left_out}
    return ChatSession(_agent(), **given)


def _newest(session, tool):
    return [i for i in session.items if isinstance(i, ToolItem) and i.name == tool][-1]


def _with(session, label):
    """The newest item with a button of this name."""
    found = [i for i in session.items if i.card and _has(i, label)]
    return found[-1]


def _has(item, label):
    return any(button.label == label for button in widgets(item, Button))


def _picture(colour="brown"):
    file = io.BytesIO()
    Picture.new("RGB", (4, 4), colour).save(file, "PNG")
    return Attachment(name="scarf.png", media_type="image/png", data=file.getvalue())


async def test_a_customer_sees_the_orders_that_have_not_arrived():
    session = _session()
    await session.send("Where is my order?")
    shown = rows(_newest(session, "my_orders"))
    assert [row[0] for row in shown] == ["Linen shirt", "Linen shirt"]
    assert [row[2] for row in shown] == ["being packed", "late"]
    assert "it is late" in session.messages[-1].content


async def test_another_customer_sees_none_of_it():
    """The email of the login decides, and no message can name another one."""
    assert {o["customer"] for o in database.orders_of(ANA)} == {"Ana Souza"}
    with pytest.raises(ValueError, match="This customer has no order 1021"):
        database.read_order("oskar@example.com", 1021)
    for change in (
        lambda: database.cancel("oskar@example.com", 1021),
        lambda: database.refund("oskar@example.com", 1008, "keep", "Damaged"),
        lambda: database.swap("oskar@example.com", 1008, "Tea set"),
        lambda: database.keep_photos("oskar@example.com", 1008, []),
        lambda: database.review("oskar@example.com", 1008, 1, []),
    ):
        with pytest.raises(ValueError, match="This customer has no order"):
            change()


async def test_the_agent_needs_a_customer():
    transport = httpx.ASGITransport(desk.app)
    async with httpx.AsyncClient(transport=transport) as client:
        assert (await client.post("http://agent/", json={})).status_code == 401


async def test_the_agent_keeps_the_conversations_and_orders_of_customers_apart():
    ana = _session()
    await ana.send("Where is my order?")
    left_out = ("title", "suggestions", "headers")
    given = {name: value for name, value in OPTIONS.items() if name not in left_out}
    agent = _agent({"X-Customer": "oskar@example.com"})
    oskar = ChatSession(agent, **given)
    oskar.thread_id = ana.thread_id
    form = {"order_id": 1008, "choice": "return", "reason": "Damaged"}
    for text in (
        "Where is my order?",
        "A2UI user action:\n" + json.dumps({"name": "refund", "context": form}),
    ):
        await oskar.send(text)
        assert "1021" not in repr(oskar.items)
    assert _query("SELECT * FROM support_desk.refunds") == []


async def test_the_customer_does_not_see_what_the_model_thinks():
    async def events():
        yield RunStartedEvent(thread_id="t", run_id="r")
        yield ReasoningMessageContentEvent(message_id="m", delta="A difficult one")
        yield TextMessageContentEvent(message_id="m", delta="Hello")
        yield RunErrorEvent(message="qwen3.5:4b not found")

    left = [event async for event in desk.for_customers(events())]
    kept = [EventType.RUN_STARTED, EventType.TEXT_MESSAGE_CONTENT, EventType.RUN_ERROR]
    assert [event.type for event in left] == kept
    assert "try again" in left[-1].message
    assert "qwen" not in left[-1].message


@pytest.mark.parametrize("approve", [True, False])
async def test_an_order_is_cancelled_after_the_customer_confirms(approve):
    session = _session()
    await session.send("I ordered the shirt twice. Can I still cancel the second one?")
    assert session.status == "waiting"
    (question,) = [i for i in session.items if isinstance(i, ApprovalItem)]
    assert widgets(question, Header)[0].text == "Cancel the linen shirt?"
    await answer(session, approve)
    order = database.read_order(ANA, 1021)
    assert order["status"] == ("cancelled" if approve else "being packed")
    assert order["refunded"] == (52 if approve else 0)


async def test_an_order_that_has_left_the_shop_is_not_cancelled():
    session = _session()
    await session.send("Please cancel order 1020.")
    assert not any(isinstance(item, ApprovalItem) for item in session.items)
    with pytest.raises(ValueError, match="1020 is on its way"):
        database.cancel(ANA, 1020)


async def _send_form(session, answers):
    form = _with(session, "Send")
    ids = {w.label: w.id for w in _boxes(form)}
    values = {ids[label]: value for label, value in answers.items()}
    await click(session, form, "Send", values)


def _boxes(item):
    found = [place.widget for place in walk(item.card.widgets)]
    return [w for w in found if hasattr(w, "label") and not isinstance(w, Button)]


@pytest.mark.parametrize(("choice", "dollars"), [("return", 48), ("keep", 24)])
async def test_the_form_pays_back_what_the_customer_chose(choice, dollars):
    session = _session()
    await session.send("My scarf arrived with a hole in it.")
    answers = {
        "What is wrong?": "Damaged",
        "What would you like?": choice,
        "I agree to the rules for returns": True,
    }
    (_, choices) = widgets(_with(session, "Send"), Select)
    labels = [option.label for option in choices.options]
    assert labels == ["Return it and get $48.00 back", "Keep it and get $24.00 back"]
    await _send_form(session, answers)
    assert database.read_order(ANA, 1008)["refunded"] == dollars
    assert _query("SELECT order_id, cents, reason FROM support_desk.refunds") == [
        ("1008", dollars * 100, "Damaged")
    ]


async def test_the_form_is_not_sent_without_the_rules():
    session = _session()
    await session.send("My scarf arrived with a hole in it.")
    answers = {"What is wrong?": "Damaged", "What would you like?": "keep"}
    await _send_form(session, answers)
    assert "We need this answer." in repr(_with(session, "Send").card)
    assert _query("SELECT * FROM support_desk.refunds") == []


def _eager(name, given):
    """A model that calls a tool too early."""
    call = scripted_model.Call(name, given)
    return scripted_model.scripted_model(lambda t: "Done." if t.results else [call])


async def test_the_model_pays_nothing_back_without_the_form():
    session = _session()
    with desk.agent.override(model=_eager("refund_order", {})):
        await session.send("Pay me everything back.")
    assert _query("SELECT * FROM support_desk.refunds") == []


async def test_a_run_has_an_end_and_a_long_conversation_goes_on(monkeypatch):
    monkeypatch.setattr(desk, "MOST_REQUESTS", 3)
    session = _session()
    for _ in range(4):
        await session.send("Where is my order?")
    assert not any(isinstance(item, NoticeItem) for item in session.items)
    call = [scripted_model.Call("my_orders")]
    with desk.agent.override(model=scripted_model.scripted_model(lambda _: call)):
        await session.send("Where is my order?")
    assert "try again" in repr(session.items[-1])


async def test_the_model_chooses_no_item_for_the_customer():
    session = _session()
    given = {"order_id": 1008, "item": "Tea set"}
    with desk.agent.override(model=_eager("swap_order", given)):
        await session.send("Can I swap it for something else?")
        # "Instead" holds the letters of "tea", and is no choice
        await session.send("Can I get something settled instead?")
        assert not any(isinstance(item, ApprovalItem) for item in session.items)
        await session.send("The tea set, please.")
        assert any(isinstance(item, ApprovalItem) for item in session.items)


def test_money_is_paid_back_once():
    database.refund(ANA, 1008, "keep", "Damaged")
    with pytest.raises(ValueError, match="already paid back"):
        database.refund(ANA, 1008, "return", "Damaged")
    with pytest.raises(ValueError, match="already paid back"):
        database.swap(ANA, 1008, "Tea set")
    with pytest.raises(ValueError, match="not delivered"):
        database.refund(ANA, 1020, "return", "Damaged")


async def test_a_photo_and_several_photos_stay_with_the_order():
    session = _session()
    await session.send("My scarf arrived with a hole in it.", [_picture()])
    (image,) = widgets(_newest(session, "add_photos"), Image)
    assert image.url.startswith("data:image/png;base64,")
    both = [_picture(), _picture("red")]
    await session.send("Here is the hole again.", both)
    (gallery,) = widgets(_newest(session, "add_photos"), Gallery)
    kept = [base64.b64decode(p.url.partition(",")[2]) for p in gallery.images]
    assert kept == [photo.data for photo in both]
    assert not any(isinstance(item, NoticeItem) for item in session.items)


async def test_an_item_is_chosen_in_the_carousel_and_swapped():
    session = _session()
    await session.send("Can I swap it for something else?")
    card = _newest(session, "show_products")
    (carousel,) = widgets(card, Carousel)
    names = [slide[1].title for slide in carousel.slides]
    assert names == ["Canvas bag", "Linen shirt", "Rain jacket", "Tea set"]
    button = widgets(card, Button)[-1]
    await session.send(button.value)
    (question,) = [i for i in session.items if isinstance(i, ApprovalItem)]
    assert widgets(question, Text)[0].text == "You pay $16.00."
    await answer(session, approve=True)
    assert database.read_order(ANA, 1008)["swapped_for"] == "Tea set"
    (timeline,) = widgets(_newest(session, "swap_order"), Timeline)
    last: list[TimelineEvent] = timeline.events[-2:]
    titles = [event.title for event in last]
    assert titles == ["A tea set is on its way to you", "You pay $16.00"]
    with pytest.raises(ValueError, match="already swapped"):
        database.swap(ANA, 1008, "Canvas bag")


@pytest.mark.parametrize("tool", ["show_products", "refund_form"])
async def test_an_order_that_is_done_names_the_other_order_of_the_same_item(tool):
    given = {"order_id": 1008}
    for number, says in ((1008, "Unless they mean order 1001"), (1001, "Explain it")):
        database.swap(ANA, number, "Tea set")
        session = _session()
        with desk.agent.override(model=_eager(tool, given)):
            await session.send("Can I swap my scarf for something else?")
        (called,) = [i for i in session.items if isinstance(i, ToolItem)]
        assert says in str(called.result)
    assert "Unless" not in str(called.result)


async def test_a_swap_that_the_customer_refuses_changes_nothing():
    session = _session()
    await session.send("Please swap order 1008 for the tea set.")
    await answer(session, approve=False)
    assert database.read_order(ANA, 1008)["swapped_for"] is None


async def test_the_difference_of_a_swap_is_in_what_the_customer_has_spent():
    order = database.swap(ANA, 1008, "Canvas bag")
    assert (order["price"], order["swap_costs"]) == (31, -17)
    (timeline,) = [w for w in APP.cards.order(order).widgets if w.type == "timeline"]
    assert timeline.events[-1].title == "You get back $17.00"
    session = _session()
    await session.send("How much have I spent?")
    (chart,) = widgets(_newest(session, "my_spending"), BarChart)
    assert dict(zip(chart.labels, chart.series[0].values, strict=True)) == {
        "Linen shirt": 104,
        "Canvas bag": 31,
        "Wool scarf": 48,
    }


def test_the_question_of_a_swap_finds_the_item_in_small_letters():
    card = APP.cards.approve_swap({"order_id": 1008, "item": "tea set"})
    assert card.widgets[1].text == "You pay $16.00."
    assert database.swap(ANA, 1008, "tea set")["swapped_for"] == "Tea set"


@pytest.mark.parametrize("item", ["Wool scarf", "Sports car"])
def test_only_another_item_of_the_shop_is_sent(item):
    with pytest.raises(ValueError, match="not one of the other items"):
        database.swap(ANA, 1008, item)
    # The agent asks the customer only when there is no such reason
    assert database.swap_problem(database.read_order(ANA, 1008), item)


async def test_what_the_customer_has_spent():
    session = _session()
    await session.send("How much have I spent?")
    (chart,) = widgets(_newest(session, "my_spending"), BarChart)
    assert dict(zip(chart.labels, chart.series[0].values, strict=True)) == {
        "Linen shirt": 104,
        "Wool scarf": 96,
    }


async def test_the_rules_offer_the_orders_that_can_go_back():
    session = _session()
    await session.send("How do returns work?")
    item = _newest(session, "return_rules")
    assert "**30 days**" in widgets(item, Markdown)[0].text
    assert [w.title for w in widgets(item, Section)] == ["Wool scarf", "Wool scarf"]
    database.refund(ANA, 1001, "keep", "Damaged")
    await session.send("How do returns work?")
    assert len(widgets(_newest(session, "return_rules"), Section)) == 1


async def test_the_code_of_a_voucher_never_reaches_the_agent():
    session = _session()
    await session.send("I have a voucher.")
    item = _newest(session, "voucher_form")
    assert widgets(item, PasswordInput)
    await click(session, item, "Add", {"code": " welcome10 "})
    assert session.messages[-2].content == "I added a voucher for $10.00."
    assert "welcome10" not in repr(session.messages).lower()
    assert database.credit(ANA) == 10
    await click(session, item, "Add", {"code": "WELCOME10"})
    assert "This code is used already." in session.messages[-2].content
    await click(session, item, "Add", {"code": "guess"})
    assert "This code is not valid." in session.messages[-2].content
    assert database.credit(ANA) == 10


async def test_no_second_form_opens_after_a_form_of_the_shop():
    session, offered = _session(), []

    def whole(messages, info):
        offered.append(len(info.function_tools))
        return ModelResponse(parts=[TextPart("Thank you.")])

    async def stream(messages, info):
        offered.append(len(info.function_tools))
        yield "Thank you."

    with desk.agent.override(model=FunctionModel(whole, stream_function=stream)):
        for text in [
            "I have a voucher.",
            "I added a voucher for $10.00.",
            "The shop refused my voucher: This code is not valid.",
            "I gave the delivery 5 of 5 stars.",
            "Where is my order?",
        ]:
            await session.send(text)
    assert offered == [12, 0, 0, 0, 12]


async def test_a_delivery_is_rated():
    session = _session()
    await session.send("The scarves arrived, thank you!")
    item = _newest(session, "review_form")
    assert widgets(item, Rating)
    await click(session, item, "Send", {"stars": 4, "words": ["fast", "careful"]})
    assert session.messages[-2].content == (
        "I gave the delivery 4 of 5 stars: fast, careful."
    )
    assert _query("SELECT * FROM support_desk.reviews") == [
        ("1008", 4, "fast, careful")
    ]


async def test_a_photo_that_no_card_can_show_is_refused():
    session = _session()
    file = Attachment(name="hole.svg", media_type="image/svg+xml", data=b"<svg/>")
    with pytest.raises(AgUiKitError, match="hole.svg"):
        await session.send("My scarf arrived with a hole in it.", [file])


async def test_a_form_hides_the_error_of_the_database(monkeypatch):
    session = _session()
    await session.send("I have a voucher.")
    form = _newest(session, "voucher_form")
    await session.send("The scarves arrived, thank you!")
    stars = _newest(session, "review_form")
    monkeypatch.setattr(database, "_opened", _unreachable)
    with pytest.raises(AgUiKitError, match="on our side"):
        await click(session, form, "Add", {"code": "WELCOME10"})
    with pytest.raises(AgUiKitError, match="on our side"):
        await click(session, stars, "Send", {"stars": 4, "words": []})


async def test_ratings_of_answers_and_tokens_are_kept():
    session = _session()
    await session.send("Where is my order?")
    message = [i for i in session.items if i.kind == "message"][-1]
    await session.rate(message.id, "down", "Too short")
    assert _query("SELECT username, rating, comment FROM support_desk.ratings") == [
        ("user", "down", "Too short")
    ]
    await session.rate(message.id, None)
    assert _query("SELECT * FROM support_desk.ratings") == []
    ((user, tokens),) = _query("SELECT * FROM support_desk.usage")
    assert user == "user"
    assert tokens > 0


def _unreachable():
    raise database.psycopg.OperationalError("connection refused")


def test_a_missing_shop_says_what_to_do(monkeypatch):
    monkeypatch.setattr(database, "_opened", _unreachable)
    with pytest.raises(SystemExit, match="odctl up desflow-lite"):
        database.prepare()


def _mode_buttons(user):
    """How many buttons for light and dark the page has."""
    elements = user.client.elements.values()
    return sum("agk-mode-button" in element.classes for element in elements)


@asynccontextmanager
async def _shop(monkeypatch):
    """Open the page of the shop."""
    folder = Path(desk.__file__).parent
    async with user_simulation() as user:
        with app_folder(folder):
            for name in ("database", "cards", "chat"):
                monkeypatch.setitem(sys.modules, name, getattr(APP, name))
            load("support_desk_web", folder / "web.py")
            await user.open("/")
            yield user


@pytest.fixture
async def page(monkeypatch):
    """The page of the shop, before the login."""
    async with _shop(monkeypatch) as user:
        await user.should_see("See your orders and talk to us")
        yield user


def _log_in(user, password="password"):
    user.find("Name").type("user")
    user.find("Password").type(password)
    user.find(kind=ui.button, content="Log in").click()


async def test_the_page_asks_for_a_login_and_shows_the_orders(page):
    assert _mode_buttons(page) == 1
    _log_in(page)
    await page.should_see("Your orders")
    await page.should_see("Order 1021, Wed 9 Dec")
    await page.should_see("Late")
    await page.should_see("Log out")
    assert _mode_buttons(page) == 1


async def test_the_gallery_has_asked_for_the_login_already(monkeypatch):
    monkeypatch.setenv("AG_UI_KIT_GALLERY", "true")
    async with _shop(monkeypatch) as page:
        await page.should_see("Order 1021, Wed 9 Dec", retries=20)
        await page.should_not_see("Log out")
        # The page reads the orders again each second, and does not leave for the login
        database.cancel(ANA, 1021)
        await page.should_see("Cancelled", retries=20)


async def test_a_wrong_password_opens_no_page(page):
    _log_in(page, "guess")
    await asyncio.sleep(1.2)
    await page.open("/")
    await page.should_see("See your orders and talk to us")


async def test_the_page_shows_a_change_and_ends_with_the_login(page):
    _log_in(page)
    await page.should_see("Order 1021, Wed 9 Dec")
    await page.should_not_see("Cancelled")
    database.cancel(ANA, 1021)
    await page.should_see("Cancelled", retries=20)
    # As a log out in another tab does
    with page.client:
        app.storage.user.clear()
    await page.should_see("See your orders and talk to us", retries=20)


async def test_the_page_says_that_the_database_does_not_answer(page, monkeypatch):
    works = database._opened
    monkeypatch.setattr(database, "_opened", _unreachable)
    _log_in(page)
    await page.should_see("We cannot look up your orders at the moment.", retries=20)
    monkeypatch.setattr(database, "_opened", works)
    await page.should_see("Order 1021, Wed 9 Dec", retries=20)
    await page.should_not_see("We cannot look up your orders at the moment.")


async def test_the_page_of_the_docs_shows_the_end_of_the_chat():
    questions = ["Where is my order?"]
    left_out = ("title", "suggestions", "headers")
    given = {name: value for name, value in OPTIONS.items() if name not in left_out}
    app = ChatApp(_agent(), title="Support", suggestions=questions, **given)
    output = (await screens(app, questions))[-1]
    assert_on_page("examples/run-without-the-gallery.md", "support-desk", output)
