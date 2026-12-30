"""The Support Desk, on a stand-in for its database and with fixed answers for its model."""

import io

import pytest
from example_chat import answer, click, rows, tools, widgets
from PIL import Image as Picture
from snippet_runs import assert_on_page, screens, served
from support_desk_database import filled

from ag_ui_kit import (
    Attachment,
    BarChart,
    Button,
    ChatSession,
    Fields,
    Image,
    NumberInput,
    Select,
)
from ag_ui_kit.client.items import ApprovalItem, NoticeItem, ToolItem
from ag_ui_kit.terminal import ChatApp
from examples.support_desk import agent as desk
from examples.support_desk import database, model
from examples.support_desk.chat import options


@pytest.fixture(autouse=True)
def _desk(monkeypatch, tmp_path):
    """Give each test the database after the simulated run, and the scripted model."""
    monkeypatch.setattr(database, "_opened", filled(tmp_path / "desk.db"))
    database.prepare()
    scripted = model.build("scripted")
    monkeypatch.setattr(desk, "MODELS", {"fast": scripted, "thorough": scripted})


def _query(text):
    with database._opened() as db:
        return [tuple(row.values()) for row in db.execute(text)]


def _session():
    names = ("cards", "a2ui", "settings", "attachments", "on_rating", "on_usage")
    given = {name: options[name] for name in names}
    return ChatSession(served(desk), user="user", **given)


def _newest(session, tool):
    return [i for i in session.items if isinstance(i, ToolItem) and i.name == tool][-1]


def _form(session):
    """The newest item with the button that asks for the refund."""
    return [i for i in session.items if i.card and _has(i, "Preview the message")][-1]


def _filled(item, amount, reason):
    """The answers of the form, by the ids of its boxes."""
    (box,), (choice,) = widgets(item, NumberInput), widgets(item, Select)
    return {box.id: amount, choice.id: reason}


def _has(item, label):
    return any(button.label == label for button in widgets(item, Button))


def _picture():
    file = io.BytesIO()
    Picture.new("RGB", (4, 4), "brown").save(file, "PNG")
    return Attachment(name="scarf.png", media_type="image/png", data=file.getvalue())


async def test_the_late_orders_come_from_the_simulated_shop():
    session = _session()
    await session.send("Which orders are late?")
    late = _newest(session, "late_orders")
    assert [row[0] for row in rows(late)] == [1017, 1019, 1020]
    (chart,) = widgets(late, BarChart)
    assert all(days > database.PROMISED_DAYS for days in chart.series[0].values)
    assert session.messages[-1].content == "3 orders are late."


async def test_the_orders_of_a_customer():
    session = _session()
    await session.send("Show the orders of Ana Souza.")
    assert {row[1] for row in rows(_newest(session, "find_orders"))} == {"Ana Souza"}
    await session.send("Show the orders of Nobody.")
    assert session.messages[-1].content == "I found 0 orders."


@pytest.mark.parametrize("approve", [True, False])
async def test_an_order_is_cancelled_after_the_approval(approve):
    session = _session()
    await session.send("Cancel order 1020.")
    assert session.status == "waiting"
    (question,) = [i for i in session.items if isinstance(i, ApprovalItem)]
    (fields,) = widgets(question, Fields)
    assert ["Ana Souza", "Linen shirt"] == [str(f.value) for f in fields.fields[1:3]]
    await answer(session, approve)
    status = "cancelled" if approve else "late"
    assert database.read_order(1020)["status"] == status


async def test_a_delivered_order_is_not_cancelled():
    session = _session()
    await session.send("Cancel order 1001.")
    await answer(session, approve=True)
    assert database.read_order(1001)["status"] == "delivered"
    assert "Order 1001 is delivered." in session.messages[-1].content


async def test_the_form_refunds_a_part_after_the_approval():
    session = _session()
    await session.send("Refund order 1020.")
    form = _form(session)
    values = _filled(form, 12.5, "Late")
    await click(session, form, "Preview the message", values)
    assert "we pay back 12.50 € for your linen shirt" in repr(_form(session).card)
    assert tools(session) == [("refund_form", "done")]

    await click(session, form, "Pay back", values)
    assert session.status == "waiting"
    assert database.read_order(1020)["refunded"] == 0
    await answer(session, approve=True)
    assert database.read_order(1020)["refunded"] == 12.5
    assert session.messages[-1].content == "Ana Souza gets 12.50 € back."
    assert _query("SELECT order_id, cents, reason FROM support_desk.refunds") == [
        ("1020", 1250, "Late")
    ]


async def test_more_than_the_price_is_not_sent():
    session = _session()
    await session.send("Refund order 1020.")
    form = _form(session)
    await click(session, form, "Pay back", _filled(form, 99, "Late"))
    assert session.status == "idle"
    assert "from 0.01 to 52.00 €" in repr(_form(session).card)
    assert ("refund_order", "done") not in tools(session)


def test_a_price_is_paid_back_once():
    database.refund(1020, 52, "Late")
    with pytest.raises(ValueError, match="The whole price is paid back"):
        database.refund(1020, 1, "Late")
    with pytest.raises(ValueError, match="no order 9999"):
        database.refund(9999, 1, "Late")


async def test_a_photo_is_kept_with_its_order():
    session = _session()
    await session.send("The scarf of order 1008 has a hole.", [_picture()])
    assert database.read_photo(1008) == ("image/png", _picture().data)
    (image,) = widgets(_newest(session, "add_photo"), Image)
    assert image.url.startswith("data:image/png;base64,")
    await session.send("Show order 1008.")
    assert widgets(_newest(session, "get_order"), Image)
    assert not any(isinstance(item, NoticeItem) for item in session.items)


async def test_ratings_and_tokens_are_kept():
    session = _session()
    await session.send("Which orders are late?")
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


async def test_the_setting_chooses_the_model(monkeypatch):
    models = {
        name: model.scripted_model(lambda turn, name=name: name)
        for name in ("fast", "thorough")
    }
    monkeypatch.setattr(desk, "MODELS", models)
    session = _session()
    await session.send("Hello")
    assert session.messages[-1].content == "fast"
    await session.set_settings({"model": "thorough"})
    await session.send("Hello")
    assert session.messages[-1].content == "thorough"


def test_a_name_chooses_the_provider(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "none")
    built = [model.build(name) for name in ("ollama:qwen3.5:4b", "openai:gpt-5")]
    assert [(m.system, m.model_name) for m in built] == [
        ("ollama", "qwen3.5:4b"),
        ("openai", "gpt-5"),
    ]


async def test_the_page_shows_the_end_of_the_chat():
    questions = ["Which orders are late?"]
    given = {k: v for k, v in options.items() if k not in ("conversations", "title")}
    app = ChatApp(served(desk), **{**given, "suggestions": questions})
    output = (await screens(app, questions))[-1]
    assert_on_page("examples/support-desk.md", "support-desk", output)
