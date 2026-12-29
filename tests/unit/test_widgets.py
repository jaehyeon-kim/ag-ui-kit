"""Tests that hold for all widgets: their names, their fields, and each on both channels."""

import asyncio
import itertools
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import MessagesSnapshotEvent, RunAgentInput, UserMessage
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction
from textual.app import App, ComposeResult
from textual.widget import Widget
from textual.widgets import Input as TextualInput

from ag_ui_kit import (
    A2UI,
    Card,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    Interaction,
    ScriptedAgent,
    terminal,
    web,
)
from ag_ui_kit.client.items import ActivityItem
from ag_ui_kit.client.scripted import Step, call_tool, say, show_activity
from ag_ui_kit.models import (
    WIDGETS,
    Box,
    Chart,
    Field,
    Option,
    Series,
    SeriesChart,
    list_widgets,
    widget_example,
)
from ag_ui_kit.terminal.cards import CardTable, card_values

# One name for one thing

MEANINGS = {
    "alt": "what a picture shows",
    "badges": "the texts of cells that are badges, with their styles",
    "caption": "the line of a table or a picture",
    "columns": "the names of columns",
    "fields": "labels with their values",
    "id": "the name of a button or a box",
    "items": "the buttons and boxes in a row",
    "label": "the words of a button, a box, an option or a value",
    "labels": "the names of the points or the parts of a chart",
    "multiline": "whether a box takes several lines",
    "multiple": "whether a list takes several options",
    "name": "the name of a series",
    "options": "the choices of a list",
    "placeholder": "the grey text of an empty box",
    "rows": "the values of a table",
    "series": "the rows of numbers of a chart",
    "style": "the meaning of a colour, or the weight of a button",
    "subtitle": "the line below a header",
    "text": "words that are shown or read aloud",
    "time": "whether a date has its time",
    "title": "the line above a widget",
    "type": "the kind of a widget",
    "unit": "the unit of numbers",
    "url": "an address",
    "value": "the answer of a box, or what a button or an option stands for",
    "values": "the numbers of a chart",
}
STYLES = {"normal", "muted", "info", "success", "warning", "danger"}
MODELS = [*WIDGETS, Field, Option, Series]


def _fields(model: Any) -> set[str]:
    return set(model.model_fields)


def test_one_thing_has_one_name() -> None:
    """A field with a new name needs a meaning that no other name has."""
    assert set().union(*map(_fields, MODELS)) == set(MEANINGS)
    assert len(set(MEANINGS.values())) == len(MEANINGS)
    boxes = [widget for widget in WIDGETS if issubclass(widget, Box)]
    assert len(boxes) == 6
    for box in boxes:
        assert list(box.model_fields)[:2] == ["id", "label"]
        # A password never stands in a card
        has_value = box.__name__ != "PasswordInput"
        assert ("value" in _fields(box)) == has_value
        assert not {"title", "caption", "text", "values"} & _fields(box)
    charts = [widget for widget in WIDGETS if issubclass(widget, Chart)]
    assert charts == [w for w in WIDGETS if w.__name__.endswith("Chart")]
    for chart in charts:
        assert {"title", "unit", "text", "labels"} <= _fields(chart)
        assert "caption" not in _fields(chart)
        assert ("series" in _fields(chart)) == issubclass(chart, SeriesChart)
    # `caption` is older than `title`, and stays where it is
    assert {w.__name__ for w in WIDGETS if "caption" in _fields(w)} == {
        "Image",
        "Table",
    }


def test_one_name_has_one_type() -> None:
    """A field means the same in each widget, so an agent learns it once."""
    types: dict[str, set[str]] = {}
    for info in list_widgets():
        for field in info.fields:
            types.setdefault(field.name, set()).add(field.type.removesuffix(" | None"))
    # An answer has the type of its box, and `values` and `style` are checked apart
    varied = {name for name, found in types.items() if len(found) > 1}
    assert varied == {"value"}


def test_a_style_is_the_meaning_of_a_colour() -> None:
    """All widgets take their styles from one list. That of a button is a weight."""
    for info in list_widgets():
        for field in info.fields:
            if field.name == "style" and info.name != "button":
                assert set(field.allowed) <= STYLES
            if field.name == "badges":
                named = field.description.partition("colour: ")[2]
                found = set(named.replace(" or ", ", ").split(", "))
                assert len(found) > 1
                assert found <= STYLES


# No field is without effect because of another

_OPTIONS = [[{"label": "A", "value": "a"}, {"label": "B", "value": "b"}]]
_LABELS = [["Mon", "Tue"], ["Wed", "Thu"]]
_NUMBERS = [[1, None], [3, 4]]
_BOX: dict[str, list[Any]] = {"label": ["One", "Two"]}
_CHART: dict[str, list[Any]] = {
    "title": [None, "Waits"],
    "unit": [None, "min"],
    "text": [None, "The waits grow."],
    "labels": _LABELS,
}
_SERIES = {
    **_CHART,
    "series": [
        [{"name": "A", "values": [1, None]}],
        [{"name": "A", "values": [1, 2]}, {"name": "B", "values": [3, 4]}],
    ],
}
SETTINGS: dict[str, dict[str, list[Any]]] = {
    "text": {"text": ["Late", "Lost"], "style": ["normal", "danger"]},
    "markdown": {"text": ["Late", "Lost"]},
    "header": {"text": ["Late", "Lost"], "subtitle": [None, "Two"]},
    "section": {"title": ["Late", "Lost"], "text": ["", "Two"]},
    "fields": {
        "fields": [[{"label": "A", "value": "1"}], [{"label": "A", "value": "2"}]]
    },
    "image": {
        "url": ["https://example.com/a.png", "https://example.com/b.png"],
        "alt": ["A", "B"],
        "caption": [None, "C"],
    },
    "divider": {},
    "actions": {
        "items": [
            [{"type": "button", "id": "b", "label": "A"}],
            [{"type": "button", "id": "b", "label": "B"}],
        ]
    },
    # What a click carries is not drawn, so `value` is left out
    "button": {"label": ["Go", "Stop"], "style": ["default", "primary"]},
    # The first choice of several is a list, which `_combinations` makes of it
    "select": {
        **_BOX,
        "options": _OPTIONS,
        "value": [None, "a"],
        "multiple": [False, True],
    },
    "input": {
        **_BOX,
        "value": ["", "Hi"],
        "placeholder": ["", "Write"],
        "multiline": [False, True],
    },
    "number_input": {**_BOX, "value": [None, 3]},
    # The first date takes the form that `time` asks for
    "date_input": {**_BOX, "value": [None, "2026-12-30"], "time": [False, True]},
    "time_input": {**_BOX, "value": [None, "14:30"]},
    "password_input": {**_BOX, "placeholder": ["", "Write"]},
    "table": {
        "columns": [["Order", "Status"], ["Number", "Status"]],
        "rows": [[[1, "late"]], [[2, "late"]]],
        "caption": [None, "Orders"],
        "badges": [{}, {"late": "danger"}],
    },
    "bar_chart": _SERIES,
    "line_chart": _SERIES,
    "pie_chart": {**_CHART, "values": _NUMBERS},
}


def _combinations(name: str) -> Iterator[tuple[tuple[int, ...], dict[str, Any]]]:
    """Build a widget with every combination of its settings, and the number of each."""
    settings = SETTINGS[name]
    for numbers in itertools.product(*(range(len(v)) for v in settings.values())):
        chosen = zip(settings.items(), numbers, strict=True)
        widget = {field: values[number] for (field, values), number in chosen}
        if widget.get("multiple") and widget["value"] is not None:
            widget["value"] = [widget["value"]]
        if widget.get("time") and widget["value"] is not None:
            widget["value"] += "T14:30"
        if name in ("button", "select") or name.endswith("input"):
            widget["id"] = "one"
        yield numbers, {"type": name, **widget}


def _check_each_setting(name: str, drawn: dict[tuple[int, ...], str]) -> None:
    """Compare each two drawings that differ in one setting."""
    for numbers, look in drawn.items():
        for place, number in enumerate(numbers):
            for other in range(number):
                near = (*numbers[:place], other, *numbers[place + 1 :])
                field = list(SETTINGS[name])[place]
                assert look != drawn[near], f"{name}.{field} at {numbers}"


def test_every_field_is_tried() -> None:
    """A new field needs its two values above."""
    for widget in WIDGETS:
        name = widget.model_fields["type"].default
        apart = {"type", "id"} | ({"value"} if name == "button" else set())
        assert set(SETTINGS[name]) == _fields(widget) - apart, name


@pytest.mark.parametrize("name", list(SETTINGS))
async def test_no_setting_is_without_effect_on_the_web(name: str) -> None:
    """Whatever the other fields hold, a change of one is on the page."""
    drawn: dict[tuple[int, ...], str] = {}

    def page() -> None:
        for numbers, widget in _combinations(name):
            card = web.draw_card(Card.model_validate({"widgets": [widget]}))
            looks = [
                (
                    type(e).__name__,
                    sorted(e.classes),
                    {k: v for k, v in e.props.items() if k not in ("for", "theme")},
                    e._text,
                    getattr(e, "value", None),
                )
                for e in card.descendants()
            ]
            drawn[numbers] = json.dumps(looks, default=str)

    async with user_simulation(page) as user:
        await user.open("/")
    assert drawn
    _check_each_setting(name, drawn)


class _CardApp(App[None]):
    """Shows cards in a terminal in memory."""

    def __init__(self, *widgets: dict[str, Any]) -> None:
        """Make one card of each widget."""
        super().__init__()
        self.cards = [Card.model_validate({"widgets": [one]}) for one in widgets]

    def compose(self) -> ComposeResult:
        """Draw the cards."""
        for card in self.cards:
            yield terminal.draw_card(card)


@pytest.mark.parametrize("name", list(SETTINGS))
async def test_no_setting_is_without_effect_in_the_terminal(name: str) -> None:
    """Whatever the other fields hold, a change of one is on the screen."""

    def look(widget: Widget) -> Any:
        rows = widget._rows.model_dump() if isinstance(widget, CardTable) else ""
        parts = ("value", "text", "placeholder", "password", "source", "chosen")
        seen = {part: str(getattr(widget, part, "")) for part in parts}
        shown = "" if isinstance(widget, CardTable) else str(widget.render())
        return type(widget).__name__, sorted(widget.classes), seen, shown, rows

    combinations = list(_combinations(name))
    app = _CardApp(*(widget for _, widget in combinations))
    async with app.run_test(size=(80, 40)) as pilot:
        await pilot.pause()
        cards = list(app.query(".card"))
        assert len(cards) == len(combinations)
        drawn = {
            numbers: json.dumps([look(w) for w in card.query("*")], default=str)
            for (numbers, _), card in zip(combinations, cards, strict=True)
        }
    _check_each_setting(name, drawn)


# The new widgets on both channels

HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }} {b} [@click=app.quit]x[/] \x1b[2J"
BOXES: list[dict[str, Any]] = [
    {"type": "number_input", "id": "number", "label": HOSTILE},
    {"type": "date_input", "id": "date", "label": HOSTILE},
    {"type": "time_input", "id": "time", "label": HOSTILE},
    {
        "type": "password_input",
        "id": "password",
        "label": HOSTILE,
        "placeholder": HOSTILE,
    },
]
_SHARED = {"title": HOSTILE, "unit": HOSTILE, "text": HOSTILE}
CHARTS: list[dict[str, Any]] = [
    {
        "type": kind,
        **_SHARED,
        "labels": [HOSTILE, "Tue"],
        "series": [{"name": HOSTILE, "values": [1, None]}] * 2,
    }
    for kind in ("bar_chart", "line_chart")
] + [{"type": "pie_chart", **_SHARED, "labels": [HOSTILE, "Tue"], "values": [1, None]}]


async def test_hostile_text_on_the_web() -> None:
    """A chart draws text as text, and no label is read as HTML or as several props."""
    card = Card.model_validate({"widgets": [*BOXES, *CHARTS]})
    async with user_simulation(lambda: web.draw_card(card)) as user:
        await user.open("/")
        with user:
            elements = list(ElementFilter())
        assert not [e for e in elements if isinstance(e, ui.html)]
        assert not [e for e in elements if "onerror" in e.props]
        charts = [e for e in elements if isinstance(e, ui.echart)]
        assert len(charts) == 3
        for chart in charts:
            assert chart.options["tooltip"]["renderMode"] == "richText"
            assert chart.props["aria-label"] == HOSTILE
            # A name that starts with a colon would be run as JavaScript
            assert '":' not in json.dumps(list(_keys(chart.options)))
        # Braces of the agent are no names of ECharts
        form = charts[2].options["series"][0], charts[2].options["tooltip"]["formatter"]
        assert form[1].startswith("{b}: {c} <img")
        assert "{b}" not in form[1].removeprefix("{b}")


async def test_the_name_of_a_chart_for_a_screen_reader() -> None:
    """It is the text of the chart, or else its title with the first numbers."""
    many: dict[str, Any] = {
        "type": "line_chart",
        "labels": list(range(12)),
        "series": [{"name": "Orders", "values": [1] * 12}],
    }
    kinds = ["bar_chart", "line_chart", "pie_chart"]
    charts = [widget_example(kind).payload for kind in kinds]
    card = Card.model_validate({"widgets": [*charts, many]})
    async with user_simulation(lambda: web.draw_card(card)) as user:
        await user.open("/")
        with user:
            drawn = list(ElementFilter(kind=ui.echart))
        assert [chart.props["aria-label"] for chart in drawn] == [
            (
                "Wait for a packer (min). This week: Mon 12, Tue 18, Wed –, Thu 9. "
                "Last week: Mon 10, Tue 11, Wed 14, Thu 12"
            ),
            "The orders grow from 14 at nine to 35 at one.",
            "Reasons for a return (orders). Damaged 12, Too late 7, Wrong size 21",
            f"Orders: {', '.join(f'{n} 1' for n in range(10))}, …",
        ]
        # ECharts would write a name of its own over it
        assert not any(chart.options["aria"]["enabled"] for chart in drawn)


def _keys(value: Any) -> Iterator[str]:
    """List the names in the options of a chart."""
    if isinstance(value, dict):
        for key, inner in value.items():
            yield str(key)
            yield from _keys(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _keys(inner)


async def test_hostile_text_in_the_terminal() -> None:
    """It is no markup, and it holds no control characters."""
    app = _CardApp(*BOXES, *CHARTS)
    async with app.run_test(size=(120, 120)) as pilot:
        await pilot.pause()
        lines = app.screen._compositor.render_strips()
        text = "\n".join("".join(part.text for part in line) for line in lines)
        assert text.count("[@click=app.quit]x[/]") >= 4 + 3
        assert "\x1b" not in text


async def test_a_gap_is_never_a_zero() -> None:
    """The bar, the point or the part is not there, and the terminal shows an empty cell."""
    row = {"labels": ["Mon", "Tue", "Wed"]}
    series = [{"name": "Wait", "values": [1, None, 0]}]
    widgets: list[dict[str, Any]] = [
        {"type": "bar_chart", **row, "series": series},
        {"type": "line_chart", **row, "series": series},
        {"type": "pie_chart", **row, "values": [1, None, 0]},
    ]
    card = Card.model_validate({"widgets": widgets})
    async with user_simulation(lambda: web.draw_card(card)) as user:
        await user.open("/")
        with user:
            bars, lines, pie = ElementFilter(kind=ui.echart)
        assert bars.options["series"][0]["data"] == [1, None, 0]
        assert lines.options["series"][0]["data"] == [1, None, 0]
        assert lines.options["series"][0]["connectNulls"] is False
        parts = pie.options["series"][0]["data"]
        assert parts == [{"name": "Mon", "value": 1}, {"name": "Wed", "value": 0}]
    app = _CardApp(*widgets)
    async with app.run_test(size=(80, 60)) as pilot:
        await pilot.pause()
        for table in app.query(CardTable):
            rows = table._rows
            assert rows.model_dump()["rows"] == [["Mon", 1], ["Tue", None], ["Wed", 0]]


async def test_a_chart_without_data_says_so() -> None:
    """An empty picture would look like a fault."""
    series = [{"name": "Wait", "values": []}]
    chart = {"type": "bar_chart", "title": "Waits", "labels": [], "series": series}
    card = Card.model_validate({"widgets": [chart]})
    async with user_simulation(lambda: web.draw_card(card, no_rows="None yet")) as user:
        await user.open("/")
        await user.should_see("Waits")
        await user.should_see("None yet")
        await user.should_not_see(ui.echart)
    app = _CardApp(chart)
    async with app.run_test(size=(80, 20)) as pilot:
        await pilot.pause()
        assert "No rows" in [str(w.render()) for w in app.query(".card-text")]


TYPED = {
    "number": "2.5",
    "date": "2026-12-30",
    "time": "14:30",
    "password": "hunter2",
}
ANSWERS = {**TYPED, "number": 2.5}
EMPTY = {"number": None, "date": None, "time": None, "password": ""}
FORM = [*BOXES, {"type": "button", "id": "go", "label": "Go"}]


async def test_the_answers_on_the_web() -> None:
    """A number is a number, an empty box is None, and a password leaves its box."""
    got: list[dict[str, Any]] = []
    card = Card.model_validate({"widgets": FORM})

    def page() -> None:
        web.draw_card(card, lambda _widget, _value, values: got.append(values))

    async with user_simulation(page) as user:
        await user.open("/")
        user.find("Go").click()
        await _until(user, got, 1)
        with user:
            boxes = sorted(ElementFilter(kind=ui.input), key=lambda box: box.id)
        assert [box.props["type"] for box in boxes] == list(TYPED)
        for box, text in zip(boxes, TYPED.values(), strict=True):
            UserInteraction(user, {box}, None).type(text)
        user.find("Go").click()
        await _until(user, got, 2)
        assert got == [EMPTY, ANSWERS]
        assert [box.value for box in boxes] == ["2.5", "2026-12-30", "14:30", ""]


async def test_a_refused_click_keeps_the_password_on_the_web() -> None:
    """The user presses again when the agent has finished."""
    results = iter([False, None])
    card = Card.model_validate({"widgets": FORM})
    async with user_simulation(
        lambda: web.draw_card(card, lambda *_: next(results))
    ) as user:
        await user.open("/")
        with user:
            box = max(ElementFilter(kind=ui.input), key=lambda one: one.id)
        UserInteraction(user, {box}, None).type("hunter2")
        for left in ("hunter2", ""):
            user.find("Go").click()
            await asyncio.sleep(0.05)
            assert box.value == left


async def _until(user: User, got: list[Any], count: int) -> None:
    """Wait until the page has reported so many clicks."""
    for _ in range(300):
        if len(got) >= count:
            return
        await asyncio.sleep(0.01)
    raise AssertionError(f"{len(got)} of {count} clicks")


async def test_the_answers_in_the_terminal() -> None:
    """The keyboard is enough to fill in the whole form."""
    app = _CardApp(*BOXES)
    async with app.run_test(size=(80, 60)) as pilot:
        assert card_values(app.screen) == EMPTY
        app.query(TextualInput).first().focus()
        for text in TYPED.values():
            await pilot.press(*text, "tab")
        assert card_values(app.screen) == ANSWERS


# A password is neither kept nor shown again

SECRET = "hunter2-<é>"


def _asks_for_a_password() -> Step:
    """Draw a form of the agent with a password that its button sends."""
    path = {"path": "/code"}
    components = [
        {"id": "root", "component": "Column", "children": ["code", "send"]},
        {"id": "code", "component": "TextField", "variant": "obscured", "value": path},
        {
            "id": "send",
            "component": "Button",
            "label": "Go",
            "action": {"event": {"name": "go", "context": {"code": path}}},
        },
    ]
    name = {"surfaceId": "s"}
    changes: list[dict[str, Any]] = [
        {"createSurface": {**name, "sendDataModel": True}},
        {"updateComponents": {**name, "components": components}},
    ]
    operations = [{"version": "v0.9", **change} for change in changes]
    return show_activity("a2ui-surface", {"a2ui_operations": operations})


async def test_a_password_for_the_agent_is_not_kept(tmp_path: Path) -> None:
    """The agent gets it once. The file, the events and the chat do not hold it."""

    def sends_back(run_input: RunAgentInput) -> list[Any]:
        """Repeat the messages, as LangGraph does at the end of a run."""
        return [
            Step(lambda _: [MessagesSnapshotEvent(messages=run_input.messages)]),
            say("Thank you."),
        ]

    store = ConversationStore(tmp_path / "chats.db")
    agent = ScriptedAgent([[_asks_for_a_password()], sends_back, say("Bye.")])
    session = ChatSession(agent, a2ui=A2UI(), conversations=store, inspector=True)
    await session.send("Ask me")
    (item,) = [one for one in session.items if isinstance(one, ActivityItem)]
    assert item.card is not None
    code, send = (widget.id for widget in item.card.actions())
    await session.interact(
        Interaction(item_id=item.id, widget_id=send, values={code: SECRET})
    )
    (sent,) = [
        m.content for m in agent.inputs[1].messages[1:] if isinstance(m, UserMessage)
    ]
    assert SECRET in str(sent)
    await session.send("Bye")

    shown = str([vars(one) for one in session.items])
    found = store.load("", session.thread_id)
    assert found is not None
    assert session.inspector is not None
    runs = session.inspector.runs
    events = "".join(run.as_stream() for run in runs)
    lines = "".join(line.details() + line.about for r in runs for line in r.lines())
    assert "MESSAGES_SNAPSHOT" in events
    assert "A2UI user action" in found[1]
    for place in (shown, found[1], events, lines):
        for part in ("hunter2", json.dumps(SECRET)[1:-1]):
            assert part not in place
    # Every form of the file, also the pages that SQLite has not used again
    for path in tmp_path.iterdir():
        assert b"hunter2" not in path.read_bytes()

    again = ChatSession(agent, a2ui=A2UI(), conversations=store)
    await again.open(session.thread_id)
    assert "hunter2" not in str([vars(one) for one in again.items])
    assert [m.role for m in again.messages] == [m.role for m in session.messages]


async def test_a_password_for_the_application_is_not_kept(tmp_path: Path) -> None:
    """The handler gets it, and the button sends only its label."""
    got: list[dict[str, Any]] = []
    cards = ComponentRegistry()
    cards.tool("ask")(lambda _: Card.model_validate({"widgets": FORM}))
    store = ConversationStore(tmp_path / "chats.db")
    session = ChatSession(
        ScriptedAgent([call_tool("ask", result=1), say("Thank you.")]),
        cards=cards,
        conversations=store,
        actions={"go": lambda done, _: got.append(done.values)},
    )
    await session.send("Ask me")
    item = session.items[-1]
    values = {"password": SECRET}
    await session.interact(Interaction(item_id=item.id, widget_id="go", values=values))
    assert got == [values]
    await session.send("Bye")
    found = store.load("", session.thread_id)
    assert found is not None
    assert "hunter2" not in found[1]
