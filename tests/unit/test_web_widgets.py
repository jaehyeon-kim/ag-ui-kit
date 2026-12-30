"""Tests of what the widgets of a card do on the web, in NiceGUI's simulated browser."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Literal

import pytest
from nicegui import ElementFilter, json, ui
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from ag_ui_kit import (
    Card,
    ComponentRegistry,
    CustomWidget,
    Labels,
    Media,
    ScriptedAgent,
    web,
)
from ag_ui_kit.client.scripted import ask_approval, call_tool, say, set_state
from ag_ui_kit.models import WIDGETS, Button, widget_example
from ag_ui_kit.terminal.cards import DRAW as IN_THE_TERMINAL
from ag_ui_kit.web.cards import DRAW as ON_THE_WEB
from ag_ui_kit.web.formulas import formula_html
from ag_ui_kit.web.headers import ReferrerPolicy

GO = {"type": "button", "id": "go", "label": "Go"}
OPTIONS = [{"label": "Late", "value": "late"}, {"label": "Lost", "value": "lost"}]


@asynccontextmanager
async def _card(*widgets: Any, **options: Any) -> AsyncIterator[tuple[User, list[Any]]]:
    """Open a page with a card, and list what it reports."""
    got: list[Any] = []
    card = Card.model_validate({"widgets": list(widgets)})
    answer = options.pop("answer", None)

    def act(widget: Any, value: Any, values: dict[str, Any]) -> Any:
        got.append((widget.id, value, values))
        return answer

    async with user_simulation(lambda: web.draw_card(card, act, **options)) as user:
        await user.open("/")
        yield user, got


def _all(user: User, kind: type[Any] = ui.element) -> list[Any]:
    """List the elements of a kind, in the order they were made."""
    with user:
        return sorted(ElementFilter(kind=kind), key=lambda element: element.id)


def _tagged(user: User, tag: str) -> list[Any]:
    """List the elements with an HTML tag."""
    return [element for element in _all(user) if element.tag == tag]


def _use(user: User, element: Any) -> UserInteraction[Any]:
    return UserInteraction(user, {element}, None)


async def _soon() -> None:
    """Let the page handle what the user did."""
    await asyncio.sleep(0.05)


def test_every_widget_is_in_both_channels() -> None:
    """Each channel has one table from the model to its function, without a gap."""
    assert set(ON_THE_WEB) == set(IN_THE_TERMINAL) == set(WIDGETS)


# What an answer sends


@pytest.mark.parametrize(
    ("widget", "change", "sent"),
    [
        ({"type": "checkbox"}, lambda u: u.find(ui.checkbox).click(), True),
        (
            {"type": "checkbox", "look": "switch"},
            lambda u: u.find(ui.switch).click(),
            True,
        ),
        (
            {"type": "select", "options": OPTIONS},
            lambda u: _all(u, ui.select)[0].set_value("lost"),
            "lost",
        ),
        (
            {"type": "select", "options": OPTIONS, "multiple": True},
            lambda u: _use(u, _all(u, ui.checkbox)[1]).click(),
            ["lost"],
        ),
        (
            {"type": "select", "options": OPTIONS, "look": "list"},
            lambda u: _use(u, _tagged(u, "q-radio")[1]).trigger("update:model-value"),
            "lost",
        ),
        ({"type": "rating"}, lambda u: _all(u, ui.rating)[0].set_value(3), 3),
    ],
    ids=["box", "switch", "menu", "boxes", "circles", "stars"],
)
async def test_a_choice_is_sent_at_once(widget: Any, change: Any, sent: Any) -> None:
    """In a card without a button it is the whole answer, and with one it waits."""
    box = {"id": "x", "label": "Name", **widget}
    async with _card(box) as (user, got):
        with user:
            change(user)
        await _soon()
        assert got == [("x", sent, {"x": sent})]
    async with _card(box, GO) as (user, got):
        with user:
            change(user)
        await _soon()
        assert got == []
        user.find("Go").click()
        await _soon()
        assert got == [("go", None, {"x": sent})]


async def test_a_slider_is_sent_when_it_is_let_go() -> None:
    """The steps on the way are no answers."""
    async with _card({"type": "slider", "id": "x", "label": "Name"}) as (user, got):
        (slider,) = _all(user, ui.slider)
        with user:
            slider.set_value(20)
            slider.set_value(30)
        await _soon()
        assert got == []
        await user.should_see("30")
        # The page sends the last update after `change`, which has the newest value
        _use(user, slider).trigger("change", 31)
        await _soon()
        assert got == [("x", 31, {"x": 31})]


@pytest.mark.parametrize(
    "kind", ["input", "number_input", "date_input", "time_input", "password_input"]
)
async def test_a_typed_text_is_never_sent_at_once(kind: str) -> None:
    """Nobody knows when the user has finished to type."""
    async with _card({"type": kind, "id": "x", "label": "Name"}) as (user, got):
        (box,) = _all(user, ui.input)
        _use(user, box).type("1").trigger("keydown.enter").trigger("blur")
        await _soon()
        assert got == []


@pytest.mark.parametrize(
    ("widget", "kind", "value", "known"),
    [
        ({"type": "checkbox"}, ui.checkbox, True, False),
        (
            {"type": "select", "options": OPTIONS, "value": "late"},
            ui.select,
            "lost",
            "late",
        ),
        ({"type": "rating", "value": 2}, ui.rating, 4, 2),
        ({"type": "slider", "value": 5}, ui.slider, 50, 5),
    ],
    ids=["box", "menu", "stars", "slider"],
)
async def test_a_refused_choice_goes_back(
    widget: Any, kind: Any, value: Any, known: Any
) -> None:
    """The box shows what the agent knows, and the same choice can be made again."""
    box = {"id": "x", "label": "Name", **widget}
    async with _card(box, answer=False) as (user, got):
        for count in (1, 2):
            (control,) = _all(user, kind)
            with user:
                control.set_value(value)
            if kind is ui.slider:
                _use(user, control).trigger("change", value)
            await _soon()
            assert control.value == known
            assert len(got) == count


FORM: list[Any] = [
    {
        "type": "tabs",
        "tabs": [
            {
                "label": "Order",
                "widgets": [
                    {"type": "number_input", "id": "count", "label": "Count", "min": 2}
                ],
            },
            {
                "label": "Customer",
                "widgets": [
                    {"type": "input", "id": "name", "label": "Name", "required": True}
                ],
            },
        ],
    },
    {
        "type": "actions",
        "items": [
            GO,
            {"type": "button", "id": "no", "label": "Not now", "checks": False},
        ],
    },
]


async def test_a_button_checks_every_box_and_says_what_is_wrong() -> None:
    """The first wrong box is brought into view, also from a closed tab."""
    async with _card(*FORM) as (user, got):
        count, name = _all(user, ui.input)
        _use(user, count).type("1")
        user.find("Go").click()
        await user.should_see("Count must be 2 or more")
        assert count.props["aria-invalid"] == "true"
        await _soon()
        assert got == []
        (panels,) = _all(user, ui.tab_panels)
        _use(user, count).clear().type("3")
        assert "aria-invalid" not in count.props
        user.find("Go").click()
        await user.should_see("Name is missing")
        assert panels.value == "1"
        _use(user, name).type("Ann")
        user.find("Go").click()
        await _soon()
        assert got == [("go", None, {"count": 3, "name": "Ann"})]


async def test_a_button_without_checks_sends_an_empty_form() -> None:
    """A user who wants to cancel has nothing to fill in."""
    async with _card(*FORM) as (user, got):
        user.find("Not now").click()
        await _soon()
        assert got == [("no", None, {"count": None, "name": ""})]


async def test_deny_works_beside_an_empty_box() -> None:
    """An approval can hold a box of the application that is required."""
    cards = ComponentRegistry()
    box = {"type": "input", "id": "why", "label": "Reason", "required": True}
    cards.approval("cancel")(lambda _: Card.model_validate({"widgets": [box]}))
    agent = ScriptedAgent([[ask_approval("cancel", {})], [say("Kept.")]])
    async with user_simulation(lambda: web.chat(agent, cards=cards)) as user:
        await user.open("/")
        user.find(ui.textarea).type("Go").trigger("keydown.enter.exact")
        await user.should_see("Approve")
        user.find("Approve").click()
        await user.should_see("Reason is missing")
        assert len(agent.inputs) == 1
        user.find("Deny").click()
        await user.should_see("Kept.")


# What stays when the agent draws the card again


async def test_a_new_drawing_keeps_what_the_user_did() -> None:
    """The text, the tab and the open part stay, a password goes, and a new value wins."""

    def draw(state: Any) -> Card:
        boxes = [
            {"type": "input", "id": "note", "label": "Note"},
            {"type": "input", "id": "city", "label": "City", "value": state["city"]},
            {"type": "password_input", "id": "code", "label": "Code"},
        ]
        part = {"type": "collapsible", "title": "More", "widgets": boxes}
        text = {"type": "text", "text": f"Count {state['count']}"}
        tabs = [{"label": "One", "widgets": []}, {"label": "Two", "widgets": [part]}]
        return Card.model_validate({"widgets": [text, {"type": "tabs", "tabs": tabs}]})

    cards = ComponentRegistry()
    cards.state("/order")(draw)
    script = [
        [set_state({"order": {"count": 1, "city": "Bonn"}}), say("One.")],
        [set_state({"order": {"count": 2, "city": "Kiel"}}), say("Two.")],
    ]
    agent = ScriptedAgent(script)
    async with user_simulation(lambda: web.chat(agent, cards=cards)) as user:
        await user.open("/")

        async def send(text: str, seen: str) -> None:
            user.find(ui.textarea).type(text).trigger("keydown.enter.exact")
            await user.should_see(seen)
            await _soon()

        def of_card(kind: Any) -> list[Any]:
            return [e for e in _all(user, kind) if e.tag != "textarea"]

        await send("Go", "Count 1")
        note, city, code = (e for e in of_card(ui.input) if "data-agk-box" in e.props)
        with user:
            of_card(ui.tab_panels)[0].set_value("1")
            of_card(ui.expansion)[-1].set_value(True)
        for box, text in ((note, "Ring twice"), (city, "Köln"), (code, "secret")):
            _use(user, box).clear().type(text)
        await send("Again", "Count 2")
        note, city, code = (e for e in of_card(ui.input) if "data-agk-box" in e.props)
        assert (note.value, city.value, code.value) == ("Ring twice", "Kiel", "")
        assert of_card(ui.tab_panels)[0].value == "1"
        assert of_card(ui.expansion)[-1].value is True


# Widgets of the application


class _Seats(CustomWidget):
    """The seats of a hall."""

    type: Literal["hall.seats"] = "hall.seats"
    rows: list[str]


SEATS = {"type": "hall.seats", "rows": ["A", "B"], "text": "Rows A and B"}


async def test_the_function_of_the_application_draws_its_widget() -> None:
    """It gets the widget as its class, also from an agent that sends JSON."""
    components = ComponentRegistry()

    @components.widget(_Seats)
    def seats(widget: _Seats) -> None:
        ui.label(f"{len(widget.rows)} rows")

    async with _card(SEATS, components=components) as (user, _):
        await user.should_see("2 rows")
        await user.should_not_see("Rows A and B")


async def test_a_widget_without_its_function_is_a_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A failing function is in the log, and the rest of the card is drawn."""
    components = ComponentRegistry()

    @components.widget(_Seats)
    def seats(widget: _Seats) -> None:
        ui.label("half")
        raise RuntimeError("no hall")

    unknown = {"type": "hologram", "depth": 3}
    last = {"type": "text", "text": "The end"}
    with caplog.at_level(logging.CRITICAL, logger="ag_ui_kit.web"):
        async with _card(SEATS, unknown, last, components=components) as (user, _):
            await user.should_see("Rows A and B")
            await user.should_not_see("half")
            await user.should_see("This chat cannot show hologram.")
            await user.should_see("The end")


# Media


async def test_no_media_is_asked_for_before_the_user_wants_it() -> None:
    """A film and a sound wait for Play, and no server learns where the chat runs."""
    names = ("video", "audio", "image", "gallery", "links")
    async with _card(*(widget_example(name).payload for name in names)) as (user, _):
        players = [*_all(user, ui.video), *_all(user, ui.audio)]
        assert len(players) == 2
        for player in players:
            assert player.props["preload"] == "none"
            assert "autoplay" not in player.props
            assert player.props["aria-label"]
        pictures = _tagged(user, "img")
        assert len(pictures) > 1
        assert {p.props["referrerpolicy"] for p in pictures} == {"no-referrer"}
        links = _all(user, ui.link)
        assert {link.props["rel"] for link in links} == {"noopener noreferrer"}


async def test_a_gallery_shows_one_picture_large() -> None:
    """A button opens it, says what it does, and closes it again."""
    images = [
        {"url": f"https://example.com/{n}.png", "alt": f"Side {n}"} for n in range(2)
    ]
    async with _card({"type": "gallery", "images": images}) as (user, _):
        first = _tagged(user, "button")[0]
        assert "Side 0" in first.props["aria-label"]
        assert first.props["aria-expanded"] == "false"
        for expanded, count in (("true", 3), ("false", 2)):
            _use(user, first).click()
            await _soon()
            assert first.props["aria-expanded"] == expanded
            assert len(_tagged(user, "img")) == count


async def test_a_map_asks_only_the_server_of_the_application() -> None:
    """Without one it is a list with the coordinates, and no address is in the page."""
    example = widget_example("map").payload
    async with _card(example) as (user, _):
        assert not _all(user, ui.leaflet)
        await user.should_see("53.55, 9.99")
    tiles = "https://tiles.example.com/{z}/{x}/{y}.png"
    media = Media(map_tiles=tiles, map_credit="<b>Maps</b>")
    async with _card(example, media=media) as (user, _):
        (chart,) = _all(user, ui.leaflet)
        await user.should_see("Warehouse North")
        (layer,) = [one for one in chart.layers if hasattr(one, "url_template")]
        assert layer.url_template == tiles
        assert layer.options["attribution"] == "&lt;b&gt;Maps&lt;/b&gt;"
        assert "openstreetmap" not in str(chart.props).lower()


def test_a_page_does_not_tell_other_servers_its_address() -> None:
    """The header is on each answer, and a stricter one of a page stays."""

    async def plain(_: Any) -> PlainTextResponse:
        return PlainTextResponse("a")

    async def strict(_: Any) -> PlainTextResponse:
        return PlainTextResponse("b", headers={"Referrer-Policy": "no-referrer"})

    app = Starlette(routes=[Route("/", plain), Route("/strict", strict)])
    client = TestClient(ReferrerPolicy(app))
    assert client.get("/").headers["Referrer-Policy"] == "same-origin"
    assert client.get("/strict").headers["Referrer-Policy"] == "no-referrer"


# Data


async def test_a_table_shows_as_many_rows_as_it_was_told() -> None:
    """The user turns the pages, and a table without the setting shows every row."""
    table = {"type": "table", "columns": ["n"], "rows": [[n] for n in range(30)]}
    async with _card({**table, "page_size": 5}, table) as (user, _):
        first, second = _all(user, ui.table)
        assert first.props["pagination"]["rowsPerPage"] == 5
        assert not first.props.get("hide-pagination")
        assert not (second.props.get("pagination") or {}).get("rowsPerPage")


@pytest.mark.parametrize(
    "name", [w.model_fields["type"].default for w in WIDGETS if "Chart" in w.__name__]
)
async def test_a_chart_has_its_numbers_as_a_table(name: str) -> None:
    """A screen reader finds each number, which a drawing does not tell."""
    async with _card(widget_example(name).payload) as (user, _):
        (table,) = [e for e in _tagged(user, "table") if "agk-hidden" in e.classes]
        html = table.props["innerHTML"]
        assert html.startswith("<caption>")
        assert "<th scope=col></th>" not in html
        numbers = {
            "bar_chart": "18",
            "line_chart": "31",
            "pie_chart": "21",
            "scatter_chart": "2.5",
            "radar_chart": "5",
            "gauge_chart": "82 %",
            "heatmap_chart": "18",
        }
        assert f">{numbers[name]}<" in html


async def test_a_state_is_told_by_more_than_its_colour() -> None:
    """Every sign of a meaning has a name for a screen reader, or stands beside a word."""
    async with _card(
        widget_example("tasks").payload, widget_example("metrics").payload
    ) as (user, _):
        labels = Labels()
        names = [e.props.get("aria-label") for e in _all(user)]
        for word in (labels.task_done, labels.task_running, labels.task_waiting):
            assert word in names


async def test_a_search_leaves_the_options_that_hold_every_word() -> None:
    """The words can stand in the label and in the text of an option."""
    options = [{"label": "Late parcel", "value": "a", "text": "By a day"}, *OPTIONS]
    select = {
        "type": "select",
        "id": "x",
        "label": "Reason",
        "options": options,
        "multiple": True,
        "search": True,
    }
    async with _card(select) as (user, _):
        (search,) = _all(user, ui.input)
        assert search.props["aria-label"] == "Search"
        for text, count in (("late", 2), ("day LATE", 1), ("no such", 0)):
            _use(user, search).clear().type(text)
            await _soon()
            shown = [e for e in _all(user, ui.checkbox) if e.parent_slot.parent.visible]
            assert len(shown) == count
        await user.should_see("Nothing found")


async def test_words_become_tags() -> None:
    """Each word is one tag, and a word that is there already is not added again."""
    box = {"type": "tags_input", "id": "x", "label": "Tags", "value": ["gift"]}
    async with _card(box, GO) as (user, got):
        (chips,) = _all(user, ui.input_chips)
        _use(user, chips).trigger("keydown", "late, gift")
        await _soon()
        user.find("Go").click()
        await _soon()
        assert got[0][2] == {"x": ["gift", "late"]}


# Formulas


@pytest.mark.parametrize(
    ("latex", "part"),
    [
        (r"\frac{L}{\lambda}", "<mfrac>"),
        (r"\sqrt{x}", "<msqrt>"),
        ("a_1", "<msub>"),
        (r"\text{<img src=x onerror=alert(1)>}", "&lt;img"),
    ],
)
def test_a_formula_becomes_mathml(latex: str, part: str) -> None:
    """Every browser draws it without a script, and a text in it stays a text."""
    html = formula_html(latex)
    assert html is not None
    assert html.startswith('<math display="inline">')
    assert part in html
    assert "<img" not in html


@pytest.mark.parametrize(
    "latex",
    [
        r"\def\a{\a\a}\a",
        r"\newcommand{\b}{x}\b",
        r"\frac{",
        "x" * 3000,
        r"\let\a=b",
    ],
)
def test_a_formula_that_cannot_be_drawn_is_shown_as_written(latex: str) -> None:
    """One that defines commands could grow without an end."""
    assert formula_html(latex) is None


@pytest.mark.parametrize(
    "latex",
    [
        r"\href{javascript:alert(1)}{x}",
        r"\style{position:fixed}{x}",
        r"\class{agk-button}{x}",
        r"\color{white}{x}",
        r"\includegraphics{https://example.com/a.png}",
        r"\rule{100em}{100em}",
    ],
)
def test_a_formula_holds_no_address_and_covers_nothing(latex: str) -> None:
    """Only the tags and the attributes of a short list are written."""
    html = formula_html(latex) or ""
    assert not any(
        part in html for part in (" href=", " style=", " class=", " src=", "100em")
    )


def test_a_button_of_the_kit_checks_the_card() -> None:
    """`checks` is on unless the application turns it off."""
    assert Button(id="a", label="A").checks


async def test_a_formula_stands_in_an_answer() -> None:
    """It is drawn in the Markdown of an answer as in the one of a card."""
    agent = ScriptedAgent([[call_tool("x", result=1), say("So $a_1$ costs $5.")]])
    async with user_simulation(lambda: web.chat(agent)) as user:
        await user.open("/")
        user.find(ui.textarea).type("Go").trigger("keydown.enter.exact")
        await user.should_see(kind=ui.markdown, content="So")
        await _soon()
        (markdown,) = _all(user, ui.markdown)
        assert "<msub>" in markdown.props["innerHTML"]
        assert "costs $5." in markdown.props["innerHTML"]


@pytest.mark.parametrize(
    "widget",
    [
        {
            "type": "line_chart",
            "labels": ["a"],
            "series": [{"name": "A", "values": [2**70]}],
        },
        {"type": "table", "columns": ["a", "b"], "rows": [["x", 2**70]]},
        {"type": "table", "columns": ["a", "b"], "rows": [["x", -(10**400)]]},
    ],
    ids=["chart", "table", "very large"],
)
async def test_a_very_large_number_reaches_the_browser(widget: Any) -> None:
    """JSON for the page has no whole number of more than 64 bits."""
    async with _card(widget) as (user, _):
        for element in _all(user):
            json.dumps(element.props)


async def test_a_zero_has_its_place_on_a_gauge() -> None:
    """It is a number, and not the start of a gauge that begins below it."""
    gauge = {"type": "gauge_chart", "value": 0, "min": -10, "max": 10}
    async with _card(gauge) as (user, _):
        (chart,) = _all(user, ui.echart)
        assert chart.options["series"][0]["data"][0]["value"] == 0
