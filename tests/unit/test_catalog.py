"""Tests of the widgets as a catalog of A2UI, with which an agent draws."""

import json
from typing import Any, Literal

import jsonschema
import pytest
from pydantic import Field
from referencing import Registry, Resource

from ag_ui_kit import A2UI, Catalog, ChatSession, CustomWidget, Labels, ScriptedAgent
from ag_ui_kit.client.a2ui import ACTION_PREFIX, Interfaces, UserAction, new_surface
from ag_ui_kit.client.a2ui_values import InterfaceError
from ag_ui_kit.client.catalog import CATALOG_ID
from ag_ui_kit.client.items import ActivityItem, ToolItem
from ag_ui_kit.client.scripted import call_frontend_tool, say
from ag_ui_kit.client.session import Interaction
from ag_ui_kit.models import (
    WIDGETS,
    BarChart,
    Button,
    Header,
    Input,
    Section,
    Table,
    Tabs,
    widget_example,
)

HOSTILE = "<img src=x onerror=alert(1)>"
ALL = A2UI(
    catalog=Catalog(),
    picture_hosts=["example.com", "images.example.com", "picsum.photos"],
)
COMMON = "https://a2ui.org/specification/v1_0/common_types.json"


def _root(*widgets: str) -> dict[str, Any]:
    return {"id": "root", "component": "Card", "widgets": list(widgets)}


def _part(name: str, kind: str, **fields: Any) -> dict[str, Any]:
    return {"id": name, "component": kind, **fields}


def _shown(
    *components: dict[str, Any], data: Any = None, options: A2UI = ALL
) -> Interfaces:
    """Take an interface as the tool does."""
    shown = Interfaces(options, Labels())
    catalog = options.catalog or Catalog()
    shown.apply(new_surface("s", list(components), data or {}, catalog))
    return shown


def _widgets(*components: dict[str, Any], **more: Any) -> list[Any]:
    card = _shown(*components, **more).draw()
    return card.widgets if card else []


def _refusal(*components: dict[str, Any], **more: Any) -> str:
    """Return what the agent hears."""
    with pytest.raises(InterfaceError) as error:
        _widgets(*components, **more)
    return str(error.value)


def _as_components(widget: dict[str, Any], found: list[dict[str, Any]]) -> str:
    """Write a widget of a card as the flat list that A2UI takes, and return its id."""
    classes = {str(w.model_fields["type"].default): w.__name__ for w in WIDGETS}
    name = widget.get("id", f"part{len(found)}")
    part = {"id": name, "component": classes[widget["type"]]}
    found.append(part)
    for key, value in widget.items():
        if key == "slides" or (key == "columns" and widget["type"] == "columns"):
            value = [[_as_components(w, found) for w in column] for column in value]
        elif key == "tabs":
            value = [
                tab | {"widgets": [_as_components(w, found) for w in tab["widgets"]]}
                for tab in value
            ]
        elif key == "widgets" or (key == "items" and widget["type"] == "actions"):
            value = [_as_components(w, found) for w in value]
        if key not in ("id", "type") and not (
            widget["type"] == "button" and key == "value"
        ):
            part[key] = value
    return str(name)


def _without_ids(value: Any) -> Any:
    """Leave out what the event of A2UI takes the place of."""
    if isinstance(value, list):
        return [_without_ids(one) for one in value]
    if not isinstance(value, dict):
        return value
    left = {"id", "value"} if value.get("type") == "button" else set()
    if "required" in value:
        left = {"id"}
    return {key: _without_ids(one) for key, one in value.items() if key not in left}


@pytest.mark.parametrize("widget", WIDGETS, ids=lambda w: w.__name__)
def test_every_widget_is_in_the_catalog(widget: Any) -> None:
    """An agent that writes its example gets the same widget as a card with it."""
    payload = widget_example(widget.model_fields["type"].default).payload
    components: list[dict[str, Any]] = []
    name = _as_components(payload, components)
    parts = [_root(name, "go"), *components, _part("go", "Button", label="Go")]
    drawn = _widgets(*parts)[0]
    expected = widget.model_validate(payload)
    assert _without_ids(drawn.model_dump()) == _without_ids(expected.model_dump())
    schema = Catalog().as_json()
    registry = Registry().with_resources(
        [
            (schema["$id"], Resource.from_contents(schema)),
            (
                COMMON,
                Resource.from_contents(
                    {
                        "$schema": "https://json-schema.org/draft/2020-12/schema",
                        "$defs": {
                            "ChildList": {"type": "array", "items": {"type": "string"}},
                            "DynamicString": {"type": "string"},
                            "Action": {"type": "object"},
                            "DataBinding": {"type": "object", "required": ["@path"]},
                            "FunctionCall": {"type": "object", "required": ["@call"]},
                        },
                    }
                ),
            ),
        ]
    )
    check = jsonschema.Draft202012Validator(
        {"$ref": f"{schema['$id']}#/$defs/anyComponent"}, registry=registry
    )
    for component in parts:
        check.validate(component)
        # A field that is missing or has a wrong name does not pass in silence
        assert component["component"] in schema["components"]


def test_the_catalog_says_what_may_stand_in_what() -> None:
    """A widget that holds nothing says so, and a row of buttons takes no chart."""
    parts = Catalog().as_json()["components"]
    assert parts["Card"]["allowedParents"] == ["Surface"]
    assert parts["Text"]["allowedChildren"] == []
    assert "BarChart" in parts["Tabs"]["allowedChildren"]
    assert "BarChart" not in parts["Actions"]["allowedChildren"]
    assert "Actions" not in parts["Text"]["allowedParents"]
    assert set(parts["Button"]["allowedParents"]) == {
        "Card",
        "Columns",
        "Carousel",
        "Tabs",
        "Collapsible",
        "Actions",
    }
    assert "value" not in parts["Button"]["properties"]
    assert "action" in parts["Button"]["properties"]


def test_the_application_chooses_the_widgets() -> None:
    """What it does not offer is in neither form, and cannot be drawn."""
    catalog = Catalog(widgets=[Header, Table])
    assert list(catalog.as_json()["components"]) == ["Card", "Header", "Table"]
    assert "BarChart" not in catalog.as_text()
    chart = _part("a", "BarChart", labels=["x"], series=[{"name": "n", "values": [1]}])
    reason = _refusal(_root("a"), chart, options=A2UI(catalog=catalog))
    assert (
        "'a' (BarChart), field component: expected one of Card, Header, Table" in reason
    )


def test_tabs_that_are_no_list_are_refused() -> None:
    tabs = _part("a", "Tabs", tabs={"label": "One", "widgets": ["b"]})
    reason = _refusal(_root("a"), tabs, _part("b", "Text", text="x"))
    assert "'a' (Tabs)" in reason


class _Seats(CustomWidget):
    """The seats of a hall."""

    type: Literal["cinema.seats"] = "cinema.seats"
    rows: list[str] = Field(description="The names of the rows")
    row: str = Field(default="", description="One row", deprecated=True)


def test_a_widget_of_the_application_can_be_offered() -> None:
    """Its catalog has a name of its own, and an old field is marked."""
    own = Catalog(widgets=[Header, _Seats], id="https://shop.example/v1/catalog.json")
    written = own.as_json()["components"]["_Seats"]["properties"]
    assert written["row"]["deprecated"] is True
    assert "deprecated" not in written["rows"]
    assert "row?" not in own.as_text()
    seats = _part("a", "_Seats", rows=["A", "B"])
    (drawn,) = _widgets(_root("a"), seats, options=A2UI(catalog=own))
    assert isinstance(drawn, _Seats)


@pytest.mark.parametrize(
    ("settings", "error"),
    [
        ({"widgets": []}, "at least one"),
        ({"widgets": [_Seats]}, "Set `id` of the catalog"),
        ({"widgets": [Header, Header]}, "are named 'Header'"),
        ({"widgets": ["table"]}, "not the class of a widget"),
    ],
)
def test_a_catalog_that_cannot_work(settings: dict[str, Any], error: str) -> None:
    """The application hears of it at its start."""
    with pytest.raises((TypeError, ValueError), match=error):
        Catalog(**settings)


# What an agent hears of its mistakes


@pytest.mark.parametrize(
    ("parts", "reason"),
    [
        (
            [
                _part(
                    "a",
                    "BarChart",
                    labels=["x"],
                    series=[{"name": "n", "values": ["1"]}],
                )
            ],
            "field series.0.values.0: expected a number such as 3 or 2.5, not '1'",
        ),
        (
            [
                _part(
                    "a",
                    "BarChart",
                    labels=["x"],
                    series=[{"name": "n", "values": [1, 2]}],
                )
            ],
            "the series 'n' has 2 values for 1 labels",
        ),
        ([_part("a", "Text", text="b", style="bold")], "'normal', 'muted', 'info'"),
        ([_part("a", "Text")], "'a' (Text), field text: is missing"),
        ([_part("a", "Text", txt="b")], "there is no such field. It takes text, style"),
        ([_part("a", "Chart")], "expected one of Card, Text"),
        (
            [_part("b", "Text", text="c")],
            "'root' names the child 'a', which is missing",
        ),
        (
            [_part("a", "Text", text="c"), _part("b", "Text", text="c")],
            "'b' stands in no other component",
        ),
        (
            [_part("a", "Collapsible", title="c", widgets=["a"])],
            "'a' stands in 'root' and in 'a'",
        ),
        ([_part("a", "Collapsible", title="c", widgets="b")], "expected a list of ids"),
        (
            [_part("a", "Columns", columns=["b"]), _part("b", "Text", text="c")],
            "'a' (Columns), field columns: expected a list of ids, not 'b'",
        ),
        ([{"id": "a", "component": {"Text": {"text": "b"}}}], "'a', field component"),
        (
            [_part("a", "Actions", items=["b"]), _part("b", "Text", text="c")],
            "field items: holds only Button, Select",
        ),
        ([_part("a", "Input", label="Name")], "boxes and no Button"),
        ([_part("a", "Text", text={"@path": "/x"})], "reads '/x' for `text`"),
        ([_part("a", "Text", text={"@call": "shout"})], "field text"),
        ([_part("a", "Button", label="Go", action="go")], 'expected {"event"'),
        (
            [
                _part(
                    "a",
                    "Links",
                    items=[{"title": "b", "url": "https://x@evil.example"}],
                )
            ],
            "items.0.url",
        ),
        (
            [
                _part("a", "Collapsible", title="1", widgets=["b"]),
                _part("b", "Collapsible", title="2", widgets=["c"]),
                _part("c", "Collapsible", title="3", widgets=[]),
            ],
            "'c' (Collapsible), field component: is inside two other containers",
        ),
    ],
)
def test_a_mistake_is_named_with_its_place(parts: Any, reason: str) -> None:
    """The agent hears the component, the field and what it takes."""
    assert reason in _refusal(_root("a"), *parts)


def test_all_mistakes_are_named_at_once() -> None:
    """An agent corrects them in one go, and a long list ends."""
    names = [f"n{n}" for n in range(14)]
    reason = _refusal(_root(*names), *(_part(name, "Text") for name in names))
    assert reason.count("is missing") == 10
    assert reason.endswith("and 4 more")


# Values, answers and safety


def test_a_field_reads_the_data() -> None:
    """A list of the data repeats a widget, and a bound box writes there."""
    chart = _part(
        "chart",
        "BarChart",
        labels={"@path": "/days"},
        series=[{"name": "Orders", "values": {"@path": "/orders"}}],
    )
    root = {"id": "root", "component": "Card", "widgets": ["chart", "list"]}
    rows = _part("list", "Collapsible", title="All")
    rows["widgets"] = {"componentId": "one", "path": "/names"}
    one = _part("one", "Section", title={"@path": ""})
    data = {"days": ["Mon"], "orders": [3], "names": ["Ann", "Bo"]}
    drawn, part = _widgets(root, chart, rows, one, data=data)
    assert drawn == BarChart(labels=["Mon"], series=[{"name": "Orders", "values": [3]}])  # type: ignore[list-item]
    assert [w.title for w in part.widgets] == ["Ann", "Bo"]


FORM = [
    _root("tabs", "code", "actions"),
    _part("tabs", "Tabs", tabs=[{"label": "One", "widgets": ["count"]}]),
    _part("count", "NumberInput", label="Count", min=2, value=4, required=True),
    _part("code", "PasswordInput", label="Code"),
    _part("actions", "Actions", items=["go", "no"]),
    _part("go", "Button", label="Order", action={"event": {"name": "order"}}),
    _part("no", "Button", label="Not now", checks=False),
]


def _action(content: str) -> Any:
    return json.loads(content.removeprefix(ACTION_PREFIX))


def test_a_button_sends_the_answer_of_every_box() -> None:
    """Also of a closed tab. A password is not in what is kept."""
    shown = _shown(*FORM)
    card = shown.draw()
    assert card is not None
    count, code, go, no = card.actions()
    assert (go.checks, no.checks) == (True, False)  # type: ignore[union-attr]
    pressed = shown.act(go.id, {count.id: 6, code.id: "secret"})
    assert isinstance(pressed, UserAction)
    assert pressed.text == "Order"
    sent = _action(pressed.content)
    assert sent["name"] == "order"
    assert sent["context"] == {"count": 6, "code": "secret"}
    assert _action(pressed.kept)["context"] == {"count": 6, "code": ""}
    assert "secret" not in json.dumps(shown.operations())
    # The next drawing holds what the user typed
    card = shown.draw()
    assert card is not None
    assert getattr(card.actions()[0], "value", None) == 6
    pressed = shown.act(no.id, {count.id: None, code.id: ""})
    assert isinstance(pressed, UserAction)
    assert _action(pressed.content)["name"] == "no"


def test_what_the_user_leaves_in_a_box_is_no_mistake_of_the_agent() -> None:
    """A range that ends before it starts would refuse the whole card."""
    dates = _part("days", "DateInput", label="Days", range=True)
    shown = _shown(_root("days", "go"), dates, _part("go", "Button", label="Go"))
    card = shown.draw()
    assert card is not None
    box, button = card.actions()
    shown.act(button.id, {box.id: ["2026-12-30", "2026-12-01"]})
    card = shown.draw()
    assert card is not None
    assert getattr(card.actions()[0], "value", "") is None


def test_media_load_only_from_named_servers() -> None:
    """From any other server they are links, also when the agent uses the widgets."""
    url = "https://evil.example/a.png?secret=42"
    parts = [
        _root("a", "b", "c", "d"),
        _part("a", "Image", url=url, alt="A"),
        _part("b", "Gallery", images=[{"url": url, "alt": "B"}]),
        _part("c", "Video", url=url, title="C"),
        _part("d", "Audio", url=url, title="D"),
    ]
    assert {widget.type for widget in _widgets(*parts)} == {"markdown"}
    good = json.loads(json.dumps(parts).replace("evil.example", "images.example.com"))
    kinds = [widget.type for widget in _widgets(*good)]
    assert kinds == ["image", "gallery", "video", "audio"]


def test_an_agent_with_the_catalog_needs_no_tool() -> None:
    """It names the catalog in its own interface. A field without its data waits."""
    name: dict[str, Any] = {"surfaceId": "s"}
    parts = [_root("a", "b"), _part("a", "Text", text=HOSTILE)]
    parts.append(_part("b", "Section", title={"@path": "/title"}))
    shown = Interfaces(A2UI(), Labels())
    changes: list[dict[str, Any]] = [
        {"createSurface": name | {"catalogId": CATALOG_ID}},
        {"updateComponents": name | {"components": parts}},
    ]
    shown.apply([{"version": "1.0", **change} for change in changes])
    card = shown.draw()
    assert card is not None
    assert [widget.type for widget in card.widgets] == ["text"]
    shown.apply(
        [{"version": "1.0", "updateDataModel": name | {"value": {"title": "Now"}}}]
    )
    card = shown.draw()
    assert card is not None
    assert card.widgets[1] == Section(title="Now")


@pytest.mark.parametrize("value", [{"@path": "/name"}, None], ids=["bound", "free"])
def test_a_button_runs_the_checks_of_the_boxes_that_it_sends(value: Any) -> None:
    """A box without a place in the data is checked too, and Cancel checks nothing."""
    rule = {"condition": {"@path": "/open"}, "message": "The shop is closed"}
    name = _part("name", "Input", label="Name")
    name |= {"value": value} if value else {}
    shown = _shown(
        _root("name", "go", "no"),
        name,
        _part("go", "Button", label="Send"),
        _part("no", "Button", label="Cancel", checks=False),
        data={"name": "Ann", "open": False},
    )
    shown.apply(
        [
            {
                "version": "1.0",
                "updateComponents": {
                    "surfaceId": "s",
                    "components": [name | {"@checks": [rule]}],
                },
            }
        ]
    )
    card = shown.draw()
    assert card is not None
    box, go, no = card.actions()
    assert shown.act(go.id, {box.id: "Ann"}) is None
    assert "The shop is closed" in str(shown.draw())
    assert shown.act(no.id, {box.id: "Ann"}) is not None


def test_a_kept_interface_is_drawn_again_with_what_the_user_left() -> None:
    """The option that the user took is gone, so the menu starts empty in both."""
    menu = _part("menu", "Select", label="Colour", value={"@path": "/colour"})
    options = [{"label": "Red", "value": "red"}, {"label": "Blue", "value": "blue"}]
    parts = [_root("menu", "go"), menu | {"options": options}]
    shown = _shown(*parts, _part("go", "Button", label="Send"), data={"colour": "red"})
    card = shown.draw()
    assert card is not None
    shown.act(card.actions()[1].id, {card.actions()[0].id: "blue"})
    fewer = {"surfaceId": "s", "components": [menu | {"options": options[:1]}]}
    shown.apply([{"version": "1.0", "updateComponents": fewer}])
    again = Interfaces(ALL, Labels())
    again.apply(shown.operations(), is_saved=True)
    assert again.draw() == shown.draw() is not None


def test_a_catalog_with_a_box_needs_a_button() -> None:
    """Nothing else sends the answer."""
    with pytest.raises(ValueError, match="Input needs a Button"):
        Catalog(widgets=[Header, Input])


async def test_an_agent_draws_corrects_itself_and_hears_the_answers() -> None:
    """The tool names the widgets, and a refusal comes back as its result."""
    wrong = [_root("name", "go"), _part("name", "Input", label="Name", size=3)]
    wrong.append(_part("go", "Button", label="Send"))
    right = [wrong[0], _part("name", "Input", label="Name"), wrong[2]]
    agent = ScriptedAgent(
        [
            [
                call_frontend_tool(
                    "render_a2ui", {"surfaceId": "s", "components": wrong}
                )
            ],
            [
                call_frontend_tool(
                    "render_a2ui", {"surfaceId": "s", "components": right}
                )
            ],
            [say("Fill it in.")],
            [say("Thank you.")],
        ]
    )
    catalog = Catalog(widgets=[Tabs, Input, Button])
    session = ChatSession(agent, a2ui=A2UI(tool=True, catalog=catalog))
    await session.send("Go")
    (tool,) = agent.inputs[0].tools or []
    assert "- Input(label: text" in (tool.description or "")
    assert "BarChart" not in (tool.description or "")
    assert "there is no such field" in str(agent.inputs[1].messages[-1].content)
    (item,) = [i for i in session.items if isinstance(i, ActivityItem)]
    assert item.card is not None
    box, button = item.card.actions()
    await session.interact(
        Interaction(item_id=item.id, widget_id=button.id, values={box.id: "Ann"})
    )
    message = agent.inputs[-1].messages[-1]
    assert _action(str(message.content))["context"] == {"name": "Ann"}
    assert not [i for i in session.items if isinstance(i, ToolItem) and i.card]
