"""Tests of the widgets of a card without a channel: answers, containers and own widgets."""

from typing import Any, Literal

import pytest
from pydantic import ValidationError

from ag_ui_kit import (
    BarChart,
    Card,
    ComponentRegistry,
    CustomWidget,
    GaugeChart,
    LineChart,
    Media,
    Metric,
    Select,
    Tree,
)
from ag_ui_kit.client.kept import Kept
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.models import (
    Collapsible,
    PasswordInput,
    Tabs,
    UnknownWidget,
    validate_card,
    walk,
)


def _box(kind: str, **settings: Any) -> Any:
    """Build a box of a card."""
    widget = {"type": kind, "id": "x", "label": "Name", **settings}
    return Card.model_validate({"widgets": [widget]}).widgets[0]


@pytest.mark.parametrize(
    ("kind", "settings", "given", "answer", "problem"),
    [
        ("input", {}, "", "", None),
        ("input", {"required": True}, "  ", "  ", "missing"),
        ("input", {"required": True}, "a", "a", None),
        ("password_input", {"required": True}, "", "", "missing"),
        ("number_input", {}, "", None, None),
        ("number_input", {}, "two", None, "invalid"),
        ("number_input", {"required": True}, "0", 0, None),
        ("number_input", {"min": 1}, "0.5", 0.5, "low"),
        ("number_input", {"max": 9}, "9.5", 9.5, "high"),
        ("number_input", {"min": 0.1, "step": 0.2}, "0.7", 0.7, None),
        ("number_input", {"step": 0.5}, "0.7", 0.7, "step"),
        ("number_input", {}, "1e999", None, "invalid"),
        ("number_input", {}, "nan", None, "invalid"),
        ("number_input", {"step": 2}, "1" + "0" * 400, None, "invalid"),
        ("number_input", {"step": 5e-324}, "9.9e299", 9.9e299, None),
        ("date_input", {"min": "2026-01-02"}, "2026-01-01", "2026-01-01", "early"),
        ("date_input", {"max": "2026-01-02"}, "2026-01-03", "2026-01-03", "late"),
        ("date_input", {}, "tomorrow", None, "invalid"),
        (
            "date_input",
            {"range": True},
            ["2026-01-03", "2026-01-01"],
            ["2026-01-03", "2026-01-01"],
            "order",
        ),
        ("date_input", {"range": True}, ["2026-01-03", ""], None, "missing"),
        ("date_input", {"range": True}, ["", ""], None, None),
        ("date_input", {"range": True, "required": True}, ["", ""], None, "missing"),
        ("time_input", {"min": "08:00"}, "07:30", "07:30", "early"),
        ("time_input", {"max": "18:00"}, "18:01", "18:01", "late"),
        ("tags_input", {}, " a, b,,a ", ["a", "b"], None),
        ("tags_input", {"required": True}, [], [], "missing"),
        ("checkbox", {}, False, False, None),
        ("checkbox", {"required": True}, False, False, "missing"),
        ("checkbox", {"required": True}, True, True, None),
        ("slider", {}, None, None, None),
        ("slider", {"required": True}, None, None, "missing"),
        ("slider", {}, 0, 0, None),
        ("slider", {}, "101", 101, "high"),
        ("slider", {"range": True}, ["3", "2"], [3, 2], "order"),
        ("slider", {"range": True}, ["3", ""], None, "missing"),
        ("rating", {"required": True}, None, None, "missing"),
        ("rating", {}, 3, 3, None),
    ],
)
def test_a_box_says_why_it_is_not_sent(
    kind: str, settings: dict[str, Any], given: Any, answer: Any, problem: str | None
) -> None:
    """The answer has the type of the box, and a wrong one has a reason with its label."""
    box = _box(kind, **settings)
    assert box.answer(given) == answer
    found = box.problem(given)
    assert (found and found.kind) == problem
    if found:
        assert "Name" in Labels().problem("Name", found)


@pytest.mark.parametrize(
    ("kind", "settings", "message"),
    [
        ("number_input", {"min": 3, "max": 2}, "min"),
        ("number_input", {"step": 0}, "greater than 0"),
        ("slider", {"min": 3, "max": 3}, "max has to be above"),
        ("slider", {"value": 300}, "is not between 0 and 100"),
        ("slider", {"value": [1, 2]}, "only with `range`"),
        ("slider", {"range": True, "value": 3}, "a list of two numbers"),
        ("slider", {"range": True, "value": [3, 2]}, "ends before it starts"),
        ("date_input", {"value": ["2026-01-01"] * 2}, "only with `range`"),
        ("date_input", {"range": True, "value": "2026-01-01"}, "list of two dates"),
        ("date_input", {"min": "soon"}, "expected a date"),
        ("time_input", {"max": "25:00"}, "expected a time"),
        ("rating", {"max": 5, "value": 6}, "6"),
    ],
)
def test_a_box_with_settings_that_do_not_fit_is_refused(
    kind: str, settings: dict[str, Any], message: str
) -> None:
    """No user could give an answer to such a box."""
    with pytest.raises(ValidationError, match=message):
        _box(kind, **settings)


# Widgets inside widgets


def _nested(levels: int) -> dict[str, Any]:
    """Put a text into parts that open."""
    widget: dict[str, Any] = {"type": "text", "text": "x"}
    for _ in range(levels):
        widget = {"type": "collapsible", "title": "a", "widgets": [widget]}
    return widget


def test_a_card_has_three_levels() -> None:
    """A deeper card is refused with the place of the widget that is too deep."""
    assert validate_card({"widgets": [_nested(2)]}).valid
    check = validate_card({"widgets": [_nested(3)]})
    assert not check.valid
    assert "levels" in check.errors[0].expected


def test_an_id_is_unique_in_the_whole_card() -> None:
    """A button sends every answer by its id, also the ones of a closed tab."""
    box = {"type": "input", "id": "name", "label": "Name"}
    tabs = {"type": "tabs", "tabs": [{"label": n, "widgets": [box]} for n in "ab"]}
    with pytest.raises(ValidationError, match="'name'"):
        Card.model_validate({"widgets": [tabs]})


def test_every_widget_of_a_card_has_its_place() -> None:
    """One function goes through a card, and names the way to each widget."""
    text = {"type": "text", "text": "x"}
    card = Card.model_validate(
        {
            "widgets": [
                {"type": "columns", "columns": [[text], [text, text]]},
                {"type": "tabs", "tabs": [{"label": "a", "widgets": [text]}]},
            ]
        }
    )
    assert [place.path for place in walk(card.widgets)] == [
        ("widgets", 0),
        ("widgets", 0, "columns", 0, 0),
        ("widgets", 0, "columns", 1, 0),
        ("widgets", 0, "columns", 1, 1),
        ("widgets", 1),
        ("widgets", 1, "tabs", 0, "widgets", 0),
    ]


def test_a_mistake_in_a_container_has_its_place() -> None:
    """The path leads through the tab to the field."""
    wrong = {"type": "text", "text": 3}
    tabs = {"type": "tabs", "tabs": [{"label": "a", "widgets": [wrong]}]}
    (error,) = validate_card({"widgets": [tabs]}).errors
    assert error.path == "widgets.0.tabs.0.widgets.0.text"
    assert error.given == 3


# Widgets of an application and of a later version


class _Seats(CustomWidget):
    """The seats of a hall."""

    type: Literal["hall.seats"] = "hall.seats"
    rows: list[str]


def test_a_widget_of_an_application_keeps_its_fields() -> None:
    """A stored card holds what the agent sent, also where the class is not known."""
    card = Card(widgets=[_Seats(rows=["A"], text="Row A")])
    data = card.model_dump()
    assert data["widgets"][0]["rows"] == ["A"]
    again = Card.model_validate(data)
    assert again.model_dump() == data


def test_the_name_of_an_own_widget_holds_a_point() -> None:
    """A later version may add a widget with any name that has none."""
    with pytest.raises(TypeError, match="such as shop.seats"):

        class _Wrong(CustomWidget):
            """A widget with a name of the kit."""

            type: Literal["seats"] = "seats"

    # The registry checks the class again, because a name can be changed later
    with pytest.raises(TypeError, match="CustomWidget"):
        ComponentRegistry().widget(Card)  # type: ignore[arg-type]


def test_a_widget_of_a_later_version_does_not_fail_the_card() -> None:
    """The chat goes on, and the check of a card still names the mistake."""
    data = {"widgets": [{"type": "hologram", "text": "A cube", "depth": 3}]}
    (widget,) = Card.model_validate(data).widgets
    assert isinstance(widget, UnknownWidget)
    assert widget.text == "A cube"
    assert not validate_card(data).valid


# Builders


def test_a_chart_is_built_from_records() -> None:
    """Every setting of the chart goes through, and a missing value is a gap."""
    records: list[dict[str, Any]] = [{"day": "Mon", "wait": 3}, {"day": "Tue"}]
    settings: dict[str, Any] = {"labels": "day", "series": {"wait": "Wait"}}
    bars = BarChart.from_records(records, **settings, stacked=True, title="Waits")
    assert (bars.labels, bars.stacked, bars.title) == (["Mon", "Tue"], True, "Waits")
    assert bars.series[0].values == [3, None]
    assert LineChart.from_records(records, **settings, area=True).area


def test_a_tree_is_built_from_any_json() -> None:
    """A dictionary and a list have entries, and any other value stands beside its name."""
    tree = Tree.from_value({"order": {"id": 1042, "tags": ["gift"], "note": None}})
    (root,) = tree.nodes
    (order,) = root.nodes
    assert order.label == "order"
    assert (order.nodes[0].label, order.nodes[0].value) == ("id", 1042)
    assert order.nodes[1].nodes[0].value == "gift"


@pytest.mark.parametrize(
    ("change", "better", "way", "is_good"),
    [
        (2.5, "up", "up", True),
        ("-12 %", "up", "down", False),
        ("−3", "down", "down", True),
        (0, "up", None, None),
        ("stable", "up", None, None),
        (3, None, "up", None),
    ],
)
def test_the_way_of_a_change(
    change: Any, better: Any, way: str | None, is_good: bool | None
) -> None:
    """The sign of the number tells it, and `better` tells whether it is good."""
    metric = Metric(label="Orders", value=1, change=change, better=better)
    assert (metric.way, metric.is_good) == (way, is_good)


@pytest.mark.parametrize(
    "widget",
    [
        {"type": "gauge_chart", "value": 1, "min": 5, "max": 5},
        {"type": "columns", "columns": [[]], "widths": [1, 2]},
        {"type": "columns", "columns": [[]], "widths": [0]},
        {"type": "progress", "label": "a", "value": 1, "max": 0},
        {
            "type": "heatmap_chart",
            "columns": ["a"],
            "rows": ["b"],
            "values": [[1, 2]],
        },
        {
            "type": "radar_chart",
            "labels": ["a"],
            "series": [{"name": "b", "values": []}],
        },
        {"type": "diagram", "nodes": [{"id": "a"}, {"id": "a"}]},
        {
            "type": "diagram",
            "nodes": [{"id": "a"}],
            "edges": [{"source": "a", "target": "b"}],
        },
        {"type": "map", "places": [{"label": "a", "latitude": 91, "longitude": 0}]},
        {"type": "table", "columns": ["a"], "rows": [], "page_size": 0},
        {"type": "tabs", "tabs": []},
    ],
    ids=lambda widget: str(widget["type"]),
)
def test_a_widget_that_cannot_be_drawn_is_refused(widget: dict[str, Any]) -> None:
    """The agent reads the mistake, and no channel has to guess."""
    assert not validate_card({"widgets": [widget]}).valid


@pytest.mark.parametrize(
    "widget",
    [
        {"type": "video", "title": "a"},
        {"type": "audio", "title": "a"},
        {"type": "image", "alt": "a"},
    ],
    ids=lambda widget: str(widget["type"]),
)
@pytest.mark.parametrize(
    "url", ["javascript:alert(1)", "file:///etc/passwd", "ftp://x", "data:text/html,x"]
)
def test_no_other_kind_of_address(widget: dict[str, Any], url: str) -> None:
    """An address leads to the web. Only a picture may come with the card itself."""
    assert not validate_card({"widgets": [{**widget, "url": url}]}).valid


@pytest.mark.parametrize(
    "url", ["javascript:alert(1)", "data:text/html,x", "file:///x"]
)
def test_a_link_and_a_picture_of_a_gallery_lead_to_the_web(url: str) -> None:
    """The entries of a widget follow the same rule."""
    links = {"type": "links", "items": [{"title": "a", "url": url}]}
    gallery = {"type": "gallery", "images": [{"alt": "a", "url": url}]}
    assert not validate_card({"widgets": [links]}).valid
    assert not validate_card({"widgets": [gallery]}).valid


def test_the_limits_of_a_gauge_rise() -> None:
    """The last one that the value has passed gives the colour."""
    limits = [{"value": 90, "style": "danger"}, {"value": 75, "style": "warning"}]
    GaugeChart.model_validate({"value": 80, "limits": limits[::-1]})
    with pytest.raises(ValidationError, match="have to rise"):
        GaugeChart.model_validate({"value": 80, "limits": limits})


# Media


@pytest.mark.parametrize(
    "settings",
    [
        {"picture_hosts": ["https://example.com/"]},
        {"picture_hosts": "example.com"},
        {"map_tiles": "https://example.com/tiles"},
        {"map_tiles": "javascript:{z}{x}{y}"},
        {"map_credit_url": "example.com"},
    ],
)
def test_a_server_is_written_in_one_way(settings: dict[str, Any]) -> None:
    """A mistake is said when the application starts, and not when a picture is missing."""
    with pytest.raises(ValueError, match=r"Write|such as"):
        Media(**settings)


# What a user did, for the next drawing


def test_a_value_of_the_agent_wins_over_a_typed_one() -> None:
    """What the user typed stays only while the agent has not changed the value."""
    kept = Kept()
    old = _box("input", value="Ann")
    kept.keep(old, "Anna")
    assert kept.value_of(_box("input", value="Ann", label="New name")) == "Anna"
    assert kept.value_of(_box("input", value="Bo")) == "Bo"
    assert kept.value_of(_box("number_input", value=3)) == 3


def test_a_password_is_not_kept() -> None:
    """It does not go into the next drawing either."""
    kept = Kept()
    kept.keep(PasswordInput(id="x", label="Name"), "secret")
    assert kept.given == {}


def test_a_choice_is_kept_while_its_option_exists() -> None:
    """A list that changed shows no value that it does not have."""

    def select(*values: str) -> Select:
        options = [{"label": value, "value": value} for value in values]
        return Select.model_validate({"id": "x", "label": "Name", "options": options})

    kept = Kept()
    kept.keep(select("a", "b"), "b")
    assert kept.value_of(select("a", "b", "c")) == "b"
    assert kept.value_of(select("a", "c")) is None


def test_an_open_part_stays_open() -> None:
    """Until the agent changes `open`, or the part is another one."""

    def part(title: str = "a", *, is_open: bool = False) -> Collapsible:
        return Collapsible(title=title, widgets=[], open=is_open)

    path = ("widgets", 0)
    kept = Kept(parts={path: (part(), True)})
    assert kept.is_open(path, part())
    assert not kept.is_open(path, part("b"))
    closed = Kept(parts={path: (part(is_open=True), False)})
    assert not closed.is_open(path, part(is_open=True))
    assert kept.is_open(path, part(is_open=True))


def test_an_open_tab_stays_open() -> None:
    """Until its label is another one."""

    def tabs(*labels: str) -> Tabs:
        entries = [{"label": label, "widgets": []} for label in labels]
        return Tabs.model_validate({"tabs": entries})

    path = ("widgets", 0)
    kept = Kept(tabs={path: (tabs("a", "b"), 1)})
    assert kept.tab(path, tabs("a", "b", "c")) == 1
    assert kept.tab(path, tabs("a", "c")) == 0
    assert kept.tab(path, tabs("a")) == 0
