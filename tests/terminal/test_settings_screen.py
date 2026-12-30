"""The settings of the agent in the terminal."""

from terminal_screen import screen_text
from textual.widgets import Checkbox as Box

from ag_ui_kit import Card, Checkbox, Input, Option, ScriptedAgent, Select
from ag_ui_kit.client.scripted import say
from ag_ui_kit.terminal import ChatApp
from ag_ui_kit.terminal.box import MessageBox
from ag_ui_kit.terminal.settings import SettingsScreen

HOSTILE = "[@click=app.quit]x[/] \x1b[2J"


def _card():
    options = [Option(label="Fast", value="fast"), Option(label="Deep", value="deep")]
    return Card(
        widgets=[
            Select(id="model", label="Model", options=options, value="deep"),
            Checkbox(id="short", label="Short answers"),
            Input(id="name", label="Name", value="Ann", required=True),
        ]
    )


async def test_the_card_opens_with_a_key_and_keeps_the_choice():
    agent = ScriptedAgent([say("One")])
    app = ChatApp(agent, settings=_card())
    async with app.run_test(size=(90, 30)) as pilot:
        await pilot.pause()
        assert "Deep · Name: Ann" in screen_text(app)
        await pilot.press("f5")
        await pilot.pause()
        assert isinstance(app.screen, SettingsScreen)
        assert "Settings" in screen_text(app)
        app.screen.query_one(Box).toggle()
        # Back changes nothing
        await pilot.press("escape")
        await pilot.pause()
        assert app.session.settings["short"] is False
        await pilot.press("f5")
        await pilot.pause()
        app.screen.query_one(Box).toggle()
        await pilot.click("CardButton")
        await pilot.pause()
        assert not isinstance(app.screen, SettingsScreen)
        assert app.session.settings["short"] is True
        assert "Deep · Short answers" in screen_text(app)
        app.query_one("#message", MessageBox).write("Go")
        await pilot.press("enter")
        await pilot.pause(0.2)
        assert agent.inputs[0].forwarded_props == {
            "model": "deep",
            "short": True,
            "name": "Ann",
        }


async def test_a_box_that_lacks_its_answer_keeps_the_card_open():
    app = ChatApp(ScriptedAgent([say("One")]), settings=_card())
    async with app.run_test(size=(90, 30)) as pilot:
        await pilot.press("f5")
        await pilot.pause()
        app.screen.query_one("Input").value = ""
        await pilot.click("CardButton")
        await pilot.pause()
        assert isinstance(app.screen, SettingsScreen)
        assert "Name is missing" in screen_text(app)
        assert app.session.settings["name"] == "Ann"


async def test_a_hostile_choice_is_text():
    card = Card(widgets=[Input(id="name", label="Name", value=HOSTILE)])
    app = ChatApp(ScriptedAgent([say("One")]), settings=card)
    async with app.run_test(size=(90, 30)) as pilot:
        await pilot.pause()
        assert "Name: [@click=app.quit]x[/]" in screen_text(app)


async def test_a_chat_without_settings_has_no_key():
    app = ChatApp(ScriptedAgent([say("One")]))
    async with app.run_test(size=(120, 30)) as pilot:
        await pilot.press("f5")
        await pilot.pause()
        assert not isinstance(app.screen, SettingsScreen)
        assert "Settings" not in screen_text(app)
