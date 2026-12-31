"""Delivery Dispatch, on a stand-in for its database and with fixed answers for its model."""

import re
import runpy
import sys
import threading
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import psycopg
import pytest
import yaml
from ag_ui.core import TextMessageContentEvent
from dispatch_database import filled
from docs_helpers import app_folder, example_app, load
from example_chat import answer, click, rows, tools, widgets
from nicegui import ui
from nicegui.testing.user_simulation import user_simulation
from pydantic_ai.exceptions import ApprovalRequired, ModelRetry, SkipModelRequest
from pydantic_ai.messages import ModelRequest, ToolReturnPart, UserPromptPart
from pydantic_ai.tools import ToolDefinition
from scripted_model import Call, scripted_model
from snippet_runs import screens

from ag_ui_kit import (
    Alert,
    Audio,
    Button,
    ChatSession,
    DateInput,
    Gallery,
    Header,
    HttpAgent,
    LineChart,
    Map,
    Metrics,
    RadarChart,
    Section,
    Select,
    Text,
    TimeInput,
    Video,
)
from ag_ui_kit.client.items import ApprovalItem, NoticeItem, ToolItem
from ag_ui_kit.models import Timeline
from ag_ui_kit.terminal import ChatApp

APP = example_app("delivery_dispatch")
dispatch, database, cards, chat = APP.agent, APP.database, APP.cards, APP.chat
FOLDER = Path(dispatch.__file__).parent
TODAY, TOMORROW = "2026-12-03", "2026-12-04"
OPENED = database._opened
"""The function that opens PostgreSQL. The tests use SQLite in its place."""
REFUSED = 'connection to server at "127.0.0.1", port 5432 failed: Connection refused'


@pytest.fixture(autouse=True)
def _day(monkeypatch, tmp_path):
    """Give each test the database after the simulated days."""
    monkeypatch.setattr(database, "_opened", filled(tmp_path / "dispatch.db"))
    database.prepare()
    # The page of a test sets another address of the files for all cards
    monkeypatch.setattr(cards, "_media", cards._media)


def _session():
    left_out = ("title", "suggestions")
    given = {
        name: value for name, value in chat.options.items() if name not in left_out
    }
    transport = httpx.ASGITransport(dispatch.app)
    return ChatSession(HttpAgent("http://agent/", transport=transport), **given)


def _newest(session, tool):
    return [i for i in session.items if isinstance(i, ToolItem) and i.name == tool][-1]


def _last_message(session):
    """What the dispatcher, or a button for them, has written last."""
    return [m.content for m in session.messages if m.role == "user"][-1]


def _move_stops():
    """Give the stops of van 3 away, as after an approval."""
    database.move_stops(3, None, database.van_of_each(database.propose(3)))


def _unreachable(*_):
    raise psycopg.OperationalError(REFUSED)


def _questions(session):
    return [i for i in session.items if isinstance(i, ApprovalItem)]


def _shown(session):
    """Every text of the notices and the cards of a chat."""
    notices = [i.text for i in session.items if isinstance(i, NoticeItem)]
    drawn = [i.card.model_dump_json() for i in session.items if getattr(i, "card", 0)]
    return " ".join([*notices, *drawn, *(str(m.content) for m in session.messages)])


def _stops_of(van):
    return [stop["customer"] for stop in database.read_van(van)["route"]]


async def test_the_late_deliveries_are_a_table():
    session = _session()
    await session.send("Which deliveries are late?")
    shown = rows(_newest(session, "late_deliveries"))
    late = [
        s for s in database.read_day()["stops"] if s["status"] in ("late", "no van")
    ]
    assert len(shown) == len(late) > 5
    assert [row[2] for row in shown[:5]] == ["no van"] * 5
    assert "5 stuck on van 3" in session.messages[-1].content


def test_the_answers_are_ready_for_a_small_model(monkeypatch):
    assert dispatch.show_van(3)["say"] == (
        "Van 3 broke down at 10:12. Its last stop was Sara Oduya, 36 Amberley Row. "
        "5 stops are open."
    )
    assert dispatch.show_van(2)["say"].endswith(
        "to Bright Smile Dental. 4 stops are open."
    )
    assert "1, 2, 4, 5" in dispatch.find_vans(3)["say"]
    tomorrow = date.fromisoformat(TOMORROW)
    assert "Nothing is booked" in dispatch.move_form("Miller", tomorrow, "14:00")["say"]
    finished = dispatch.show_van(2) | {"done": 10, "next": None}
    monkeypatch.setattr(database, "read_van", lambda van: finished)
    assert "has finished" in dispatch.show_van(2)["say"]
    assert dispatch.show_delivery("bakery")["say"] == (
        "Corner Bakery got the parcel today at 09:07, on time. The driver said: The "
        "bakery was closed, so I left the parcel at the hair salon next door. They are "
        "open until six."
    )
    assert dispatch.show_delivery("clinic")["say"].endswith(
        "on time. Note: Use the loading dock behind the building."
    )
    assert dispatch.show_delivery("Oduya")["say"] == (
        "Sara Oduya got the parcel today at 10:25, 10 minutes late."
    )
    one = database.find_stop("Oduya") | {"minutes_late": 1}
    assert dispatch._when(one).endswith("at 10:25, 1 minute late.")
    assert dispatch.show_delivery("Whitlow")["say"].endswith("on time.")
    assert dispatch.show_delivery("Miller")["say"] == (
        "Van 2 brings the parcel of Rosa Miller at about 11:21. It is due at 11:15. "
        "Note: Third floor and no lift."
    )
    assert "still has no van" in dispatch.show_delivery("Blue Kettle Diner")["say"]
    database.move_delivery("Miller", TOMORROW, "14:30")
    assert (
        "gets the parcel on Friday 4 December at 14:30."
        in dispatch.show_delivery("Miller")["say"]
    )
    database.forget_changes()
    assert dispatch.compare_drivers()["say"].startswith("Maya Torres is on time most")
    assert dispatch.show_delays()["say"] == (
        "5 more deliveries will be late, and 5 have no van."
    )
    monkeypatch.setattr(database, "read_day", lambda: {"stops": []})
    assert dispatch.show_delays()["say"] == "No. Every open delivery is on time."
    assert dispatch.late_deliveries()["say"] == "Every delivery is on time."


def test_no_late_deliveries_is_a_line_of_text():
    (text,) = cards.late({"say": "Every delivery is on time.", "stops": []}).widgets
    assert text == Text(text="Every delivery is on time.")


async def test_a_broken_van_shows_its_day_and_asks_for_help():
    session = _session()
    await session.send("Where is van 3?")
    item = _newest(session, "show_van")
    (alert,) = widgets(item, Alert)
    assert alert.title == "Broken down since 10:12"
    (shown,) = widgets(item, Map)
    assert not shown.route
    assert len(shown.places) == 6
    (timeline,) = widgets(item, Timeline)
    times = [event.time for event in timeline.events]
    assert times[:7] == sorted(times[:7])
    assert times[5] == "10:12"
    (button,) = widgets(item, Button)
    assert button.value == "Who can take the stops of van 3?"


async def test_a_driving_van_has_a_route_and_no_button():
    session = _session()
    await session.send("Where is van 2?")
    item = _newest(session, "show_van")
    assert widgets(item, Map)[0].route
    assert not widgets(item, Button)
    metrics = widgets(item, Metrics)[0].items
    assert metrics[0].value == "6/10"
    assert "about" in widgets(item, Timeline)[0].events[-1].time


@pytest.mark.parametrize("approve", [True, False])
async def test_the_stops_of_a_broken_van_move_after_an_approval(approve):
    waiting = [s for s in database.read_van(3)["route"] if not s["delivered"]]
    session = _session()
    await session.send("Van 3 broke down. Who can take its stops?")
    item = _newest(session, "find_vans")
    options = [option.value for option in widgets(item, Select)[0].options]
    assert options == ["plan", "1", "2", "4", "5"]
    await click(session, item, "Move the stops", {"to": "plan"})
    assert session.status == "waiting"
    (question,) = [i for i in session.items if isinstance(i, ApprovalItem)]
    assert widgets(question, Header)[0].text == "Move 5 stops of van 3?"
    promised = {row[0]: row[1] for row in rows(question)}
    await answer(session, approve)
    vans = {s["customer"]: s["van"] for s in database.read_day()["stops"]}
    names = [stop["customer"] for stop in waiting]
    if approve:
        assert {name: vans[name] for name in names} == promised
        (done,) = widgets(_newest(session, "move_stops"), Alert)
        assert done.title == "5 stops of van 3 have a new van"
        assert not any(s["status"] == "no van" for s in database.read_day()["stops"])
    else:
        assert {vans[name] for name in names} == {3}


async def test_the_dispatcher_chooses_one_van_for_all_stops():
    session = _session()
    await session.send("Van 3 broke down. Who can take its stops?")
    await click(session, _newest(session, "find_vans"), "Move the stops", {"to": "4"})
    (question,) = [i for i in session.items if isinstance(i, ApprovalItem)]
    assert {row[1] for row in rows(question)} == {4}
    await answer(session, approve=True)
    assert "Blue Kettle Diner" in _stops_of(4)


@pytest.mark.parametrize(
    ("from_van", "to_van", "why"),
    [
        (9, "plan", "There is no van 9"),
        (3, 9, "There is no van 9"),
        (4, 3, "Van 3 cannot take the stops"),
        (3, 3, "Van 3 cannot take the stops"),
    ],
)
def test_a_wrong_van_is_refused_before_the_approval(from_van, to_van, why):
    waiting = SimpleNamespace(tool_call_approved=False, tool_call_id="1", messages=[])
    with pytest.raises(ModelRetry, match=why):
        dispatch.move_stops(waiting, from_van, to_van)


@pytest.mark.parametrize(
    ("results", "text"),
    [
        ([ToolReturnPart("a", {"say": "Two."}, "1")], "Two."),
        ([ToolReturnPart("a", "No.", "1", outcome="denied")], "nothing has changed"),
        (
            [ToolReturnPart(n, {"say": f"{n}."}, n) for n in ("One", "Two")],
            "One. Two.",
        ),
    ],
)
async def test_a_ready_answer_takes_the_place_of_the_model(results, text):
    ctx = SimpleNamespace(messages=[ModelRequest(parts=results)])
    with pytest.raises(SkipModelRequest) as skipped:
        await dispatch.ready_answer(ctx, "request")
    assert text in skipped.value.response.parts[0].content


@pytest.mark.parametrize(
    "parts",
    [
        [UserPromptPart("thanks!")],
        [ToolReturnPart("compare_drivers", [{"driver": "Maya Torres"}], "1")],
        [ToolReturnPart("a", {"say": "Two."}, "1"), ToolReturnPart("b", {}, "2")],
    ],
)
async def test_the_model_answers_the_rest(parts):
    ctx = SimpleNamespace(messages=[ModelRequest(parts=parts)])
    assert await dispatch.ready_answer(ctx, "request") == "request"


async def test_the_form_comes_before_the_booking():
    """The tool then stays, because the model hears about each tool that goes away."""
    tools = [ToolDefinition(name="show_van"), ToolDefinition(name="move_delivery")]
    messages = [ModelRequest(parts=[UserPromptPart("Miller needs another time.")])]
    offered = await dispatch.offer(SimpleNamespace(messages=messages), tools)
    assert offered == tools[:1]
    for text in ("Book Rosa Miller for 2026-12-04 at 14:00.", "thanks!"):
        messages.append(ModelRequest(parts=[UserPromptPart(text)]))
        assert await dispatch.offer(SimpleNamespace(messages=messages), tools) == tools


@pytest.mark.parametrize(
    ("deltas", "shown"),
    [
        (
            ["Van 3 ", "is here.", "\n</think>\n\n", "Van 3 is here."],
            "Van 3 is here.\n",
        ),
        (["</think>", "Van 3 ", "is here."], "Van 3 is here."),
        (["Van 3 is", " here."], "Van 3 is here."),
        (["I look. ", "```", "json", '{"find_vans": 3}'], "I look. "),
        (["```json", '{"find_vans": 3}'], ""),
    ],
)
async def test_an_answer_ends_at_the_mark_of_a_thought(deltas, shown):
    async def events():
        for delta in deltas:
            yield TextMessageContentEvent(message_id="1", delta=delta)

    assert "".join([e.delta async for e in dispatch.once(events())]) == shown


async def test_a_tool_call_written_as_text_is_made_after_all():
    answers = iter(
        ['```json\n{"show_van": {"van": 3}}\n```', [Call("show_van", {"van": 3})]]
    )
    session = _session()
    with dispatch.agent.override(model=scripted_model(lambda _: next(answers))):
        await session.send("Where is van 3?")
    assert tools(session) == [("show_van", "done")]
    assert "broke down at 10:12" in session.messages[-1].content
    assert not any("```" in str(message.content) for message in session.messages)


async def test_a_long_conversation_goes_on_and_a_run_has_an_end(monkeypatch):
    """pydantic-ai stops at 50 requests, and the store counts the whole conversation."""
    session = _session()
    for _ in range(52):
        await session.send("thanks!")
    assert not any(isinstance(item, NoticeItem) for item in session.items)
    thread = await dispatch.conversations.load(session.thread_id)
    assert thread.usage.requests == 52
    # A refused call goes back to the model, and that is one request too many here
    monkeypatch.setattr(dispatch, "MOST_REQUESTS", 1)
    with dispatch.agent.override(
        model=scripted_model(lambda _: [Call("show_van", {"van": 9})])
    ):
        await session.send("Where is van 9?")
    assert isinstance(session.items[-1], NoticeItem)
    assert "could not finish this" in session.items[-1].text
    assert "request_limit" not in _shown(session)


def test_stops_move_once():
    _move_stops()
    with pytest.raises(ValueError, match="Van 3 has no open stops"):
        _move_stops()
    database.forget_changes()
    assert len(database.propose(3)["moves"]) == 5


def test_the_plan_is_not_worse_than_one_van():
    def waits(to_van):
        moves = database.propose(3, to_van)["moves"]
        times = [(m["expected"], m["due"]) for m in moves]
        return sum(max(0, _minutes(end) - _minutes(due)) for end, due in times)

    assert waits(None) <= min(waits(van) for van in (1, 2, 4, 5))


def _minutes(time):
    return APP.routes.minutes_of(time)


async def test_a_delivery_moves_with_the_form():
    session = _session()
    await session.send("Move the Miller delivery to tomorrow afternoon.")
    item = _newest(session, "move_form")
    assert widgets(item, DateInput)[0].value == TOMORROW
    assert widgets(item, TimeInput)[0].value == "14:00"
    answers = {"day": TOMORROW, "time": "14:30", "note": "Ring twice"}
    await click(session, item, "Book it", answers)
    assert _last_message(session) == (
        f"Book Rosa Miller for {TOMORROW} at 14:30. Note: Ring twice"
    )
    assert not any(isinstance(i, ApprovalItem) for i in session.items)
    stop = database.find_stop("Miller")
    assert (stop["day"], stop["due"], stop["note"]) == (TOMORROW, "14:30", "Ring twice")
    assert "Rosa Miller" not in _stops_of(2)
    sections = widgets(_newest(session, "move_delivery"), Section)
    assert sections[1].text == "Friday 4 December, 14:30"


async def test_the_form_needs_a_day_and_a_time_but_cancel_does_not():
    session = _session()
    await session.send("Move the Miller delivery to tomorrow afternoon.")
    item = _newest(session, "move_form")
    await click(session, item, "Book it", {"day": "", "time": "", "note": ""})
    assert len(tools(session)) == 1
    await click(session, item, "Cancel", {"day": "", "time": "", "note": ""})
    assert _last_message(session) == "Leave the delivery of Rosa Miller as it is."
    assert database.find_stop("Miller")["day"] is None


@pytest.mark.parametrize("approve", [True, False])
async def test_a_message_without_the_whole_name_needs_an_approval(approve):
    session = _session()
    await session.send(f"Book Miller for {TOMORROW} at 14:30.")
    (question,) = [i for i in session.items if isinstance(i, ApprovalItem)]
    assert widgets(question, Header)[0].text == "Move the delivery of Rosa Miller?"
    await answer(session, approve)
    assert database.find_stop("Miller")["day"] == (TOMORROW if approve else None)


@pytest.mark.parametrize(
    ("name", "day", "time", "why"),
    [
        ("bakery", TOMORROW, "10:00", "Corner Bakery got the parcel at 09:07"),
        ("Miller", TOMORROW, "19:00", "The vans drive from 08:00 to 18:00"),
        ("Miller", "2027-02-01", "10:00", "one of the next 14 days"),
        ("Miller", "2026-12-02", "10:00", "one of the next 14 days"),
        ("Miller", "2026-12-03", "10:00", "It is 10:52 already"),
        ("Miller", "tomorrow", "10:00", "Write the day as 2026-12-04"),
        ("Miller", TOMORROW, "14:75", "the time as 14:30"),
        (
            "Nora Miller",
            TOMORROW,
            "10:00",
            "No customer of today is called Nora Miller",
        ),
        ("Ben Carver", TOMORROW, "10:00", "No customer of today is called Ben Carver"),
        ("the hotel", TOMORROW, "10:00", "More than one customer fits the hotel"),
        ("the delivery", TOMORROW, "10:00", "No customer of today"),
        ("Nobody", TOMORROW, "10:00", "No customer of today is called Nobody"),
    ],
)
def test_a_time_that_is_not_possible_is_refused(name, day, time, why):
    with pytest.raises(ValueError, match=why):
        database.move_delivery(name, day, time)


def test_the_form_does_not_open_for_a_delivered_parcel():
    with pytest.raises(ModelRetry, match="Corner Bakery got the parcel"):
        dispatch.move_form("bakery", TOMORROW, "10:00")


def test_a_time_that_no_box_can_show_leaves_the_box_empty():
    form = dispatch.move_form("Miller", date(2026, 12, 1), "afternoon")
    card = cards.form(form)
    assert [card.widgets[1].value, card.widgets[2].value] == [TODAY, None]


def test_the_form_shows_the_last_day_and_the_note():
    form = dispatch.move_form("Miller", date(2027, 3, 1), "14:00")
    card = cards.form(form)
    assert (card.widgets[1].value, card.widgets[1].max) == ("2026-12-17", "2026-12-17")
    assert card.widgets[3].value == "Third floor and no lift"


def test_a_name_that_fits_two_customers_is_refused():
    stops = [{"customer": "Rosa Miller"}, {"customer": "Paul Miller"}]
    with pytest.raises(ValueError, match="More than one customer fits Miller"):
        database._found(stops, "Miller")


async def test_a_delivered_parcel_has_photos_and_the_voice_of_the_driver():
    session = _session()
    await session.send("What did the driver say about the bakery stop?")
    item = _newest(session, "show_delivery")
    (audio,) = widgets(item, Audio)
    (gallery,) = widgets(item, Gallery)
    assert [picture.caption for picture in gallery.images] == ["Neighbour", "Label"]
    assert "hair salon next door" in widgets(item, Text)[0].text
    assert not widgets(item, Button)
    await _assert_served([audio.url, *(picture.url for picture in gallery.images)])


async def test_the_clinic_has_a_film_about_unloading():
    session = _session()
    await session.send("How do I unload at the clinic?")
    item = _newest(session, "show_delivery")
    await _assert_served([widgets(item, Video)[0].url])


async def _assert_served(addresses):
    """Get each file from the agent, and check its type."""
    types = {"png": "image/png", "mp3": "audio/mpeg", "mp4": "video/mp4"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(dispatch.app)) as client:
        for address in addresses:
            reply = await client.get(address)
            assert reply.status_code == 200, address
            assert reply.headers["content-type"] == types[address.rpartition(".")[2]]


def test_every_file_of_a_stop_exists():
    for stop in database.read_day()["stops"]:
        names = [stop["message"], stop["video"]]
        if stop["delivered"]:
            names += [p.url.rpartition("/")[2] for p in cards._photos(stop)]
        assert all((FOLDER / "media" / name).is_file() for name in names if name)


async def test_an_open_delivery_offers_another_time():
    session = _session()
    await session.send("Show me the delivery of Rosa Miller.")
    item = _newest(session, "show_delivery")
    (button,) = widgets(item, Button)
    assert button.value == "Rosa Miller needs another time."
    assert "Third floor and no lift" in [s.text for s in widgets(item, Section)]


async def test_the_drivers_are_compared():
    session = _session()
    await session.send("How are the drivers doing?")
    item = _newest(session, "compare_drivers")
    (chart,) = widgets(item, RadarChart)
    assert len(chart.series) == 5
    assert all(0 <= value <= 100 for one in chart.series for value in one.values)
    assert "100 is 5 stars" in chart.text
    assert len(rows(item)) == 5


async def test_the_delays_of_the_day_have_a_past_and_a_future():
    session = _session()
    await session.send("Are we falling behind?")
    item = _newest(session, "show_delays")
    (chart,) = widgets(item, LineChart)
    assert [one.name for one in chart.series] == ["Delivered", "Expected"]
    assert widgets(item, Metrics)[0].items[2].value == 5


@pytest.mark.parametrize(
    "card",
    ["late", "van", "delivery", "proposal", "moved", "form", "drivers", "delays"],
)
def test_a_refused_call_has_no_card(card):
    """The result is then a text, or the list of the arguments that are wrong."""
    for result in (
        "There is no van 9.",
        [{"loc": ["day"], "msg": "Input is too short"}],
    ):
        assert getattr(cards, card)(result) is None


async def test_thanks_calls_no_tool():
    session = _session()
    await session.send("thanks!")
    assert tools(session) == []


def test_the_model_knows_the_day():
    text = dispatch.what_day_it_is()
    assert (
        "It is 10:52 on Thursday, 2026-12-03. Tomorrow is Friday, 2026-12-04." in text
    )
    assert "3 Leo Novak (broken down)" in text


def test_a_simulation_that_has_not_run_says_so(monkeypatch):
    def empty():
        raise database.NoRoutes("There are no routes. Load them: python load.py")

    monkeypatch.setattr(database, "read_day", empty)
    assert "python load.py" in dispatch.what_day_it_is()
    with pytest.raises(ModelRetry, match="python load.py"):
        dispatch.late_deliveries()


def test_a_missing_database_says_what_to_do(monkeypatch):
    def unreachable():
        raise database.psycopg.OperationalError("connection refused")

    monkeypatch.setattr(database, "_opened", unreachable)
    with pytest.raises(SystemExit, match="odctl up desflow-lite"):
        database.prepare()


async def test_the_plan_that_moves_is_the_plan_that_was_approved():
    """Another tab changes the routes while the approval is open."""
    session = _session()
    await session.send("Move the stops of van 3 by the plan.")
    (first,) = _questions(session)
    old = {row[0]: row[1] for row in rows(first)}
    # Van 1 then has no stop left, and its plan was the first choice for three
    for name in ("Tea House", "Dunmore"):
        database.move_delivery(name, TOMORROW, "12:00")
    await answer(session, approve=True)
    first, second = _questions(session)
    assert first.status == "approved"
    assert second.status == "open"
    new = {row[0]: row[1] for row in rows(second)}
    assert old != new
    stops = [s for s in database.read_day()["stops"] if s["customer"] in old]
    assert {stop["van"] for stop in stops} == {3}
    await answer(session, approve=True)
    vans = {s["customer"]: s["van"] for s in database.read_day()["stops"]}
    assert {name: vans[name] for name in new} == new
    assert "Done. The 5 stops" in session.messages[-1].content


def test_a_plan_that_nobody_has_seen_does_not_move():
    ctx = SimpleNamespace(tool_call_approved=True, tool_call_id="lost", messages=[])
    with pytest.raises(ApprovalRequired):
        dispatch.move_stops(ctx, 3)
    assert database.read_van(3)["route"][-1]["status"] == "no van"


@pytest.mark.parametrize(
    ("customer", "time", "say"),
    [
        (
            "Blue Kettle Diner",
            "14:00",
            "Done. The parcel of Blue Kettle Diner still has no van. It is due at 14:00.",
        ),
        (
            "Rosa Miller",
            "10:53",
            "Done. Van 2 brings the parcel of Rosa Miller at about 11:21. It is due at 10:53.",
        ),
    ],
)
def test_a_booking_for_today_promises_only_what_will_happen(customer, time, say):
    text = f"Book {customer} for {TODAY} at {time}."
    ctx = SimpleNamespace(
        messages=[ModelRequest(parts=[UserPromptPart(text)])], tool_call_approved=False
    )
    result = dispatch.move_delivery(ctx, customer, date(2026, 12, 3), time)
    assert result["say"] == say


BOOK = f"Book Rosa Miller for {TOMORROW} at 14:30."


@pytest.mark.parametrize(
    ("text", "note", "asks"),
    [
        (BOOK, "", False),
        (f"{BOOK} Note: Ring twice", "Ring twice", False),
        (f"{BOOK} Note: First line\nsecond line", "First line\nsecond line", False),
        (BOOK, "Leave it with the neighbour", True),
        (f"{BOOK} Note: Ring twice", "", True),
        (f"Do not move Rosa Miller to {TOMORROW} at 14:30.", "", True),
        (BOOK.replace("14:30", "15:30"), "", True),
        (BOOK.replace(TOMORROW, "2026-12-07"), "", True),
        (BOOK.replace("Rosa Miller", "Victor Hale"), "", True),
    ],
)
async def test_only_the_values_of_the_form_need_no_approval(text, note, asks):
    given = {"customer": "Rosa Miller", "day": TOMORROW, "time": "14:30", "note": note}
    turns = iter(
        [
            [
                Call(
                    "move_form", {"customer": "Miller", "day": TOMORROW, "time": "9:00"}
                )
            ],
            [Call("move_delivery", given)],
        ]
    )
    session = _session()
    # The tool is there after a first message that starts with Book
    with dispatch.agent.override(model=scripted_model(lambda _: next(turns))):
        await session.send("Book Rosa Miller for another day.")
        await session.send(text)
    assert len(_questions(session)) == asks
    assert database.find_stop("Miller")["day"] == (None if asks else TOMORROW)


async def test_an_empty_note_takes_the_old_one_away_only_in_the_form():
    session = _session()
    await session.send(f"Book Miller for {TOMORROW} at 14:30.")
    (question,) = _questions(session)
    assert [s.text for s in widgets(question, Section)] == ["Third floor and no lift"]
    await answer(session, approve=True)
    assert database.find_stop("Miller")["note"] == "Third floor and no lift"
    await session.send("Rosa Miller needs another time.")
    answers = {"day": TOMORROW, "time": "15:00", "note": " "}
    await click(session, _newest(session, "move_form"), "Book it", answers)
    assert not database.find_stop("Miller")["note"]


def test_the_approval_names_the_customer_and_the_note():
    call = {
        "customer": "Miller",
        "day": TOMORROW,
        "time": "14:30",
        "note": "Ring twice",
    }
    header, note = cards.approve_delivery(call).widgets
    assert header.text == "Move the delivery of Rosa Miller?"
    assert header.subtitle == "To Friday 4 December, 14:30"
    assert note.text == "Ring twice"


async def test_an_error_of_the_database_is_a_sentence_in_the_chat(monkeypatch):
    monkeypatch.setattr(database, "_opened", _unreachable)
    session = _session()
    await session.send("Which deliveries are late?")
    assert "could not finish this" in session.items[-1].text
    assert "5432" not in _shown(session)


async def test_a_model_that_repeats_a_refused_call_ends_with_a_sentence():
    session = _session()
    with dispatch.agent.override(
        model=scripted_model(lambda _: [Call("show_van", {"van": 99})])
    ):
        await session.send("Where is van 99?")
    assert "could not finish this" in session.items[-1].text
    assert "retries" not in session.items[-1].text


@pytest.mark.parametrize(
    ("card", "call"),
    [
        ("approve_stops", {"from_van": 3}),
        ("approve_delivery", {"customer": "Miller", "day": TOMORROW, "time": "14:30"}),
    ],
)
def test_an_approval_that_cannot_be_shown_says_so(monkeypatch, card, call):
    monkeypatch.setattr(database, "_opened", _unreachable)
    drawn = getattr(cards, card)(call)
    assert "Please say no" in drawn.widgets[1].title
    assert "5432" not in drawn.model_dump_json()


def test_an_approval_without_stops_gives_the_reason():
    _move_stops()
    drawn = cards.approve_stops({"from_van": 3})
    assert drawn.widgets[1].title == "Van 3 has no open stops."


async def test_a_note_can_hold_any_word():
    database.move_delivery(
        "Miller", TOMORROW, "14:30", "Code is side_gate, not show_van"
    )
    session = _session()
    await session.send("Show me the delivery of Rosa Miller.")
    assert "side_gate, not show_van" in session.messages[-1].content
    # The model may write a word with an underscore too, but not the name of a tool
    ctx = SimpleNamespace(messages=[ModelRequest(parts=[UserPromptPart("Hello")])])
    assert dispatch.call_the_tool(ctx, "The code is side_gate.")
    with pytest.raises(ModelRetry, match="Call that tool now"):
        dispatch.call_the_tool(ctx, "I use show_van.")


def test_a_day_has_its_date():
    database.move_delivery("Miller", "2026-12-17", "14:00")
    say = dispatch.show_delivery("Miller")["say"]
    assert "on Thursday 17 December at 14:00" in say


def test_the_buttons_of_an_approval_fit_one_delivery_and_many():
    assert APP.chat.options["labels"].approve == "Yes, please"


def test_the_proposal_is_a_suggestion():
    headers = [
        w for w in cards.proposal(database.propose(3)).widgets if isinstance(w, Header)
    ]
    assert headers[0].subtitle == "Suggested plan"


def test_the_expected_times_know_the_traffic():
    """The figure in `routes.py` comes from the drives of the model."""
    model = yaml.safe_load((FOLDER / "dispatch.yaml").read_text(encoding="utf-8"))
    traffic = model["scenario"][0]["value"]
    places, minutes, straight = {}, 0, 0
    for stop in model["arrivals"]["stops"]["keys"].values():
        place = places.get(stop["van"], APP.routes.YARD)
        minutes += stop["drive"]
        straight += APP.routes._drive(place, stop) / APP.routes.MINUTES_PER_KM
        places[stop["van"]] = (stop["lat"], stop["lon"])
    assert APP.routes.MINUTES_PER_KM == pytest.approx(
        minutes / straight * traffic, abs=0.1
    )


@pytest.mark.parametrize(
    ("table", "text"),
    [
        ("dispatch.changes", "Start the agent again"),
        ("dispatch.stops", "python load.py"),
    ],
)
def test_a_missing_table_says_what_to_do(table, text):
    def execute(*_):
        raise psycopg.errors.UndefinedTable(f'relation "{table}" does not exist')

    with pytest.raises(database.NoRoutes, match=text):
        database._day(SimpleNamespace(execute=execute))


def test_a_server_that_does_not_answer_is_given_up(monkeypatch):
    connect = MagicMock()
    monkeypatch.setattr(psycopg, "connect", connect)
    with OPENED():
        pass
    assert connect.call_args.kwargs["connect_timeout"] == 3


def test_the_changes_are_taken_back_before_the_first_start(tmp_path, monkeypatch):
    """`python database.py` also works when no program has made the table yet."""
    opened = filled(tmp_path / "new.db")

    class Connected:
        def __enter__(self):
            self.opened = opened()
            return self.opened.__enter__()

        def __exit__(self, *error):
            return self.opened.__exit__(*error)

    monkeypatch.setattr(psycopg, "connect", lambda *_, **__: Connected())
    with app_folder(FOLDER):
        runpy.run_path(str(FOLDER / "database.py"), run_name="__main__")
    with opened() as db:
        assert db.execute("SELECT * FROM dispatch.changes").fetchall() == []


@pytest.fixture
async def opened_page(monkeypatch):
    """Open the page, and return the user and the board."""
    async with user_simulation() as user:
        with app_folder(FOLDER):
            for name in ("database", "routes", "cards", "chat"):
                monkeypatch.setitem(sys.modules, name, getattr(APP, name))
            page = load("delivery_dispatch_web", FOLDER / "web.py")
            boards = []
            started = page.Board.__init__
            monkeypatch.setattr(
                page.Board,
                "__init__",
                lambda self, ask: (boards.append(self), started(self, ask))[0],
            )

            async def opened(prepare=None):
                if prepare:
                    await prepare(user)
                await user.open("/")
                return user, boards[0]

            yield opened


async def test_the_page_opens_without_the_database_and_recovers(
    opened_page, monkeypatch
):
    working = database._opened
    monkeypatch.setattr(database, "_opened", _unreachable)
    user, board = await opened_page()
    await board.refresh()
    await user.should_see("Assistant")
    await user.should_see("The database does not answer.")
    monkeypatch.setattr(database, "_opened", working)
    await board.refresh()
    await user.should_see("Thursday 3 December, 10:52")
    await user.should_not_see("The database does not answer.")
    monkeypatch.setattr(database, "_opened", _unreachable)
    await board.refresh()
    await user.should_see("It shows the routes as they were at 10:52.")


@pytest.mark.parametrize("path", ["", "/apps/delivery-dispatch"])
async def test_the_page_serves_the_files_of_its_cards(opened_page, path):
    """A browser may not reach the agent, and the gallery gives the page a path."""
    client = None

    async def opened(user):
        user.http_client.headers["X-Forwarded-Prefix"] = path

    user, _ = await opened_page(opened)
    with user.client:
        delivery = cards.delivery(database.find_stop("bakery"))
    client = user.http_client
    urls = [w.url for w in delivery.widgets if isinstance(w, Audio)]
    urls += [
        p.url for w in delivery.widgets if isinstance(w, Gallery) for p in w.images
    ]
    assert len(urls) == 3
    for url in urls:
        start = f"{client.base_url}".rstrip("/") + path
        assert url.startswith(f"{start}/media/")
        # The proxy takes the path away
        assert (await client.get(url.removeprefix(start))).status_code == 200


async def test_the_page_draws_the_same_routes_after_a_new_run(opened_page, monkeypatch):
    user, board = await opened_page()
    await board.refresh()

    def empty():
        raise database.NoRoutes("There are no routes. Wait for the end.")

    read = database.read_day
    monkeypatch.setattr(database, "read_day", empty)
    await board.refresh()
    await user.should_see("There are no routes. Wait for the end.")
    assert board.day is None
    monkeypatch.setattr(database, "read_day", read)
    await board.refresh()
    await user.should_not_see("There are no routes.")
    await user.should_see("Thursday 3 December, 10:52")
    assert board.day is not None


async def test_the_page_reads_in_a_thread_and_sorts_by_the_day(
    opened_page, monkeypatch
):
    _, board = await opened_page()
    for name, day in {"Miller": 11, "Hale": 4, "Moon": 17, "Dental": 8}.items():
        database.move_delivery(name, f"2026-12-{day:02d}", "14:00")
    read, threads = database.read_day, []

    def noted():
        threads.append(threading.current_thread())
        return read()

    monkeypatch.setattr(database, "read_day", noted)
    await board.refresh()
    assert threading.main_thread() not in threads
    moved = [r["due"] for r in board.table.rows if r["status"] == "another day"]
    assert moved == [
        "Friday 4 December, 14:00",
        "Tuesday 8 December, 14:00",
        "Friday 11 December, 14:00",
        "Thursday 17 December, 14:00",
    ]


async def test_the_page_shows_the_day_and_draws_a_change(monkeypatch):
    async with user_simulation() as user:
        with app_folder(FOLDER):
            for name in ("database", "routes", "cards", "chat"):
                monkeypatch.setitem(sys.modules, name, getattr(APP, name))
            page = load("delivery_dispatch_web", FOLDER / "web.py")
            boards = []
            started = page.Board.__init__
            monkeypatch.setattr(
                page.Board,
                "__init__",
                lambda self, ask: (boards.append(self), started(self, ask))[0],
            )
            await user.open("/")
            await user.should_see("Thursday 3 December, 10:52")
            await user.should_see("Leo Novak")
            # The page follows the system until somebody presses the button
            (mode,) = user.find(ui.dark_mode).elements
            assert mode.value is None
            buttons = user.find(ui.button).elements
            assert sum("agk-mode-button" in b.classes for b in buttons) == 1
            await user.should_see("Broken down at 10:12")
            await user.should_see("Van 3 has broken down with 5 open stops.")
            (board,) = boards
            (table,) = user.find(ui.table).elements
            assert len(table.rows) == 50
            busy = page.ChatBusyError("The agent waits for an answer.")
            monkeypatch.setattr(ChatSession, "send", AsyncMock(side_effect=busy))
            user.find("Find other vans").click()
            await user.should_see("The agent waits for an answer.")
            board.filter.value = "Late"
            assert {row["status"] for row in table.rows} == {"late", "no van"}
            board.filter.value = "All"
            board.choose(3)
            assert {row["van"] for row in table.rows} == {3}
            board.choose(3)
            _move_stops()
            database.move_delivery("Miller", TOMORROW, "14:30")
            await board.refresh()
            await user.should_not_see("Van 3 has broken down with 5 open stops.")
            assert "Friday 4 December, 14:30" in {row["due"] for row in table.rows}


async def test_the_terminal_shows_every_card():
    left_out = ("title", "suggestions")
    given = {
        name: value for name, value in chat.options.items() if name not in left_out
    }
    transport = httpx.ASGITransport(dispatch.app)
    agent = HttpAgent("http://agent/", transport=transport)
    questions = {
        "Which deliveries are late?": "Late deliveries",
        "Where is van 3?": "Broken down since 10:12",
        "Who can take the stops of van 3?": "Give them to",
        "What did the driver say about the bakery stop?": "Voice message of the driver",
        "How do I unload at the clinic?": "How to unload at City Clinic",
        "How are the drivers doing?": "The three days before today",
        "Are we falling behind?": "Minutes late, on average",
        "Move the Miller delivery to tomorrow afternoon.": "New time for Rosa Miller",
    }
    app = ChatApp(agent, title="Assistant", suggestions=list(questions), **given)
    shown = await screens(app, list(questions))
    for text, output in zip(questions.values(), shown, strict=True):
        assert re.search(re.escape(text), output), text


async def test_the_terminal_ends_with_the_count_of_the_late_deliveries():
    left_out = ("title", "suggestions")
    given = {
        name: value for name, value in chat.options.items() if name not in left_out
    }
    transport = httpx.ASGITransport(dispatch.app)
    agent = HttpAgent("http://agent/", transport=transport)
    question = "Which deliveries are late?"
    app = ChatApp(agent, title="Assistant", suggestions=[question], **given)
    output = (await screens(app, [question]))[-1]
    assert "Blue Kettle Diner" in output
    assert "5 stuck on van 3" in output.splitlines()[-1]
