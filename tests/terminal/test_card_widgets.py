"""What the widgets of a card do in the terminal, with the keyboard alone."""

import asyncio
import base64
import io
import logging
from typing import Any, Literal

import httpx
import pytest
from PIL import Image as Pillow
from terminal_screen import screen_text
from textual.app import App
from textual.widgets import Button, Input, Label, Static, TextArea
from textual.widgets._progress_bar import Bar
from textual_image import renderable
from textual_image.renderable import halfcell, tgp

from ag_ui_kit import (
    Card,
    ComponentRegistry,
    CustomWidget,
    Media,
    ScriptedAgent,
)
from ag_ui_kit.client.scripted import ask_approval, call_tool, say, set_state
from ag_ui_kit.models import widget_example
from ag_ui_kit.terminal import ChatApp, draw_card, pictures
from ag_ui_kit.terminal.app import MessageBox
from ag_ui_kit.terminal.cards import CardControl, card_values, check_card
from ag_ui_kit.terminal.cards.data import CardTree, TablePages
from ag_ui_kit.terminal.cards.layout import CardPart, CardTabs
from ag_ui_kit.terminal.theme import contrast, themes_of

GO = {"type": "button", "id": "go", "label": "Go"}
OPTIONS = [{"label": "Late", "value": "late"}, {"label": "Lost", "value": "lost"}]


class _CardApp(App[None]):
    """Shows one card, and lists what a choice sends."""

    def __init__(self, *widgets, takes=True, **options):
        super().__init__()
        self.card = Card.model_validate({"widgets": list(widgets)})
        self.options, self.takes = options, takes
        self.got = []
        self.opened = []

    def compose(self):
        yield draw_card(self.card, **self.options)

    def on_card_control_given(self, event):
        self.got.append((event.box.box.id, event.box.answer()))
        event.box.settle(is_taken=self.takes)

    def open_url(self, url, *, new_tab=True):
        self.opened.append(url)


def _box(kind, **settings):
    return {"type": kind, "id": "x", "label": "Name", **settings}


async def _drawn(*widgets, width=80, **options):
    app = _CardApp(*widgets, **options)
    async with app.run_test(size=(width, 60)) as pilot:
        await pilot.pause()
        return screen_text(app)


# Charts


@pytest.mark.parametrize("width", [40, 80, 120])
async def test_a_line_chart_has_both_axes_at_every_width(width):
    text = await _drawn(widget_example("line_chart").payload, width=width)
    lines = [line.rstrip() for line in text.split("\n")]
    assert max(map(len, lines)) <= width
    marks = [line.split()[0] for line in lines if "┤" in line]
    assert marks == ["40", "30", "20", "10", "0"]
    below = next(line for line in lines if "09:00" in line)
    assert "13:00" in below
    assert any("⠀" < sign <= "⣿" for sign in text)


@pytest.mark.parametrize("width", [40, 80, 120])
async def test_the_bars_have_the_shares_of_their_values(width):
    text = await _drawn(widget_example("bar_chart").payload, width=width)
    rows = [line for line in text.split("\n") if "█" in line]
    lengths = {line.split()[-2]: line.count("█") for line in rows}
    assert lengths["9"] < lengths["12"] < lengths["18"]
    assert lengths["9"] * 2 == pytest.approx(lengths["18"], abs=1)
    assert all(line.rstrip().endswith("min") for line in rows)


async def test_a_bar_below_zero_goes_to_the_left():
    series = [{"name": "Change", "values": [4, -4]}]
    text = await _drawn(
        {"type": "bar_chart", "labels": ["up", "down"], "series": series}
    )
    up, down = (line for line in text.split("\n") if "█" in line)
    assert up.index("█") > down.rindex("█")
    assert "-4" in down


async def test_series_differ_by_a_sign_and_not_only_by_a_colour():
    series = [{"name": name, "values": [1, 2]} for name in ("One", "Two")]
    shared = {"labels": ["a", "b"], "series": series}
    text = await _drawn(
        {"type": "line_chart", **shared},
        {"type": "bar_chart", **shared, "stacked": True},
    )
    assert "● One  ■ Two" in text
    assert "█ One  ▓ Two" in text


async def test_a_pie_shows_the_share_and_the_number():
    text = await _drawn(widget_example("pie_chart").payload)
    assert "30% (12 orders)" in text


async def test_a_gauge_says_which_limit_it_has_passed():
    text = await _drawn(widget_example("gauge_chart").payload)
    assert "⚠ 82 %" in text
    assert "✕ ≥ 90 %" in text


async def test_charts_of_extreme_numbers_are_drawn():
    many = [{"name": "n", "values": [0.1, None, 1e12, -1e-9]}]
    labels = ["a", "b", "c", "d"]
    for kind in ("bar_chart", "line_chart"):
        await _drawn({"type": kind, "labels": labels, "series": many}, width=20)
        one = [{"name": "n", "values": [0]}]
        await _drawn({"type": kind, "labels": ["a"], "series": one})
    points = [{"name": "n", "points": [{"x": 5, "y": 5}]}]
    assert "5" in await _drawn({"type": "scatter_chart", "series": points})


@pytest.mark.parametrize(
    "ys",
    [[1e17], [3e16, 3e16], [1e-323, 0], [5e-324], [-1e299, 1e299], [1e12 + 0.5]],
    ids=["large", "equal", "tiny", "smallest", "wide", "close"],
)
async def test_a_chart_of_any_numbers_is_drawn(ys):
    points = [{"x": y, "y": y} for y in ys]
    text = await _drawn(
        {"type": "scatter_chart", "series": [{"name": "n", "points": points}]},
        {
            "type": "line_chart",
            "labels": [str(n) for n in range(len(ys))],
            "series": [{"name": "n", "values": ys}],
        },
    )
    assert text.count("●") >= len(set(ys)) - (1e-323 in ys)
    assert text.count("└") == 2


async def test_points_that_differ_little_are_all_drawn():
    points = [{"x": 1_700_000_000_000 + n, "y": 1e12 + n} for n in range(6)]
    text = await _drawn(
        {"type": "scatter_chart", "series": [{"name": "n", "points": points}]}
    )
    assert text.count("●") == 6


async def test_the_shaded_numbers_are_never_cut():
    names = [str(n) for n in range(24)]
    text = await _drawn(
        {
            "type": "heatmap_chart",
            "columns": names,
            "rows": ["Mon"],
            "values": [list(range(10, 34))],
        },
        width=90,
    )
    assert "…" not in text
    assert all(str(n) in text for n in range(10, 34))


async def test_the_points_of_one_series_can_be_seen():
    points = [{"x": 1, "y": 4}, {"x": 5, "y": 9}]
    series = [{"name": "A", "points": points}]
    assert (await _drawn({"type": "scatter_chart", "series": series})).count("●") == 2


# Look


def _theme(app):
    dark = themes_of(None)[0]
    app.register_theme(dark)
    app.theme = dark.name


async def test_the_rest_of_a_progress_bar_is_visible():
    app = _CardApp(widget_example("progress").payload)
    async with app.run_test(size=(60, 10)) as pilot:
        _theme(app)
        await pilot.pause()
        style = app.query_one(Bar).get_component_rich_style("bar--bar")
        assert style.bgcolor.name == app.theme_variables["border-blurred"].lower()


async def test_a_dangerous_button_can_be_read():
    app = _CardApp({"type": "button", "id": "x", "label": "Cancel", "style": "danger"})
    async with app.run_test(size=(60, 10)) as pilot:
        _theme(app)
        await pilot.pause()
        styles = app.query_one(Button).styles
        assert contrast(styles.color.hex, styles.background.hex) >= 4.5


async def test_a_button_stands_beside_the_box_and_not_beside_its_label():
    app = _CardApp({"type": "actions", "items": [_box("input"), GO]})
    async with app.run_test(size=(60, 10)) as pilot:
        await pilot.pause()
        assert app.query_one(Button).region.y == app.query_one(Input).region.y


# Data


async def test_a_long_table_turns_its_pages():
    rows = [[f"row {n}"] for n in range(12)]
    app = _CardApp({"type": "table", "columns": ["n"], "rows": rows, "page_size": 5})
    async with app.run_test(size=(80, 30)) as pilot:
        app.query_one(TablePages).focus()
        assert "1 to 5 of 12" in screen_text(app)
        await pilot.press("right", "right", "right")
        await pilot.pause()
        text = screen_text(app)
        assert "11 to 12 of 12" in text
        assert "row 11" in text
        assert "row 4" not in text
        await pilot.press("left")
        await pilot.pause()
        assert "6 to 10 of 12" in screen_text(app)


async def test_a_tree_opens_and_closes_with_the_arrow_keys():
    app = _CardApp(widget_example("tree").payload)
    async with app.run_test(size=(80, 30)) as pilot:
        app.query_one(CardTree).focus()
        await pilot.press("down", "left")
        await pilot.pause()
        assert "2026-12-29.csv" not in screen_text(app)
        await pilot.press("right")
        await pilot.pause()
        assert "2026-12-29.csv" in screen_text(app)


async def test_a_code_cannot_end_its_own_block():
    text = await _drawn(
        {"type": "code", "text": "a\n```\n# Title\n````", "language": "x`\n# y"}
    )
    assert "# Title" in text
    assert text.count("```") == 2


async def test_the_lines_of_a_diff_have_colours():
    app = _CardApp({"type": "code", "text": " a: 1\n-b: 2\n+b: 3", "language": "diff"})
    async with app.run_test(size=(40, 10)) as pilot:
        await pilot.pause()
        colours = {}
        for strip in app.screen._compositor.render_strips():
            for segment in strip:
                for text in ("a: 1", "-b: 2", "+b: 3"):
                    if text in segment.text:
                        colours[text] = segment.style.color.triplet
        assert colours["-b: 2"].red > colours["-b: 2"].green
        assert colours["+b: 3"].green > colours["+b: 3"].red
        assert colours["a: 1"].red == pytest.approx(colours["a: 1"].green, abs=10)


# Containers


async def test_tabs_and_parts_open_with_the_keyboard():
    app = _CardApp(
        widget_example("tabs").payload, widget_example("collapsible").payload
    )
    async with app.run_test(size=(80, 30)) as pilot:
        await pilot.press("right")
        await pilot.pause()
        assert app.query_one(CardTabs).number == 1
        assert "Ann Lee, Bremen" in screen_text(app)
        await pilot.press("tab", "enter")
        await pilot.pause()
        assert not app.query_one(CardPart).collapsed
        assert "The wait is the mean" in screen_text(app)


async def test_a_carousel_moves_with_the_arrow_keys():
    names = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth"]
    slides = [[{"type": "section", "title": name}] for name in names]
    app = _CardApp({"type": "carousel", "slides": slides})
    async with app.run_test(size=(60, 20)) as pilot:
        await pilot.pause()
        assert "Sixth" not in screen_text(app)
        app.query_one(".card-slides").focus()
        await pilot.press("right")
        await pilot.wait_for_scheduled_animations()
        assert "First" not in screen_text(app)
        assert "Third" in screen_text(app)
        await pilot.press(*["right"] * 6)
        await pilot.wait_for_scheduled_animations()
        assert "Sixth" in screen_text(app)
        await pilot.press(*["left"] * 6)
        await pilot.wait_for_scheduled_animations()
        assert "First" in screen_text(app)


async def test_an_empty_line_stands_below_the_names_of_the_tabs():
    app = _CardApp(widget_example("tabs").payload)
    async with app.run_test(size=(80, 30)) as pilot:
        await pilot.pause()
        lines = [line.strip() for line in screen_text(app).split("\n")]
        line = next(n for n, text in enumerate(lines) if "━" in text)
        assert lines[line + 1] == ""
        assert lines[line + 2].startswith("Order")


async def test_columns_of_very_different_widths_are_drawn():
    texts = [[{"type": "text", "text": word}] for word in ("Left", "Right")]
    text = await _drawn({"type": "columns", "columns": texts, "widths": [1e-5, 1e20]})
    assert "Right" in text


async def test_an_option_without_a_value_is_ticked_only_by_the_user():
    options = [{"label": "None", "value": ""}, *OPTIONS]
    app = _CardApp(_box("select", options=options, look="list"))
    async with app.run_test(size=(80, 40)) as pilot:
        await pilot.pause()
        assert "(x)" not in screen_text(app)
        assert app.query_one(CardControl).answer() is None


async def test_columns_stand_below_each_other_in_a_narrow_terminal():
    app = _CardApp(widget_example("columns").payload)
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause()
        lines = screen_text(app).split("\n")
        assert any("From" in line and "To" in line for line in lines)
        await pilot.resize_terminal(79, 30)
        await pilot.pause()
        lines = screen_text(app).split("\n")
        assert not any("From" in line and "To" in line for line in lines)


# What an answer sends


@pytest.mark.parametrize(
    ("widget", "keys", "sent"),
    [
        (_box("checkbox"), ["space"], [True]),
        (_box("checkbox", look="switch"), ["space"], [True]),
        (_box("select", options=OPTIONS), ["enter", "down", "down", "enter"], ["lost"]),
        (_box("select", options=OPTIONS, look="list"), ["down", "enter"], ["lost"]),
        (
            _box("select", options=OPTIONS, multiple=True),
            ["space", "down", "space"],
            [["late"], ["late", "lost"]],
        ),
        (_box("rating"), ["right", "right", "right", "enter"], [3]),
        (_box("rating"), ["4"], [4]),
        (_box("rating", max=10), ["0"], [10]),
        (_box("rating", max=3), ["9"], []),
        (_box("slider", value=5), ["up", "up", "enter"], [7]),
        (_box("slider", step=0.1, value=0.2), ["up", "enter"], [0.3]),
        (_box("slider", max=5, value=5), ["up", "enter"], []),
        (_box("slider", max=5), ["9", "enter"], []),
        (_box("slider"), ["down", "enter"], [0]),
        (_box("input"), ["a", "enter"], []),
        (_box("number_input"), ["1", "enter"], []),
        (_box("tags_input"), ["a", "enter"], []),
    ],
)
async def test_a_choice_is_sent_at_once_and_a_typed_text_is_not(widget, keys, sent):
    app = _CardApp(widget)
    async with app.run_test(size=(80, 30)) as pilot:
        app.query(".card-field").first().focus()
        await pilot.press(*keys)
        await pilot.pause()
        assert app.got == [("x", one) for one in sent]


async def test_a_number_is_sent_when_the_user_leaves_its_box():
    after = _box("input") | {"id": "y"}
    app = _CardApp(_box("slider"), _box("rating") | {"id": "z"}, after)
    async with app.run_test(size=(80, 30)) as pilot:
        app.query(".card-field").first().focus()
        await pilot.press("7", "tab", "right", "right", "tab")
        await pilot.pause()
        assert app.got == [("x", 7), ("z", 2)]


async def test_with_a_button_a_choice_waits():
    app = _CardApp(_box("checkbox"), GO)
    async with app.run_test(size=(80, 30)) as pilot:
        app.query(".card-field").first().focus()
        await pilot.press("space")
        await pilot.pause()
        assert app.got == []
        assert card_values(app.screen) == {"x": True}


@pytest.mark.parametrize(
    ("widget", "keys", "known"),
    [
        (_box("checkbox"), ["space"], False),
        (
            _box("select", options=OPTIONS, value="late"),
            ["enter", "down", "enter"],
            "late",
        ),
        (
            _box("select", options=OPTIONS, value="late", look="list"),
            ["down", "enter"],
            "late",
        ),
        (_box("rating", value=2), ["4"], 2),
        (_box("slider", value=5), ["up", "enter"], 5),
    ],
    ids=["box", "menu", "circles", "stars", "slider"],
)
async def test_a_refused_choice_goes_back(widget, keys, known):
    app = _CardApp(widget, takes=False)
    async with app.run_test(size=(80, 30)) as pilot:
        app.query(".card-field").first().focus()
        await pilot.press(*keys)
        await pilot.pause()
        assert len(app.got) == 1
        assert card_values(app.screen) == {"x": known}


async def test_a_menu_for_several_options_is_searched_and_ticked():
    options = [{"label": f"Reason {n}", "value": str(n)} for n in range(30)]
    select = _box("select", options=options, multiple=True, look="menu", search=True)
    app = _CardApp(select, GO)
    async with app.run_test(size=(80, 40)) as pilot:
        await pilot.press("enter", "tab", *"reason 17", "tab", "space")
        await pilot.pause()
        text = screen_text(app)
        assert "[x] Reason 17" in text
        assert "Reason 18" not in text
        assert card_values(app.screen) == {"x": ["17"]}
        await pilot.press("shift+tab", *"zz")
        await pilot.pause()
        assert "Nothing found" in screen_text(app)
        assert card_values(app.screen) == {"x": ["17"]}


async def test_a_range_has_two_boxes_and_words_have_commas():
    app = _CardApp(
        _box("date_input", range=True),
        _box("slider", range=True) | {"id": "y"},
        _box("tags_input") | {"id": "z"},
    )
    async with app.run_test(size=(80, 40)) as pilot:
        app.query(Input).first().focus()
        for text in ("2026-12-29", "2026-12-30", "3", "9", "gift, late,gift"):
            await pilot.press(*text, "tab")
        await pilot.pause()
        assert card_values(app.screen) == {
            "x": ["2026-12-29", "2026-12-30"],
            "y": [3, 9],
            "z": ["gift", "late"],
        }
        assert "0 to 100" in screen_text(app)


async def test_a_box_that_is_wrong_says_why_and_takes_the_focus():
    inside = _box("number_input", min=2)
    tabs = [{"label": "One", "widgets": []}, {"label": "Two", "widgets": [inside]}]
    app = _CardApp({"type": "tabs", "tabs": tabs}, GO)
    async with app.run_test(size=(80, 30)) as pilot:
        app.query_one(Input).value = "1"
        await pilot.pause()
        assert not check_card(app.screen)
        await pilot.pause(0.1)
        assert "Name must be 2 or more" in screen_text(app)
        assert app.focused is app.query_one(Input)
        await pilot.press("3")
        await pilot.pause()
        assert "must be" not in screen_text(app)
        assert check_card(app.screen)


# In the chat


async def _idle(app, pilot):
    async with asyncio.timeout(10):
        await pilot.pause()
        while app.session.status == "running":
            await pilot.pause(0.01)
        await pilot.pause(0.05)


async def _send(app, pilot, text):
    app.query_one("#message", MessageBox).text = text
    app.query_one("#message", MessageBox).focus()
    await pilot.press("enter")
    await _idle(app, pilot)


async def _press(app, pilot, label):
    names = {str(b.label).removeprefix("› "): b for b in app.query(Button)}
    names[label].press()
    await _idle(app, pilot)


async def test_a_button_sends_nothing_while_a_box_is_empty():
    cards = ComponentRegistry()
    widgets = [
        _box("input", required=True),
        GO,
        {"type": "button", "id": "no", "label": "Not now", "checks": False},
    ]
    cards.tool("ask")(lambda _: Card.model_validate({"widgets": widgets}))
    script = [[call_tool("ask", result={})], [say("Sent.")], [say("Left.")]]
    agent = ScriptedAgent(script)
    app = ChatApp(agent, cards=cards)
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot, "Ask")
        await _press(app, pilot, "Go")
        assert len(agent.inputs) == 1
        assert "Name is missing" in screen_text(app)
        await _press(app, pilot, "Not now")
        assert len(agent.inputs) == 2


async def test_deny_works_beside_an_empty_box():
    cards = ComponentRegistry()
    card = Card.model_validate({"widgets": [_box("input", required=True)]})
    cards.approval("cancel")(lambda _: card)
    agent = ScriptedAgent([[ask_approval("cancel", {})], [say("Kept.")]])
    app = ChatApp(agent, cards=cards)
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot, "Cancel")
        await _press(app, pilot, "Approve")
        assert len(agent.inputs) == 1
        await _press(app, pilot, "Deny")
        assert "Kept." in screen_text(app)


async def test_a_new_drawing_keeps_what_the_user_did():
    def draw(state):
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
        [set_state({"order": {"count": 1, "city": "Bonn"}})],
        [set_state({"order": {"count": 2, "city": "Kiel"}})],
    ]
    app = ChatApp(ScriptedAgent(script), cards=cards)
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot, "Go")
        app.query_one(CardTabs).active = "tab-1"
        app.query_one(CardPart).collapsed = False
        note, city, code = app.query("CardGroup Input").results(Input)
        note.value, city.value, code.value = "Ring twice", "Köln", "secret"
        await pilot.pause()
        await _send(app, pilot, "Again")
        assert "Count 2" in screen_text(app)
        note, city, code = app.query("CardGroup Input").results(Input)
        assert (note.value, city.value, code.value) == ("Ring twice", "Kiel", "")
        assert app.query_one(CardTabs).number == 1
        assert not app.query_one(CardPart).collapsed


async def test_the_cursor_stays_in_its_box_when_the_card_is_drawn_again():
    cards = ComponentRegistry()
    boxes = [_box("input"), _box("input", multiline=True) | {"id": "y"}]
    cards.state("/n")(
        lambda n: Card.model_validate(
            {"widgets": [{"type": "text", "text": f"Count {n}"}, *boxes]}
        )
    )
    agent = ScriptedAgent([[set_state({"n": 1})], [set_state({"n": 2})]])
    app = ChatApp(agent, cards=cards)
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot, "Go")
        app.query_one("CardGroup Input", Input).focus()
        await pilot.press(*"abc", "left")
        await app.session.send("Again")
        await _idle(app, pilot)
        assert "Count 2" in screen_text(app)
        await pilot.press("X")
        await pilot.pause()
        assert app.query_one("CardGroup Input", Input).value == "abXc"
        assert app.query_one("CardGroup TextArea", TextArea).text == ""


@pytest.mark.parametrize("is_long", [False, True])
async def test_a_box_keeps_the_focus_when_it_gets_more_or_fewer_lines(is_long):
    cards = ComponentRegistry()
    cards.state("/long")(
        lambda long: Card.model_validate({"widgets": [_box("input", multiline=long)]})
    )
    states = [[set_state({"long": is_long})], [set_state({"long": not is_long})]]
    app = ChatApp(ScriptedAgent(states), cards=cards)
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot, "Go")
        app.query_one("CardGroup .card-field").focus()
        await pilot.press(*"abc")
        await app.session.send("Again")
        await _idle(app, pilot)
        assert isinstance(app.focused, Input if is_long else TextArea)
        assert "abc" in screen_text(app)


# Widgets of the application


class _Seats(CustomWidget):
    """The seats of a hall."""

    type: Literal["hall.seats"] = "hall.seats"
    rows: list[str]


SEATS: dict[str, Any] = {
    "type": "hall.seats",
    "rows": ["A", "B"],
    "text": "Rows A and B",
}


async def test_the_function_of_the_application_draws_its_widget():
    components = ComponentRegistry()
    components.widget(_Seats)(lambda seats: Label(f"{len(seats.rows)} rows"))
    text = await _drawn(SEATS, components=components)
    assert "2 rows" in text
    assert "Rows A and B" not in text


@pytest.mark.parametrize("wrong", [lambda _: 1 / 0, lambda _: "a text"])
async def test_a_widget_without_its_function_is_a_text(wrong, caplog):
    components = ComponentRegistry()
    components.widget(_Seats)(wrong)
    unknown = {"type": "hologram", "depth": 3}
    with caplog.at_level(logging.ERROR, logger="ag_ui_kit.terminal"):
        text = await _drawn(SEATS, unknown, components=components)
    assert "hall.seats" in caplog.text
    assert "Rows A and B" in text
    assert "This chat cannot show hologram." in text


# Links and pictures


async def test_a_link_opens_with_enter():
    app = _CardApp(widget_example("links").payload, widget_example("video").payload)
    async with app.run_test(size=(80, 30)) as pilot:
        await pilot.press("enter", "tab", "tab", "enter")
        await pilot.pause()
        assert app.opened == [
            "https://example.com/returns",
            "https://example.com/orders/packing.mp4",
        ]


@pytest.mark.parametrize("numbered", [False, True])
async def test_the_text_of_a_link_starts_below_its_title(numbered):
    link = {"title": "Returns", "url": "https://example.com", "text": "Two weeks"}
    app = _CardApp({"type": "links", "items": [link], "numbered": numbered})
    async with app.run_test(size=(80, 30)) as pilot:
        await pilot.pause()
        lines = [strip.text for strip in app.screen._compositor.render_strips(app.size)]
        starts = [
            line.index(word)
            for word in ("Returns", "https", "Two weeks")
            for line in lines
            if word in line
        ]
        assert len(starts) == 3
        assert len(set(starts)) == 1


def _png(size=(40, 30), form="PNG"):
    data = io.BytesIO()
    Pillow.new("RGB", size, "#1d4ed8").save(data, form)
    return data.getvalue()


def _address(data):
    return f"data:image/png;base64,{base64.b64encode(data).decode()}"


@pytest.fixture
def servers(monkeypatch):
    """Answer each request from here, and list the addresses."""
    asked = []
    answers = {"/a.png": httpx.Response(200, content=_png())}

    def answer(request):
        asked.append(str(request.url))
        return answers.get(request.url.path, httpx.Response(404))

    original = httpx.AsyncClient

    def client(**options):
        return original(transport=httpx.MockTransport(answer), **options)

    monkeypatch.setattr(pictures.httpx, "AsyncClient", client)
    asked_and_answers = (asked, answers)
    return asked_and_answers


async def _with_pictures(app):
    """Return whether the card has a picture, once it had the time to load."""
    async with app.run_test(size=(80, 30)) as pilot:
        await pilot.pause()
        async with asyncio.timeout(10):
            await app.workers.wait_for_complete()
        await pilot.pause()
        return bool(app.query(".card-picture")), screen_text(app)


async def test_a_terminal_that_cannot_draw_shows_the_words(servers):
    asked, _ = servers
    url = "https://images.example.com/a.png"
    picture = {"type": "image", "url": url, "alt": "A parcel", "caption": "Side"}
    media = Media(picture_hosts=["images.example.com"])
    has_picture, text = await _with_pictures(_CardApp(picture, media=media))
    assert not has_picture
    assert "[Image] A parcel" in text
    assert "Side" in text
    assert url in text
    assert asked == []


async def test_a_terminal_that_can_draw_loads_only_from_named_servers(
    servers, monkeypatch
):
    asked, _ = servers
    monkeypatch.setattr(pictures, "can_draw", lambda: True)
    media = Media(picture_hosts=["images.example.com"])
    good = "https://images.example.com/a.png"
    for url, is_drawn in (
        (good, True),
        (_address(_png()), True),
        ("https://other.example.com/a.png", False),
        ("https://images.example.com.evil.example/a.png", False),
        ("https://images.example.com@evil.example/a.png", False),
        ("https://[images.example.com", False),
    ):
        picture = {"type": "image", "url": url, "alt": "A parcel"}
        has_picture, text = await _with_pictures(_CardApp(picture, media=media))
        assert has_picture == is_drawn, url
        assert "A parcel" in text
    assert asked == [good]


async def test_a_picture_that_cannot_be_loaded_leaves_its_words(servers, monkeypatch):
    _, answers = servers
    monkeypatch.setattr(pictures, "can_draw", lambda: True)
    monkeypatch.setattr(pictures, "_MOST_BYTES", 2000)
    monkeypatch.setattr(pictures, "_MOST_PIXELS", 5000)
    host = "https://images.example.com"
    elsewhere = {"Location": "http://127.0.0.1/a.png"}
    answers["/large"] = httpx.Response(200, content=b"x" * 3000)
    answers["/moved"] = httpx.Response(302, headers=elsewhere)
    addresses = [
        f"{host}/large",
        f"{host}/moved",
        f"{host}/missing",
        _address(_png((200, 100))),
        _address(b"no picture"),
        # A format that Pillow would read, and nobody needs
        _address(_png(form="BMP")),
    ]
    media = Media(picture_hosts=["images.example.com"])
    for url in addresses:
        picture = {"type": "image", "url": url, "alt": "A parcel"}
        has_picture, text = await _with_pictures(_CardApp(picture, media=media))
        assert not has_picture, url[:40]
        assert "A parcel" in text


def test_only_a_terminal_with_a_protocol_for_pictures_draws_them(monkeypatch):
    # The module that asks the terminal is imported by the test above or by `prepare`
    import textual_image.widget  # noqa: F401

    monkeypatch.setattr(renderable, "Image", halfcell.Image)
    assert not pictures.can_draw()
    monkeypatch.setattr(renderable, "Image", tgp.Image)
    assert pictures.can_draw()


def test_a_program_without_a_terminal_is_not_asked(monkeypatch):
    class NoTerminal(io.StringIO):
        def isatty(self):
            return False

    monkeypatch.setattr(pictures.sys, "__stdout__", NoTerminal())
    monkeypatch.delitem(pictures.sys.modules, "textual_image.widget", raising=False)
    pictures.prepare()
    assert "textual_image.widget" not in pictures.sys.modules
    assert not pictures.can_draw()


async def test_each_control_of_a_card_knows_its_widget():
    app = _CardApp(_box("input"), _box("rating") | {"id": "y"})
    async with app.run_test():
        ids = [control.box.id for control in app.query(CardControl)]
        assert ids == ["x", "y"]
        assert not app.query(Static).filter(".card-problem").first().display


@pytest.mark.parametrize("width", [50, 79, 80, 120])
async def test_the_widgets_of_a_column_are_as_wide_as_the_card(width):
    """In a narrow terminal the columns stand below each other, and a chart fits into it."""
    bars = {
        "type": "bar_chart",
        "labels": ["Today", "3 packers"],
        "series": [
            {"name": "Pick", "values": [1.7, 1.7]},
            {"name": "Pack", "values": [10.8, 0.4]},
        ],
        "stacked": True,
    }
    columns = {"type": "columns", "columns": [[GO], [bars]], "widths": [2, 3]}
    app = _CardApp(columns)
    async with app.run_test(size=(width, 30)) as pilot:
        await pilot.pause()
        screen = screen_text(app)
        assert "12.5" in screen and "2.1" in screen
        left, right = app.query(".card-columns > .card-widgets")
        assert max(left.region.right, right.region.right) <= width
        assert (left.region.y == right.region.y) == (width >= 80)
        await pilot.resize_terminal(130 - width, 30)
        await pilot.pause()
        assert "12.5" in screen_text(app)
