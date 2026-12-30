"""Tests that hold for all widgets: their names, their fields, and each on both channels."""

import asyncio
import itertools
import json
from collections.abc import Collection, Iterator
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import MessagesSnapshotEvent, RunAgentInput, UserMessage
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction
from rich.console import Console
from rich.protocol import is_renderable
from textual.app import App, ComposeResult
from textual.widget import Widget
from textual.widgets import Input as TextualInput
from textual.widgets import OptionList, Select, Tree
from textual.widgets._progress_bar import Bar

from ag_ui_kit import (
    A2UI,
    Card,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    Interaction,
    ScriptedAgent,
    models,
    terminal,
    web,
)
from ag_ui_kit.client.items import ActivityItem
from ag_ui_kit.client.media import Media
from ag_ui_kit.client.scripted import Step, call_tool, say, show_activity
from ag_ui_kit.models import (
    WIDGETS,
    Box,
    Chart,
    list_widgets,
    widget_example,
)
from ag_ui_kit.terminal.cards import card_values

# One name for one thing

MEANINGS = {
    "alt": "what a picture shows",
    "area": "whether the ground below a line is filled",
    "badges": "the texts of cells that are badges, with their styles",
    "better": "which way of a change is good",
    "caption": "the line of a table or a picture",
    "change": "how much a figure moved",
    "checks": "whether a button looks at the boxes first",
    "columns": "what stands side by side",
    "direction": "where the arrows of a diagram go",
    "edges": "the arrows of a diagram",
    "events": "what happened, in order",
    "fields": "labels with their values",
    "help": "the line that explains a box",
    "horizontal": "whether bars lie",
    "id": "the name of a button, a box or a node",
    "images": "the pictures of a gallery",
    "items": "the entries of a widget",
    "label": "the words of a button, a box, an option or a value",
    "labels": "the names of the points or the parts of a chart",
    "language": "the language of code",
    "latitude": "how far north a place is",
    "limits": "from which number a gauge has another colour",
    "longitude": "how far east a place is",
    "look": "the form of a box",
    "max": "the highest number that is taken",
    "min": "the lowest number that is taken",
    "multiline": "whether a box takes several lines",
    "multiple": "whether a list takes several options",
    "name": "the name of a series",
    "nodes": "the entries of a tree or the boxes of a diagram",
    "numbered": "whether links have numbers",
    "open": "whether a part shows what it holds",
    "options": "the choices of a list",
    "page_size": "how many rows a table shows at a time",
    "placeholder": "the grey text of an empty box",
    "places": "the points of a map",
    "points": "the pairs of numbers of a series",
    "range": "whether a box takes a start and an end",
    "required": "whether a box may stay empty",
    "ring": "whether a pie has a hole",
    "route": "whether the places are joined in their order",
    "rows": "the lines of a table",
    "search": "whether a list has a box that filters it",
    "series": "the rows of numbers of a chart",
    "slides": "the small cards of a carousel",
    "source": "where a link or an arrow comes from",
    "stacked": "whether series stand on each other",
    "status": "how far a task is",
    "step": "the distance between two answers",
    "style": "the meaning of a colour, or the weight of a button",
    "subtitle": "the line below a header",
    "tabs": "the pages of which one is open",
    "target": "where an arrow ends",
    "text": "words that are shown or read aloud",
    "time": "the hour and the minute",
    "title": "the line above a widget or an entry",
    "trend": "the last numbers of a figure",
    "type": "the kind of a widget",
    "unit": "the unit of numbers",
    "url": "an address",
    "value": "the answer of a box, or what an entry stands for",
    "values": "the numbers of a chart",
    "widgets": "what a container holds",
    "widths": "the shares of columns",
    "x": "the number on the lower axis",
    "x_label": "the name of the lower axis",
    "y": "the number on the axis at the side",
    "y_label": "the name of the axis at the side",
}
STYLES = {"normal", "muted", "info", "success", "warning", "danger"}
PARTS = {part.class_name for info in list_widgets() for part in info.parts}
MODELS = [*WIDGETS, *(getattr(models, name) for name in sorted(PARTS))]


def _fields(model: Any) -> set[str]:
    return set(model.model_fields)


def test_one_thing_has_one_name() -> None:
    """A field with a new name needs a meaning that no other name has."""
    assert set().union(*map(_fields, MODELS)) == set(MEANINGS)
    assert len(set(MEANINGS.values())) == len(MEANINGS)
    boxes = [widget for widget in WIDGETS if issubclass(widget, Box)]
    assert len(boxes) == 10
    for box in boxes:
        assert list(box.model_fields)[:4] == ["id", "label", "help", "required"]
        # A password never stands in a card
        has_value = box.__name__ != "PasswordInput"
        assert ("value" in _fields(box)) == has_value
        assert not {"title", "caption", "values"} & _fields(box)
    charts = [widget for widget in WIDGETS if issubclass(widget, Chart)]
    assert len(charts) == 7
    assert charts == [w for w in WIDGETS if w.__name__.endswith("Chart")]
    for chart in charts:
        assert {"title", "unit", "text"} <= _fields(chart)
        assert "caption" not in _fields(chart)
    # `caption` is older than `title`, and stays where it is
    assert {w.__name__ for w in MODELS if "caption" in _fields(w)} == {
        "Image",
        "Picture",
        "Table",
    }


def test_one_name_has_one_type() -> None:
    """A field means the same in each widget, so an agent learns it once."""
    types: dict[str, set[str]] = {}
    for info in list_widgets():
        for field in info.fields:
            types.setdefault(field.name, set()).add(field.type.removesuffix(" | None"))
    varied = {name for name, found in types.items() if len(found) > 1}
    # An answer and its limits have the type of their box, `items` and `nodes` name their
    # entries, a map of numbers has rows and columns of its own, and a point has two numbers
    assert varied == {
        "columns",
        "items",
        "max",
        "min",
        "nodes",
        "rows",
        "series",
        "value",
        "values",
    }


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

_OPTIONS = [
    [{"label": "A", "value": "a"}, {"label": "B", "value": "b"}],
    [{"label": "A", "value": "a", "text": "First"}, {"label": "B", "value": "b"}],
]
_LABELS = [["Mon", "Tue"], ["Wed", "Thu"]]
_SHARED: dict[str, list[Any]] = {
    "title": [None, "Waits"],
    "unit": [None, "min"],
    "text": [None, "The waits grow."],
}
_SERIES: dict[str, list[Any]] = {
    **_SHARED,
    "labels": _LABELS,
    "series": [
        [{"name": "A", "values": [1, 2]}, {"name": "B", "values": [3, None]}],
        [{"name": "A", "values": [1, 2]}, {"name": "C", "values": [3, 4]}],
    ],
}
_WIDGET = [[{"type": "text", "text": text}] for text in ("One", "Two")]
BOX_FIELDS = {"label", "help", "required"}
"""Every box has them, and `test_every_box_has_its_name_and_its_help` tries them."""
SETTINGS: dict[str, dict[str, list[Any]]] = {
    "text": {"text": ["Late", "Lost"], "style": ["normal", "danger"]},
    "markdown": {"text": ["Late", "Lost"]},
    "header": {"text": ["Late", "Lost"], "subtitle": [None, "Two"]},
    "section": {"title": ["Late", "Lost"], "text": ["", "Two"]},
    "fields": {
        "fields": [[{"label": "A", "value": "1"}], [{"label": "A", "value": "2"}]]
    },
    "alert": {
        "title": ["Late", "Lost"],
        "text": ["", "Two"],
        "style": ["info", "danger"],
    },
    "badges": {"items": [[{"text": "A"}], [{"text": "A", "style": "danger"}]]},
    "code": {
        "text": ["a = 1", "b = 2"],
        "language": ["", "python"],
        "title": [None, "a.py"],
    },
    "image": {
        "url": ["https://example.com/a.png", "https://example.com/b.png"],
        "alt": ["A", "B"],
        "caption": [None, "C"],
    },
    "gallery": {
        "images": [
            [{"url": "https://example.com/a.png", "alt": "A"}],
            [{"url": "https://example.com/a.png", "alt": "A", "caption": "C"}],
        ]
    },
    "video": {
        "url": ["https://example.com/a.mp4", "https://example.com/b.mp4"],
        "title": ["A", "B"],
    },
    "audio": {
        "url": ["https://example.com/a.mp3", "https://example.com/b.mp3"],
        "title": ["A", "B"],
    },
    "links": {
        "items": [
            [{"title": "A", "url": "https://example.com/a"}],
            [
                {
                    "title": "A",
                    "url": "https://example.com/a",
                    "text": "About",
                    "source": "Shop",
                }
            ],
        ],
        "numbered": [False, True],
    },
    "map": {
        "places": [
            [{"label": "A", "latitude": 53.5, "longitude": 10}],
            [{"label": "A", "latitude": 53.5, "longitude": 10, "text": "Here"}],
        ],
        "route": [False, True],
    },
    "divider": {},
    "carousel": {"slides": [[_WIDGET[0], _WIDGET[1]], [_WIDGET[1], _WIDGET[0]]]},
    "columns": {
        "columns": [[_WIDGET[0], _WIDGET[1]], [_WIDGET[1], _WIDGET[0]]],
        "widths": [None, [2, 1]],
    },
    "tabs": {
        "tabs": [
            [{"label": "A", "widgets": _WIDGET[0]}, {"label": "B", "widgets": []}],
            [{"label": "C", "widgets": _WIDGET[0]}, {"label": "B", "widgets": []}],
        ]
    },
    "collapsible": {
        "title": ["A", "B"],
        "widgets": _WIDGET,
        "open": [False, True],
    },
    "actions": {
        "items": [
            [{"type": "button", "id": "b", "label": "A"}],
            [{"type": "button", "id": "b", "label": "B"}],
        ]
    },
    # What a click carries and what it checks are not drawn, so they are left out
    "button": {"label": ["Go", "Stop"], "style": ["default", "primary"]},
    # The first choice of several is a list, which `_combinations` makes of it
    "select": {
        "options": _OPTIONS,
        "value": [None, "a"],
        "multiple": [False, True],
        "look": ["menu", "list"],
        "search": [False, True],
    },
    "input": {
        "value": ["", "Hi"],
        "placeholder": ["", "Write"],
        "multiline": [False, True],
    },
    "number_input": {
        "value": [None, 3],
        "min": [None, 1],
        "max": [None, 9],
        "step": [None, 0.5],
        "unit": [None, "kg"],
    },
    # A date takes the form that `time` asks for
    "date_input": {
        "value": [None, "2026-12-30"],
        "time": [False, True],
        "min": [None, "2026-12-01"],
        "max": [None, "2026-12-31"],
        "range": [False, True],
    },
    "time_input": {
        "value": [None, "14:30"],
        "min": [None, "08:00"],
        "max": [None, "18:00"],
    },
    "password_input": {"placeholder": ["", "Write"]},
    "tags_input": {"value": [[], ["gift"]], "placeholder": ["", "Write"]},
    "checkbox": {
        "text": [None, "It costs less"],
        "value": [False, True],
        "look": ["box", "switch"],
    },
    "slider": {
        "min": [0, 1],
        "max": [100, 50],
        "step": [1, 2],
        "value": [None, 3],
        "unit": [None, "kg"],
        "range": [False, True],
    },
    "rating": {"max": [5, 3], "value": [None, 2]},
    "table": {
        "columns": [["Order", "Status"], ["Number", "Status"]],
        "rows": [[[1, "late"], [2, "late"]], [[3, "late"], [2, "late"]]],
        "caption": [None, "Orders"],
        "badges": [{}, {"late": "danger"}],
        "page_size": [None, 1],
    },
    "metrics": {
        "items": [
            [{"label": "A", "value": 1}],
            [
                {
                    "label": "A",
                    "value": 1,
                    "unit": "min",
                    "change": 2,
                    "better": "up",
                    "trend": [1, 2],
                }
            ],
        ]
    },
    "progress": {
        "label": ["A", "B"],
        "value": [5, 10],
        "max": [20, 30],
        "text": [None, "Soon"],
        "style": ["normal", "danger"],
    },
    "tasks": {
        "items": [
            [{"title": "A"}],
            [{"title": "A", "status": "failed", "text": "No room"}],
        ]
    },
    "timeline": {
        "events": [
            [{"title": "A"}],
            [{"title": "A", "time": "9:00", "text": "Soon", "style": "danger"}],
        ]
    },
    "tree": {
        "nodes": [
            [{"label": "A", "nodes": [{"label": "B"}]}],
            [{"label": "A", "value": 3, "nodes": [{"label": "B"}], "open": True}],
        ]
    },
    "diagram": {
        "nodes": [
            [{"id": "a"}, {"id": "b"}],
            [{"id": "a", "label": "Pack", "style": "danger"}, {"id": "b"}],
        ],
        "edges": [
            [{"source": "a", "target": "b"}],
            [{"source": "a", "target": "b", "label": "95 %"}],
        ],
        "direction": ["right", "down"],
    },
    "bar_chart": {**_SERIES, "stacked": [False, True], "horizontal": [False, True]},
    "line_chart": {**_SERIES, "stacked": [False, True], "area": [False, True]},
    "pie_chart": {
        **_SHARED,
        "labels": _LABELS,
        "values": [[1, None], [3, 4]],
        "ring": [False, True],
    },
    "scatter_chart": {
        **_SHARED,
        "series": [
            [{"name": "A", "points": [{"x": 1, "y": 2}, {"x": 2, "y": 9}]}],
            [{"name": "A", "points": [{"x": 1, "y": 9}, {"x": 2, "y": 2}]}],
        ],
        "x_label": [None, "Weight"],
        "y_label": [None, "Price"],
    },
    "radar_chart": {**_SERIES, "max": [None, 9]},
    "gauge_chart": {
        **_SHARED,
        "value": [30, 50],
        "min": [0, 10],
        "max": [100, 90],
        "label": [None, "Shelves"],
        "limits": [[], [{"value": 20, "style": "danger"}]],
    },
    "heatmap_chart": {
        **_SHARED,
        "columns": [["a", "b"], ["c", "d"]],
        "rows": [["e", "f"], ["g", "h"]],
        "values": [[[1, 2], [3, None]], [[4, 2], [3, None]]],
    },
}
NOT_IN_THE_TERMINAL = {
    # Its bars always lie, its parts are always bars, and its arrows are lines of text
    ("bar_chart", "horizontal"),
    ("pie_chart", "ring"),
    ("diagram", "direction"),
    # They are checked when a button sends the answer, and the arrow keys use the step
    ("number_input", "min"),
    ("number_input", "max"),
    ("number_input", "step"),
    ("date_input", "min"),
    ("date_input", "max"),
    ("time_input", "min"),
    ("time_input", "max"),
    ("slider", "step"),
}
IS_BOX = {w.model_fields["type"].default for w in WIDGETS if issubclass(w, Box)}


def _combinations(name: str) -> Iterator[tuple[tuple[int, ...], dict[str, Any]]]:
    """Build a widget with every combination of its settings, and the number of each."""
    settings = SETTINGS[name]
    for numbers in itertools.product(*(range(len(v)) for v in settings.values())):
        chosen = zip(settings.items(), numbers, strict=True)
        widget = {field: values[number] for (field, values), number in chosen}
        if widget.get("time"):
            for field in ("value", "min", "max"):
                if widget[field] is not None:
                    widget[field] += "T14:30"
        if widget.get("range") and widget["value"] is not None:
            widget["value"] = [widget["value"]] * 2
        if widget.get("multiple") and widget["value"] is not None:
            widget["value"] = [widget["value"]]
        if name in IS_BOX | {"button"}:
            widget = {"id": "one", "label": "One", **widget}
        yield numbers, {"type": name, **widget}


def _check_each_setting(
    name: str,
    drawn: dict[tuple[int, ...], str],
    without: Collection[tuple[str, str]] = (),
) -> None:
    """Compare each two drawings that differ in one setting."""
    for numbers, look in drawn.items():
        for place, number in enumerate(numbers):
            field = list(SETTINGS[name])[place]
            if (name, field) in without:
                continue
            for other in range(number):
                near = (*numbers[:place], other, *numbers[place + 1 :])
                assert look != drawn[near], f"{name}.{field} at {numbers}"


def test_every_field_is_tried() -> None:
    """A new field needs its two values above."""
    for widget in WIDGETS:
        name = widget.model_fields["type"].default
        apart = {"type", "id"} | (BOX_FIELDS if name in IS_BOX else set())
        apart |= {"value", "checks"} if name == "button" else set()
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
                    e.tag,
                    sorted(e.classes),
                    dict(e.style),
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

    console = Console(width=78, color_system="truecolor")

    def look(widget: Widget) -> Any:
        parts = (
            "value",
            "text",
            "placeholder",
            "password",
            "source",
            "chosen",
            "collapsed",
            "progress",
            "active",
        )
        seen = {part: str(getattr(widget, part, "")) for part in parts}
        # What stands in the lines of a list and a tree
        if isinstance(widget, OptionList):
            seen["lines"] = str([str(option.prompt) for option in widget.options])
        elif isinstance(widget, Select):
            seen["lines"] = str([str(prompt) for prompt, _ in widget._options])
        elif isinstance(widget, Tree):
            nodes = widget._tree_nodes.values()
            seen["lines"] = str([(str(n.label), n.is_expanded) for n in nodes])
        shown: Any = widget.render()
        if is_renderable(shown) and not isinstance(widget, Bar):
            options = console.options.update(width=78)
            pieces = console.render(shown, options)
            shown = [(piece.text, str(piece.style)) for piece in pieces]
        width = str(widget.styles.width)
        return type(widget).__name__, sorted(widget.classes), seen, str(shown), width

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
    _check_each_setting(name, drawn, NOT_IN_THE_TERMINAL)


# Every text of every widget on both channels

HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }} {b} [@click=app.quit]x[/] \x1b[2J"
EXACT = {"better", "direction", "look", "status", "style", "type", "url"}
"""Fields that take one of a few words, or an address, which `test_models.py` tries."""


def _with_hostile_text(value: Any, key: str = "", kind: str = "") -> Any:
    """Add the hostile text to every string that an agent may choose."""
    if isinstance(value, dict):
        kind = value.get("type", kind)
        if key == "badges":
            return {f"{name} {HOSTILE}": style for name, style in value.items()}
        return {k: _with_hostile_text(v, k, kind) for k, v in value.items()}
    if isinstance(value, list):
        return [_with_hostile_text(one, key, kind) for one in value]
    is_time = kind in ("date_input", "time_input") and key in ("value", "min", "max")
    if not isinstance(value, str) or key in EXACT or is_time:
        return value
    return f"{value} {HOSTILE}"


def _full(name: str) -> dict[str, Any]:
    """Build a widget in which every field is filled in."""
    *_, (_, widget) = _combinations(name)
    return {**widget, "help": "Why", "required": True} if name in IS_BOX else widget


class _Tags(HTMLParser):
    """Lists the tags and the attributes of an HTML text."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.names: set[str] = set()
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.names |= {tag, *(name for name, _ in attrs)}


@pytest.mark.parametrize("name", list(SETTINGS))
async def test_hostile_text_on_the_web(name: str) -> None:
    """It is text: no tag, no property of an element and no code comes from it."""
    drawn: list[Any] = []

    def page() -> None:
        for widget in (_full(name), _with_hostile_text(_full(name))):
            card = Card.model_validate({"widgets": [widget]})
            tiles = "https://tiles.example.com/{z}/{x}/{y}.png"
            media = Media(map_tiles=tiles)
            drawn.append(web.draw_card(card, media=media))

    async with user_simulation(page) as user:
        await user.open("/")
    good, hostile = (list(card.descendants()) for card in drawn)
    assert [e.tag for e in good] == [e.tag for e in hostile]
    found = str([(e.props, e._text) for e in hostile])
    # In Markdown, a link takes the place of a picture
    assert name in ("divider", "markdown") or "onerror" in found
    for one, other in zip(good, hostile, strict=True):
        assert set(one.props) == set(other.props)
        html = other.props.get("innerHTML", "")
        names = _Tags(html).names
        assert not {n for n in names if n in ("img", "script") or n.startswith("on")}
        if isinstance(other, ui.markdown):
            assert other.props["sanitize"] is True
        if isinstance(other, ui.mermaid):
            assert "<" not in other.content
        if isinstance(other, ui.echart):
            assert other.options["tooltip"]["renderMode"] == "richText"
            assert "onerror" in other.props["aria-label"]
            # A name that starts with a colon would be run as JavaScript
            assert '":' not in json.dumps(list(_keys(other.options)))
            assert not other.options["aria"]["enabled"]


async def test_the_braces_of_an_agent_are_no_names_of_echarts() -> None:
    """ECharts would write the name of a part in their place."""
    pie = _with_hostile_text(widget_example("pie_chart").payload)
    card = Card.model_validate({"widgets": [pie]})
    async with user_simulation(lambda: web.draw_card(card)) as user:
        await user.open("/")
        with user:
            (chart,) = ElementFilter(kind=ui.echart)
        form = chart.options["tooltip"]["formatter"]
        assert form.startswith("{b}: {c} ")
        assert "{b}" not in form.removeprefix("{b}")


@pytest.mark.parametrize("name", [name for name in SETTINGS if name != "divider"])
async def test_hostile_text_in_the_terminal(name: str) -> None:
    """It is no markup, it runs no action, and it holds no control characters."""
    app = _CardApp(_with_hostile_text(_full(name)))
    async with app.run_test(size=(400, 80)) as pilot:
        await pilot.pause()
        lines = app.screen._compositor.render_strips()
        text = "\n".join(strip.text for strip in lines)
        assert "[@click=app.quit]x[/]" in text
        assert "\x1b" not in text
        for strip in lines:
            assert not any(
                part.style and part.style.meta.get("@click") for part in strip
            )


@pytest.mark.parametrize("name", sorted(IS_BOX))
async def test_every_box_has_its_name_and_its_help(name: str) -> None:
    """A reader hears the name of a box, its help, and that it is required."""
    box = {**_full(name), "label": "Reason", "help": "Write why"}
    card = Card.model_validate({"widgets": [box]})
    async with user_simulation(lambda: web.draw_card(card)) as user:
        await user.open("/")
        await user.should_see("Write why")
        with user:
            elements = {element.html_id: element for element in ElementFilter()}
        described = [e for e in elements.values() if "aria-describedby" in e.props]
        (named,) = described
        helped, problem = named.props["aria-describedby"].split()
        assert elements[helped]._text == "Write why"
        assert elements[problem].props["role"] == "alert"
        labels = [e for e in elements.values() if e.props.get("for") == named.html_id]
        if labels:
            words = [e._text for e in labels[0].descendants()]
            assert words == ["Reason", "(required)"]
        elif name == "checkbox":
            assert named._text == "Reason (required)" or "Reason (required)" in str(
                named.props
            )
        else:
            assert named.props["aria-label"] == "Reason"
        if name != "checkbox":
            assert named.props["aria-required"] == "true"
    app = _CardApp(box)
    async with app.run_test(size=(80, 30)) as pilot:
        await pilot.pause()
        text = "\n".join(s.text for s in app.screen._compositor.render_strips())
        assert "Reason" in text
        assert "(required)" in text
        assert "Write why" in text


# The boxes and the charts of 0.3.0 on both channels

BOXES: list[dict[str, Any]] = [
    {"type": "number_input", "id": "number", "label": "One"},
    {"type": "date_input", "id": "date", "label": "One"},
    {"type": "time_input", "id": "time", "label": "One"},
    {
        "type": "password_input",
        "id": "password",
        "label": "One",
    },
]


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


async def test_a_gap_is_never_a_zero() -> None:
    """The bar, the point or the part is not there, and the terminal shows a dash."""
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
        strips = app.screen._compositor.render_strips()
        ends = [strip.text.split() for strip in strips]
        assert [line[-1] for line in ends if line[:1] == ["Tue"]] == ["–", "–"]
        assert [line[-1] for line in ends if line[:1] == ["Wed"]] == ["0", "(0)"]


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
    files = [
        (await session.export(session.thread_id, form)).text
        for form in ("markdown", "json")
    ]
    assert store.list_conversations(search="hunter2") == []
    for place in (shown, found[1], events, lines, *files):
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
