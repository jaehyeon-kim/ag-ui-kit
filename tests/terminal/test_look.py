"""The look of the chat in the terminal: colours, tables, spacing and narrow windows."""

import asyncio

import pytest
from terminal_screen import screen_text
from textual.app import App
from textual.theme import BUILTIN_THEMES, Theme

from ag_ui_kit import Button, Card, ComponentRegistry, ScriptedAgent, Table
from ag_ui_kit.client.scripted import ask_approval, call_tool, say
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.app import MessageBox
from ag_ui_kit.terminal.cards import CardButton, CardTable, SafeMarkdown
from ag_ui_kit.terminal.theme import (
    DARK,
    LIGHT,
    complete,
    contrast,
    first_theme,
    next_theme,
    themes_of,
)

_ROWS = [
    {"order": 1041, "customer": "Oskar Lind", "days": 3, "status": "late"},
    {"order": 1044, "customer": "Lena Fischer", "days": 2, "status": "cancelled"},
]


def _chat(script, **options):
    return ChatApp(ScriptedAgent([script]), title="Shop", **options)


async def _ask(app, pilot, text="Show"):
    app.query_one("#message", MessageBox).text = text
    await pilot.press("enter")
    async with asyncio.timeout(10):
        await pilot.pause(0.1)
        while app.session.status == "running":
            await pilot.pause(0.01)
        await pilot.pause(0.1)


def _shop():
    cards = ComponentRegistry()
    names = {
        "order": "Order",
        "customer": "Customer",
        "days": "Days late",
        "status": "Status",
    }

    @cards.tool("list_orders")
    def orders(rows):
        table = Table.from_records(rows, columns=names, badges={"late": "warning"})
        return Card(widgets=[table])

    return cards


@pytest.mark.parametrize("theme", [DARK, LIGHT], ids=["dark", "light"])
def test_every_text_can_be_read_on_every_ground(theme):
    colors = complete(theme)
    for name in ("muted", "primary", "success", "warning", "error"):
        for ground in (colors.background, colors.surface, colors.panel):
            assert contrast(colors.variables[f"text-{name}"], ground) >= 4.5, name
    on_button = colors.variables["button-color-foreground"]
    assert contrast(on_button, colors.primary) >= 4.5


def test_an_own_theme_needs_one_colour_only():
    theme = complete(Theme(name="shop", primary="#ffd166", dark=False))
    assert theme.background == LIGHT.background
    # Yellow on white could not be read, and white on yellow neither
    assert contrast(theme.variables["text-accent"], theme.background) >= 4.5
    assert theme.variables["button-color-foreground"] == "#000000"


@pytest.mark.parametrize("role", ["primary", "surface", "error"])
def test_a_value_that_is_no_colour_is_refused(role):
    theme = Theme(**{"name": "shop", "primary": "#0f766e", role: "teel"})
    with pytest.raises(ValueError, match=f"{role} of the theme 'shop' is 'teel'"):
        _chat([], theme=theme)


def test_something_else_than_a_theme_is_refused():
    with pytest.raises(TypeError, match="Pass a theme"):
        _chat([], theme="dark")


def test_two_dark_themes_are_refused():
    themes = [Theme(name=name, primary="#0f766e") for name in ("one", "two")]
    with pytest.raises(ValueError, match="a dark and a light one, not 'one', 'two'"):
        _chat([], theme=themes)


@pytest.mark.parametrize(
    ("ground", "colors", "name"),
    [
        ("", "truecolor", DARK.name),
        ("0;15", "truecolor", LIGHT.name),
        ("15;0", "256", DARK.name),
        ("", "standard", "ansi-dark"),
        ("0;15", "standard", "ansi-light"),
    ],
)
def test_the_first_theme_suits_the_terminal(monkeypatch, ground, colors, name):
    monkeypatch.setenv("COLORFGBG", ground)
    assert first_theme(themes_of(None), colors) == name


def test_the_next_theme_is_the_other_one():
    themes = themes_of(None)
    assert next_theme(themes, DARK.name) == LIGHT.name
    assert next_theme(themes, LIGHT.name) == DARK.name
    assert next_theme(themes, "ansi-light") == "ansi-dark"
    assert next_theme(themes[:1], DARK.name) == DARK.name


async def test_ctrl_t_changes_between_dark_and_light(monkeypatch):
    monkeypatch.delenv("TEXTUAL_THEME", raising=False)
    own = [
        Theme(name="shop-dark", primary="#0f766e"),
        Theme(name="shop-light", primary="#0f766e", dark=False),
    ]
    app = _chat([], theme=own)
    async with app.run_test(size=(80, 24)) as pilot:
        app.theme = "shop-dark"
        await pilot.press("ctrl+t")
        assert app.theme == "shop-light"
        assert "Light or dark" in screen_text(app)


async def test_a_single_theme_offers_no_change():
    app = _chat([], theme=Theme(name="shop", primary="#0f766e"))
    async with app.run_test(size=(80, 24)) as pilot:
        app.theme = "shop"
        await pilot.pause(0.1)
        assert "Light or dark" not in screen_text(app)


async def test_a_theme_of_the_environment_stays(monkeypatch):
    monkeypatch.setenv("TEXTUAL_THEME", "nord")
    # Textual reads the variable once, when it is imported, and gives its theme to each app
    assert _chat([]).theme == App().theme


@pytest.mark.parametrize("theme", sorted(BUILTIN_THEMES))
async def test_the_chat_opens_with_each_theme_of_textual(theme):
    app = _chat([call_tool("list_orders", {}, result=_ROWS)], cards=_shop())
    app.theme = theme
    async with app.run_test(size=(80, 24)) as pilot:
        await _ask(app, pilot)
        assert "Oskar Lind" in screen_text(app)


async def test_the_first_item_starts_at_the_top():
    app = _chat([say("Hi")])
    async with app.run_test(size=(80, 24)) as pilot:
        assert "How can I help?" in screen_text(app)
        await _ask(app, pilot, "Hello")
        lines = screen_text(app).splitlines()
        assert "Hello" in lines[2]
        assert "How can I help?" not in screen_text(app)


@pytest.mark.parametrize("width", [36, 44, 50, 80])
async def test_a_table_never_cuts_a_word(width):
    app = _chat([call_tool("list_orders", {}, result=_ROWS)], cards=_shop())
    async with app.run_test(size=(width, 40)) as pilot:
        await _ask(app, pilot)
        text = screen_text(app)
        assert all(word in text for word in ("Customer", "Fischer", "cancelled"))
        assert "…" not in text


async def test_a_table_in_an_answer_looks_like_one_in_a_card():
    text = "| Order | Days |\n|---|---|\n| 1041 | 3 |\n| 1042 | 15 |"
    app = _chat([say(text)])
    async with app.run_test(size=(80, 24)) as pilot:
        await _ask(app, pilot)
        lines = [line.strip() for line in screen_text(app).splitlines()]
        assert "Order   Days" in lines
        assert "1041       3" in lines
        assert "1042      15" in lines


async def test_quitting_during_a_run_leaves_no_error():
    # Closing takes the widgets away while the status of the chat still arrives, and an
    # error in the app would end `run_test` with that error
    for _ in range(5):
        app = _chat([say("Hi")])
        async with app.run_test(size=(80, 24)) as pilot:
            app.query_one("#message", MessageBox).text = "Hello"
            await pilot.press("enter")
        assert not app.is_running


async def test_quitting_during_a_run_logs_no_error(caplog):
    app = ChatApp(ScriptedAgent([say("word " * 400)], delay=0.005))
    async with app.run_test(size=(80, 24)) as pilot:
        app.ask("Hello")
        await pilot.pause(0.3)
        assert app.session.status == "running"
        await pilot.press("ctrl+q")
    assert "an action of the chat failed" not in caplog.text


async def test_only_the_last_part_of_an_answer_has_no_margin():
    # `:last-child` would style every part again for each new one: 42,000 characters took 41 s
    assert "last-child" not in SafeMarkdown.DEFAULT_CSS
    app = _chat([say("One.\n\nTwo.\n\n- Three\n- Four")])
    async with app.run_test(size=(80, 24)) as pilot:
        await _ask(app, pilot)
        parts = list(app.query_one(SafeMarkdown).children)
        assert len(parts) == 3
        assert [part.styles.margin.bottom for part in parts] == [1, 1, 0]


async def test_a_second_line_of_a_suggestion_starts_below_its_text():
    text = "Which of the orders of the last seven days are late, and by how much?"
    app = _chat([], suggestions=[text])
    async with app.run_test(size=(50, 24)) as pilot:
        await pilot.pause(0.2)
        lines = screen_text(app).splitlines()
        first = next(n for n, line in enumerate(lines) if "› Which" in line)
        column = lines[first].index("Which")
        assert lines[first + 1][:column].strip() == ""
        assert lines[first + 1][column] != " "


async def test_the_bar_of_an_answered_question_can_be_seen():
    script = [ask_approval("cancel_order"), say("It is cancelled.")]
    app = ChatApp(ScriptedAgent(script))
    async with app.run_test(size=(80, 24)) as pilot:
        await _ask(app, pilot)
        await pilot.press("tab", "enter")
        await pilot.pause(0.3)
        card = app.query_one(".approval > .card")
        for theme in (DARK, LIGHT):
            app.theme = theme.name
            await pilot.pause()
            (_, bar) = card.styles.border_left
            assert contrast(bar.hex, card.background_colors[1].hex) > 1.4


async def test_a_narrow_window_leaves_out_whole_keys():
    app = _chat([say("Two orders are late.")], on_rating=lambda item, session: None)
    async with app.run_test(size=(100, 24)) as pilot:
        await _ask(app, pilot)
        await pilot.press("ctrl+o")
        await pilot.pause(0.2)
        wide = screen_text(app).splitlines()[-1].split("^q")
        assert "Copy" in wide[0]
        for width in (60, 45, 30):
            await pilot.resize_terminal(width, 24)
            await pilot.pause(0.2)
            line = screen_text(app).splitlines()[-1]
            keys = line.split("^q")
            kept = keys[0].rstrip()
            assert wide[0].startswith(kept), line
            # Two spaces stand between two keys, and one inside the text of a key
            assert wide[0].removeprefix(kept).startswith("  "), line
            assert keys[1].strip() == "Quit", line
        await pilot.resize_terminal(100, 24)
        await pilot.pause(0.2)
        assert screen_text(app).splitlines()[-1].split("^q") == wide


async def test_a_button_stands_on_a_ground_of_its_own():
    cards = ComponentRegistry()
    rows = Table(columns=["Order"], rows=[[1042]])
    cards.tool("orders")(
        lambda _: Card(widgets=[rows, Button(id="cancel", label="Cancel it")])
    )
    app = _chat([call_tool("orders", {}, result=[])], cards=cards)
    async with app.run_test(size=(80, 24)) as pilot:
        await _ask(app, pilot)
        button = app.query_one(CardButton)
        card = app.query_one(".card")
        assert button.styles.background != card.styles.background
        assert button.region.y - app.query_one(CardTable).region.bottom == 1
