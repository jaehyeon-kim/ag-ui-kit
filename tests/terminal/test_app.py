"""The chat in the terminal, on scripted agents: levels 1 to 4 as a user drives them."""

import asyncio
import subprocess
import sys

import pytest
from ag_ui.core import AgentCapabilities
from terminal_screen import screen_text
from textual import events
from textual.widgets import Button, Digits, Input, Select

from ag_ui_kit import (
    AgentError,
    Card,
    ComponentRegistry,
    Fields,
    Header,
    ScriptedAgent,
    Table,
    frontend_tool,
)
from ag_ui_kit import Input as InputWidget
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_frontend_tool,
    call_tool,
    patch_state,
    say,
    set_state,
    show_activity,
)
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.app import MessageBox


async def _idle(app, pilot):
    """Wait until the agent has finished and the screen shows it."""
    async with asyncio.timeout(10):
        await pilot.pause()
        while app.session.status == "running":
            await pilot.pause(0.01)
        await pilot.pause(0.05)


async def _until_sent(app, pilot, agent, runs):
    """Wait for a run that a choice starts, which a slow computer starts later."""
    async with asyncio.timeout(10):
        while len(agent.inputs) < runs:
            await pilot.pause(0.01)
    await _idle(app, pilot)


async def _send(app, pilot, text):
    app.query_one("#message", MessageBox).text = text
    await pilot.press("enter")
    await _idle(app, pilot)


def _button(app, label):
    return next(
        b for b in app.query(Button) if str(b.label).removeprefix("› ") == label
    )


async def _press(app, pilot, label):
    _button(app, label).press()
    await _idle(app, pilot)


def _labels(app):
    return [str(button.label).removeprefix("› ") for button in app.query(Button)]


# Level 1: chat


async def test_a_message_gets_a_streamed_answer():
    agent = ScriptedAgent([[say("Two orders are **late**.")]])
    app = ChatApp(agent, title="Shop Assistant")
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot, "Which orders are late?")
        text = screen_text(app)
        assert "Shop Assistant" in text
        assert "Which orders are late?" in text
        assert "Two orders are late." in text
        assert app.query_one("#message", MessageBox).text == ""
        assert app.focused is app.query_one("#message")


async def test_a_pasted_text_keeps_its_lines():
    agent = ScriptedAgent([[say("Hi")]])
    app = ChatApp(agent)
    async with app.run_test(size=(80, 24)) as pilot:
        app.post_message(events.Paste("line one\nline two"))
        await pilot.press("ctrl+j", *"end")
        text = screen_text(app)
        assert all(line in text for line in ("line one", "line two", "end"))
        await pilot.press("enter")
        await _idle(app, pilot)
    assert agent.inputs[0].messages[-1].content == "line one\nline two\nend"


async def test_an_empty_message_is_not_sent():
    agent = ScriptedAgent([[say("Hi")]])
    app = ChatApp(agent)
    async with app.run_test() as pilot:
        await _send(app, pilot, "   ")
    assert agent.inputs == []


async def test_a_suggestion_is_sent_with_one_click():
    agent = ScriptedAgent([[say("None.")]])
    app = ChatApp(agent, suggestions=["Which orders are late?"])
    async with app.run_test(size=(80, 24)) as pilot:
        await _idle(app, pilot)
        await _press(app, pilot, "Which orders are late?")
        assert "None." in screen_text(app)
    assert agent.inputs[0].messages[-1].content == "Which orders are late?"


async def test_the_context_goes_to_the_agent():
    agent = ScriptedAgent([[say("Hi")]])
    app = ChatApp(agent, context={"shop": "Main Street"})
    async with app.run_test() as pilot:
        await _send(app, pilot, "Hello")
    assert [(c.description, c.value) for c in agent.inputs[0].context] == [
        ("shop", "Main Street")
    ]


class _SlowAgent(ScriptedAgent):
    """Waits in the middle of its run until the test lets it go on."""

    def __init__(self):
        super().__init__([[say("Done.")]])
        self.go = asyncio.Event()

    async def run(self, run_input):
        first = True
        async for event in super().run(run_input):
            yield event
            if first:
                await self.go.wait()
            first = False


async def test_the_message_box_stays_open_while_the_agent_works():
    agent = _SlowAgent()
    app = ChatApp(agent, suggestions=["Again"])
    async with app.run_test(size=(80, 24)) as pilot:
        app.query_one("#message", MessageBox).text = "Hello"
        await pilot.press("enter")
        await pilot.pause(0.05)
        assert "The agent is working" in screen_text(app)
        assert "Again" not in _labels(app)
        await pilot.press(*"Next")
        agent.go.set()
        await _idle(app, pilot)
        box = app.query_one("#message", MessageBox)
        assert app.focused is box
        assert box.text == "Next"
        assert "Again" in _labels(app)


async def test_ask_sends_a_message_or_says_why_not():
    agent = _SlowAgent()
    app = ChatApp(agent)
    async with app.run_test(size=(80, 24), notifications=True) as pilot:
        app.ask("Which orders are late?")
        await pilot.pause(0.05)
        app.ask("Hello?")
        async with asyncio.timeout(5):
            while "still answering" not in screen_text(app):
                await pilot.pause(0.05)
        agent.go.set()
        await _idle(app, pilot)
        assert "Done." in screen_text(app)
    assert len(agent.inputs) == 1


async def test_escape_stops_the_run():
    agent = _SlowAgent()
    app = ChatApp(agent)
    async with app.run_test(size=(80, 24)) as pilot:
        app.query_one("#message", MessageBox).text = "Hello"
        await pilot.press("enter")
        await pilot.pause(0.05)
        assert app.session.status == "running"
        await pilot.press("escape")
        await _idle(app, pilot)
        assert app.session.status == "idle"
        assert "Done." not in screen_text(app)


async def test_an_agent_that_cannot_be_reached_leaves_a_line():
    class Unreachable(ScriptedAgent):
        async def run(self, run_input):
            raise AgentError("cannot reach the agent [here]")
            yield

    app = ChatApp(Unreachable([]))
    async with app.run_test(size=(80, 24)) as pilot:
        await _send(app, pilot, "Hello")
        assert "cannot reach the agent [here]" in screen_text(app)
        assert not app.query_one("#message", MessageBox).disabled


# Level 2: tools


def _order_cards():
    cards = ComponentRegistry()

    @cards.tool("list_orders")
    def orders(result):
        return Card(widgets=[Header(text="Late orders"), Table.from_records(result)])

    return cards


async def test_a_tool_shows_its_card_or_its_line():
    result = [{"order": 1042, "days": 5}]
    agent = ScriptedAgent(
        [[call_tool("list_orders", {}, result=result), call_tool("ping", {}, result=1)]]
    )
    app = ChatApp(agent, cards=_order_cards())
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "Which orders are late?")
        text = screen_text(app)
        assert "Late orders" in text
        assert "1042" in text
        assert "✓ Ping" in text


async def test_a_textual_widget_takes_the_place_of_a_card():
    components = ComponentRegistry()

    @components.tool("list_orders")
    def count(result):
        return Digits(str(len(result)), id="count")

    agent = ScriptedAgent([[call_tool("list_orders", {}, result=[{"order": 1042}])]])
    app = ChatApp(agent, cards=_order_cards(), components=components)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "How many?")
        assert app.query_one("#count", Digits).value == "1"
        assert "Late orders" not in screen_text(app)


# Level 3: state and activity


async def test_the_state_card_changes_in_place():
    cards = ComponentRegistry()

    @cards.state("/orders")
    def orders(rows):
        return Card(widgets=[Table.from_records(rows)])

    agent = ScriptedAgent(
        [
            [
                set_state({"orders": [{"id": 1042, "status": "late"}]}),
                patch_state(
                    [
                        {
                            "op": "replace",
                            "path": "/orders/0/status",
                            "value": "cancelled",
                        }
                    ]
                ),
            ]
        ]
    )
    app = ChatApp(agent, cards=cards)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "Cancel it")
        text = screen_text(app)
        assert "cancelled" in text
        assert text.count("1042") == 1


async def test_text_in_a_box_stays_when_another_item_changes():
    cards = ComponentRegistry()

    @cards.state("/note")
    def note(value):
        return Card(widgets=[InputWidget(id="note", label=value)])

    agent = ScriptedAgent([[set_state({"note": "Note"})], [say("Hello")]])
    app = ChatApp(agent, cards=cards)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "Start")
        app.query_one(".card-field", Input).value = "typed"
        await _send(app, pilot, "Hi")
        assert app.query_one(".card-field", Input).value == "typed"


async def test_an_activity_shows_its_card():
    cards = ComponentRegistry()

    @cards.activity("search")
    def search(content):
        return Card(widgets=[Fields.from_mapping(content)])

    agent = ScriptedAgent([[show_activity("search", {"query": "late orders"})]])
    app = ChatApp(agent, cards=cards)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "Search")
        assert "late orders" in screen_text(app)


# Level 4: approvals and front-end tools


@pytest.mark.parametrize(
    ("label", "approved", "shown"),
    [("Approve", True, "Approved"), ("Deny", False, "Denied")],
)
async def test_an_approval_is_answered_with_a_button(label, approved, shown):
    agent = ScriptedAgent(
        [[ask_approval("cancel_order", {"order_id": 1042})], [say("Understood.")]]
    )
    app = ChatApp(agent)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "Cancel order 1042")
        assert app.session.status == "waiting"
        assert "1042" in screen_text(app)
        assert app.query_one("#message", MessageBox).disabled
        await _press(app, pilot, label)
        assert shown in screen_text(app)
        assert "Understood." in screen_text(app)
        # An answered approval has no buttons left
        assert label not in _labels(app)
    (entry,) = agent.inputs[1].resume
    assert entry.payload["approved"] is approved


async def test_a_front_end_tool_runs_in_the_interface():
    saved = []

    @frontend_tool
    def save_note(text: str) -> str:
        """Save a note."""
        saved.append(text)
        return "saved"

    agent = ScriptedAgent(
        [[call_frontend_tool("save_note", {"text": "Call Ana"})], [say("Saved.")]]
    )
    app = ChatApp(agent, tools=[save_note])
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "Save a note")
        assert saved == ["Call Ana"]
        assert "Saved." in screen_text(app)


async def test_a_card_button_carries_the_values_of_the_card():
    cards = ComponentRegistry()

    @cards.tool("note")
    def note(result):
        return Card.model_validate(
            {
                "widgets": [
                    {"type": "input", "id": "text", "label": "Note"},
                    {"type": "button", "id": "save", "label": "Save", "value": 1042},
                ]
            }
        )

    seen = []
    agent = ScriptedAgent([[call_tool("note", {}, result={})]])
    actions = {"save": lambda interaction, session: seen.append(interaction)}
    app = ChatApp(agent, cards=cards, actions=actions)
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "Note")
        app.query_one(".card-field", Input).value = "Call Ana"
        await _press(app, pilot, "Save")
    assert (seen[0].widget_id, seen[0].value) == ("save", 1042)
    assert seen[0].values == {"text": "Call Ana"}


def _reason_card(*extra):
    cards = ComponentRegistry()

    @cards.tool("ask_reason")
    def reason(result):
        options = [{"label": "Late", "value": "late"}, {"label": "Lost", "value": "x"}]
        select = {
            "type": "select",
            "id": "reason",
            "label": "Reason",
            "options": options,
            "value": "x",
        }
        return Card.model_validate({"widgets": [select, *extra]})

    return cards


async def test_a_choice_is_sent_at_once_in_a_card_without_a_button():
    agent = ScriptedAgent([[call_tool("ask_reason", {}, result={})], [say("Noted.")]])
    app = ChatApp(agent, cards=_reason_card())
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "Refund")
        # The choice that the card starts with is not an answer
        assert len(agent.inputs) == 1
        app.query_one(Select).value = "late"
        await _until_sent(app, pilot, agent, 2)
        assert "Noted." in screen_text(app)
    assert agent.inputs[1].messages[-1].content == "late"


async def test_a_choice_during_a_run_is_refused_and_can_be_made_again():
    agent = ScriptedAgent(
        [
            [call_tool("ask_reason", {}, result={})],
            [ask_approval("cancel_order", {"order_id": 1042})],
            [say("Understood.")],
            [say("Noted.")],
        ]
    )
    app = ChatApp(agent, cards=_reason_card())
    async with app.run_test(size=(80, 30), notifications=True) as pilot:
        await _send(app, pilot, "Refund")
        await _send(app, pilot, "Cancel order 1042")
        app.query_one(Select).value = "late"
        async with asyncio.timeout(5):
            while "The agent waits" not in screen_text(app):
                await pilot.pause(0.05)
        assert app.query_one(Select).value == "x"
        await _press(app, pilot, "Deny")
        assert len(agent.inputs) == 3
        app.query_one(Select).value = "late"
        await _until_sent(app, pilot, agent, 4)
    assert agent.inputs[3].messages[-1].content == "late"


async def test_a_choice_waits_for_the_button_of_its_card():
    agent = ScriptedAgent([[call_tool("ask_reason", {}, result={})]])
    button = {"type": "button", "id": "send", "label": "Send"}
    app = ChatApp(agent, cards=_reason_card(button))
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, "Refund")
        app.query_one(Select).value = "late"
        await _idle(app, pilot)
    assert len(agent.inputs) == 1


@pytest.mark.parametrize("broken", ["action", "component"])
async def test_an_error_in_the_application_leaves_the_chat_open(broken):
    def fail(*args):
        raise RuntimeError("no [printer]")

    cards = ComponentRegistry()
    card = {"widgets": [{"type": "button", "id": "print", "label": "Print"}]}
    cards.tool("label")(lambda result: Card.model_validate(card))
    components = ComponentRegistry()
    if broken == "component":
        components.tool("label")(fail)
    agent = ScriptedAgent([[call_tool("label", {}, result={})], [say("Still here.")]])
    app = ChatApp(agent, cards=cards, components=components, actions={"print": fail})
    async with app.run_test(size=(80, 30), notifications=True) as pilot:
        await _send(app, pilot, "Label")
        await _press(app, pilot, "Print")
        async with asyncio.timeout(5):
            while "no [printer]" not in screen_text(app):
                await pilot.pause(0.05)
        await _send(app, pilot, "Hello")
        assert "Still here." in screen_text(app)


async def test_the_chat_takes_the_name_of_the_agent():
    capabilities = AgentCapabilities.model_validate({"identity": {"name": "Shop"}})
    app = ChatApp(ScriptedAgent([], capabilities=capabilities))
    async with app.run_test(size=(80, 24)) as pilot:
        await _idle(app, pilot)
        assert app.title == "Shop"


async def test_text_of_the_agent_cannot_act_on_the_terminal():
    hostile = "\x1b]0;title\x07 [@click=app.quit]x[/]"
    agent = ScriptedAgent(
        [[say(hostile), call_tool(hostile, {}, result=hostile), say("end")]]
    )
    app = ChatApp(agent, title=hostile, suggestions=[hostile])
    async with app.run_test(size=(80, 30)) as pilot:
        await _send(app, pilot, hostile)
        text = screen_text(app)
        assert "end" in text
        assert "\x1b" not in text


def test_the_module_names_its_extra_when_textual_is_missing():
    code = (
        "import sys; sys.modules['textual'] = None\n"
        "try:\n    import ag_ui_kit.terminal\n"
        "except ImportError as error:\n    print(error)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert "pip install 'ag-ui-kit[terminal]'" in result.stdout
