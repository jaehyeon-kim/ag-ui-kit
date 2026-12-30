"""Interfaces and pages of an agent in the terminal, and the fields that came with them."""

import asyncio
import webbrowser

import pytest
from ag_ui.core import Interrupt
from terminal_screen import screen_text
from textual.widgets import Input, Select

from ag_ui_kit import A2UI, Apps, Catalog, ComponentRegistry, ScriptedAgent
from ag_ui_kit.client.scripted import Step, call_tool, say, show_activity
from ag_ui_kit.models import Card
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.box import MessageBox
from ag_ui_kit.terminal.cards import CardBoxes, CardButton, card_values
from ag_ui_kit.terminal.cards.forms import CardCheckbox
from ag_ui_kit.terminal.channel import SaidView

HOSTILE = "[@click=app.quit]x[/] \x1b]0;title\x07\x1b[2J"
SURFACE = {"surfaceId": "s"}


async def _until(pilot, is_true):
    async with asyncio.timeout(10):
        while not is_true():
            await pilot.pause(0.02)


async def _send(app, pilot, text="Hello"):
    app.query_one("#message", MessageBox).write(text)
    await pilot.press("enter")
    await pilot.pause()
    await _idle(app, pilot)


async def _idle(app, pilot):
    await _until(pilot, lambda: app.session.status != "running")
    await pilot.pause(0.05)


def _interface(components, data):
    """An answer with an interface, as a tool returns it."""
    return call_tool(
        "show_form",
        result={
            "a2ui_operations": [
                {"version": "1.0", "createSurface": SURFACE},
                {
                    "version": "1.0",
                    "updateComponents": {**SURFACE, "components": components},
                },
                {"version": "1.0", "updateDataModel": {**SURFACE, "value": data}},
            ]
        },
    )


def _form(text="Terms", option="Late", label="Secret"):
    return [
        {
            "id": "root",
            "component": "Column",
            "children": ["agree", "why", "secret", "send"],
        },
        {
            "id": "agree",
            "component": "CheckBox",
            "label": text,
            "value": {"@path": "/agree"},
        },
        {
            "id": "why",
            "component": "ChoicePicker",
            "label": "Why?",
            "variant": "multipleSelection",
            "options": [
                {"label": option, "value": "late"},
                {"label": "Broken", "value": "broken"},
            ],
            "value": {"@path": "/why"},
        },
        {
            "id": "secret",
            "component": "TextField",
            "label": label,
            "variant": "obscured",
            "value": {"@path": "/secret"},
            "@checks": [
                {
                    "condition": {
                        "@call": "required",
                        "args": {"value": {"@path": "/secret"}},
                    },
                    "message": "Write the secret.",
                }
            ],
        },
        {
            "id": "send",
            "component": "Button",
            "child": "send-text",
            "action": {
                "event": {
                    "name": "go",
                    "context": {
                        "agree": {"@path": "/agree"},
                        "why": {"@path": "/why"},
                        "secret": {"@path": "/secret"},
                    },
                }
            },
        },
        {"id": "send-text", "component": "Text", "text": "Send"},
    ]


async def test_a_form_of_the_agent_is_filled_in_and_sent():
    got = []

    def answer(run_input):
        got.append(run_input.messages[-1].content)
        return say("Thank you.")

    form = _interface(_form(), {"agree": False, "why": ["late"], "secret": ""})
    app = ChatApp(ScriptedAgent([[form], answer]), a2ui=A2UI())
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot)
        text = screen_text(app)
        assert "[ ] Terms" in text
        assert "[x] Late" in text
        assert "[ ] Broken" in text
        agree, why = app.query_one(CardCheckbox), app.query_one(CardBoxes)
        agree.focus()
        await pilot.press("space")
        why.focus()
        await pilot.press("down", "enter")
        app.query_one(CardButton).focus()
        await pilot.press("enter")
        # The check fails, and what the user chose stays
        await _until(pilot, lambda: "Write the secret." in screen_text(app))
        assert "[x] Terms" in screen_text(app)
        assert "[x] Broken" in screen_text(app)
        assert isinstance(app.focused, CardButton)
        assert not got
        app.query_one("CardGroup Input", Input).focus()
        await pilot.press(*"abc")
        assert "abc" not in screen_text(app)
        app.query_one(CardButton).focus()
        await pilot.press("enter")
        await _until(pilot, lambda: "Thank you." in screen_text(app))
        assert '"agree": true' in got[0] or '"agree":true' in got[0]
        assert "abc" in got[0]
        assert "late" in got[0]
        assert "broken" in got[0]
        # The secret leaves the form, and the message of the button cannot be changed
        assert app.query_one("CardGroup Input", Input).value == ""
        pressed = [view for view in app.query(SaidView) if view.item.pressed]
        assert len(pressed) == 1
        pressed[0].focus()
        await pilot.press("enter")
        await pilot.pause()
        assert not pressed[0].query("EditBox")
        assert pressed[0] not in app._own_messages()


async def test_a_card_calls_python_functions():
    """A value and a button show the text of a function as it is written."""
    shop = "https://example.com/shop/v1"

    def stock(sku: str) -> str:
        return f"{sku} [b]x[/b]"

    def reorder() -> str:
        return HOSTILE

    card = show_activity(
        "a2ui-surface",
        {
            "a2ui_operations": [
                {
                    "version": "1.0",
                    "createSurface": {"surfaceId": "s", "catalogId": shop},
                },
                {
                    "version": "1.0",
                    "updateComponents": {
                        "surfaceId": "s",
                        "components": [
                            {"id": "root", "component": "Card", "widgets": ["a", "b"]},
                            {
                                "id": "a",
                                "component": "Text",
                                "text": {"@call": "stock", "args": {"sku": "KB-1"}},
                            },
                            {
                                "id": "b",
                                "component": "Button",
                                "label": "Reorder",
                                "action": {"functionCall": {"@call": "reorder"}},
                            },
                        ],
                    },
                },
            ]
        },
    )
    options = A2UI(catalog=Catalog(functions=[stock, reorder], id=shop))
    app = ChatApp(ScriptedAgent([card]), a2ui=options)
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot)
        assert "KB-1 [b]x[/b]" in screen_text(app)
        app.query_one(CardButton).focus()
        await pilot.press("enter")
        await _until(pilot, lambda: "[@click=app.quit]x[/]" in screen_text(app))
        assert "\x1b" not in screen_text(app)
        assert isinstance(app.focused, CardButton)


async def test_without_the_option_no_interface_is_drawn():
    form = _interface(_form(), {"agree": False, "why": [], "secret": ""})
    app = ChatApp(ScriptedAgent([[form]]))
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot)
        assert not app.query(CardBoxes)


async def test_the_texts_of_a_form_are_shown_as_they_are():
    data = {"agree": True, "why": ["late"], "secret": HOSTILE}
    form = _interface(_form(HOSTILE, HOSTILE, HOSTILE), data)
    app = ChatApp(ScriptedAgent([[form]]), a2ui=A2UI())
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot)
        text = screen_text(app)
        # The label of the check box, the option and the label of the password
        assert text.count("[@click=app.quit]x[/]") == 3
        assert "\x1b" not in text
        assert "\x07" not in text
        secret = app.query_one("CardGroup Input", Input)
        assert secret.password
        assert "\x1b" not in secret.value
        app.query(CardBoxes).first().focus()
        await pilot.press("space")
        assert "[ ] [@click=app.quit]x[/]" in screen_text(app)
        assert app.is_running


@pytest.mark.parametrize(
    ("field", "form", "good", "bad"),
    [
        ({"type": "date_input"}, "YYYY-MM-DD", "2026-12-29", "tomorrow"),
        ({"type": "time_input"}, "HH:MM", "14:30", "noon"),
        (
            {"type": "date_input", "time": True},
            "YYYY-MM-DDTHH:MM",
            "2026-12-29T14:30",
            "2026-12-29",
        ),
    ],
)
async def test_a_box_says_how_to_write_its_value(field, form, good, bad):
    async with _card_app([{"id": "a", "label": "When", **field}]) as (app, pilot):
        assert form in screen_text(app)
        box = app.query_one("CardGroup Input", Input)
        assert not box.has_class("-invalid")
        box.value = bad
        await pilot.pause()
        assert box.has_class("-invalid")
        # The type of the answer is a promise, so what is no date is none
        assert card_values(app.query_one(".card")) == {"a": None}
        box.value = good
        await pilot.pause()
        assert not box.has_class("-invalid")
        assert card_values(app.query_one(".card")) == {"a": good}


async def test_a_number_box_takes_no_letters():
    field = {"type": "number_input", "id": "a", "label": "Days"}
    async with _card_app([field]) as (app, pilot):
        app.query_one("CardGroup Input", Input).focus()
        await pilot.press("1", "x", "2")
        assert card_values(app.query_one(".card")) == {"a": 12}


async def test_a_password_leaves_its_box_with_a_click():
    got = []
    widgets = [
        {"type": "password_input", "id": "code", "label": "Code"},
        {"type": "input", "id": "note", "label": "Note", "value": "Hi"},
        {"type": "button", "id": "go", "label": "Go"},
    ]
    async with _card_app(
        widgets, actions={"go": lambda done, _: got.append(done.values)}
    ) as (app, pilot):
        code, note = app.query("CardGroup Input")
        code.focus()
        app.session.status = "running"
        await pilot.press(*"hunter2", "tab", "tab", "enter")
        await pilot.pause()
        # The session refuses this click, so the user needs the password again
        assert (got, code.value) == ([], "hunter2")
        app.session.status = "idle"
        # Textual takes no second press while the button shows the first one
        await _until(pilot, lambda: not app.query(".-active"))
        await pilot.press("enter")
        await _until(pilot, lambda: got)
        assert got == [{"code": "hunter2", "note": "Hi"}]
        # The card did not change, so nothing drew the box again
        assert (code.value, note.value) == ("", "Hi")


async def test_check_boxes_without_a_button_send_each_change():
    got = []
    boxes = {
        "type": "select",
        "id": "sizes",
        "label": "Sizes",
        "options": [{"label": "S", "value": "s"}, {"label": "M", "value": "m"}],
        "multiple": True,
        "value": ["m"],
    }
    async with _card_app(
        [boxes], actions={"sizes": lambda done, _: got.append(done.value)}
    ) as (app, pilot):
        app.query_one(CardBoxes).focus()
        await pilot.press("space")
        await pilot.pause()
        # In the order of the options, not of the clicks
        assert got == [["s", "m"]]
        app.session.status = "running"
        await pilot.press("space")
        await pilot.pause()
        # The session refuses it, and the box shows what the agent knows
        assert "[x] S" in screen_text(app)
        assert got == [["s", "m"]]
        app.session.status = "idle"


async def test_a_long_option_goes_on_in_the_next_line():
    words = "a long sentence about the terms " * 4
    boxes = {
        "type": "select",
        "id": "terms",
        "label": "",
        "options": [{"label": f"{words}\nto the end.", "value": "yes"}],
        "multiple": True,
    }
    async with _card_app([boxes]) as (app, _):
        assert "to the end." in screen_text(app)
        assert not app.query("CardGroup Label")


class _card_app:
    """Open a chat whose agent shows one card."""

    def __init__(self, widgets, **options):
        cards = ComponentRegistry()
        cards.tool("show")(lambda _: Card.model_validate({"widgets": widgets}))
        agent = ScriptedAgent([[call_tool("show", result=1)]])
        self.app = ChatApp(agent, cards=cards, **options)

    async def __aenter__(self):
        self.running = self.app.run_test(size=(80, 40))
        pilot = await self.running.__aenter__()
        await _send(self.app, pilot)
        return self.app, pilot

    async def __aexit__(self, *error):
        await self.running.__aexit__(*error)


async def test_a_page_is_its_text_and_is_never_opened(tmp_path, monkeypatch):
    def refuse(*args, **options):
        raise AssertionError("the page was opened")

    monkeypatch.setattr(webbrowser, "open", refuse)
    monkeypatch.setattr("tempfile.NamedTemporaryFile", refuse)
    monkeypatch.chdir(tmp_path)
    asked = []
    html = show_activity(
        "html",
        {
            "title": HOSTILE,
            "html": "<script>alert('never')</script>",
            "text": f"Text {HOSTILE}",
        },
    )
    page = show_activity("mcp-apps", {"resourceUri": f"ui://shop/{HOSTILE}"})
    app = ChatApp(ScriptedAgent([[html, page]]), apps=Apps(request=asked.append))
    async with app.run_test(size=(100, 40)) as pilot:
        monkeypatch.setattr(app, "open_url", refuse)
        await _send(app, pilot)
        text = screen_text(app)
        assert text.count("[@click=app.quit]x[/]") == 3
        assert "ui://shop/" in text
        assert "alert" not in text
        assert "\x1b" not in text
        assert "\x07" not in text
        assert not asked
        assert not list(tmp_path.iterdir())
        assert not app.query(Select)


async def test_a_card_of_the_agent_asks_the_question():
    """The tool and its arguments stand above it, and its button answers the interrupt."""

    def ask(run):
        call = call_tool("book", {"seat": "12A"}, result="").make(run)[:-1]
        card = [
            {"id": "root", "component": "Column", "children": ["t", "yes"]},
            {"id": "t", "component": "Text", "text": HOSTILE},
            {
                "id": "yes",
                "component": "Button",
                "label": "Take it",
                "action": {"event": {"name": "take", "context": {"approved": True}}},
            },
        ]
        operations = [
            {"version": "v0.9", "createSurface": SURFACE},
            {"version": "v0.9", "updateComponents": {**SURFACE, "components": card}},
        ]
        metadata = {"a2ui_operations": operations}
        call_id = call[0].tool_call_id
        return [
            *call,
            Interrupt(id="i", reason="r", tool_call_id=call_id, metadata=metadata),
        ]

    agent = ScriptedAgent([Step(ask), say("Booked.")])
    app = ChatApp(agent, a2ui=A2UI())
    async with app.run_test(size=(80, 40)) as pilot:
        await _send(app, pilot)
        text = screen_text(app)
        places = [text.index(part) for part in ("12A", "Made by the agent", "Take it")]
        assert places == sorted(places)
        assert "[@click=app.quit]x[/]" in text
        (button,) = [b for b in app.query(CardButton) if "a2ui" in b.widget_id]
        button.press()
        await _until(pilot, lambda: len(agent.inputs) == 2)
        await _idle(app, pilot)
        (entry,) = agent.inputs[-1].resume
        assert entry.payload == {"action": "take", "approved": True}
        text = screen_text(app)
        assert "Take it" not in text and "12A" in text and "Booked." in text
