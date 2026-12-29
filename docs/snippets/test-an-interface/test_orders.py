"""Tests the orders table, the approval and a form without a model or a screen."""

from ag_ui_kit import (
    Button,
    Card,
    ChatSession,
    ComponentRegistry,
    DateInput,
    Interaction,
    ScriptedAgent,
    Table,
)
from ag_ui_kit.client.scripted import ask_approval, call_tool, say
from ag_ui_kit.terminal import ChatApp

cards = ComponentRegistry()


@cards.tool("list_orders")
def orders(result):
    """Draw the orders that the tool returned."""
    return Card(widgets=[Table.from_records(result)])


# --8<-- [start:card]
async def test_the_orders_become_a_table():
    """The numbers of the card are those of the tool."""
    result = [{"id": 1042, "days_late": 5}]
    agent = ScriptedAgent([[call_tool("list_orders", result=result), say("One.")]])
    session = ChatSession(agent, cards=cards)

    await session.send("Which orders are late?")

    _question, tool, answer = session.items
    assert tool.card.widgets[0].rows == [[1042, 5]]
    assert answer.text == "One."


# --8<-- [end:card]
# --8<-- [start:approval]
async def test_deny_reaches_the_agent():
    """The second run brings the user's answer."""
    agent = ScriptedAgent(
        [ask_approval("cancel_order", {"order_id": 1042}), say("OK.")]
    )
    session = ChatSession(agent)

    await session.send("Cancel order 1042.")
    assert session.status == "waiting"
    approval = session.items[-1]
    await session.interact(Interaction(item_id=approval.id, widget_id="deny"))

    assert agent.inputs[1].resume[0].payload == {"approved": False}


# --8<-- [end:approval]
# --8<-- [start:form]
@cards.tool("plan_form")
def plan_form(result):
    """Ask for the day of the next shift."""
    return Card(
        widgets=[
            DateInput(id="day", label="Day", required=True),
            Button(id="plan", label="Plan"),
            Button(id="cancel", label="Cancel", checks=False),
        ]
    )


async def plan(interaction, session):
    """Send the day, because a button alone sends only its label."""
    await session.send(f"Plan the shift of {interaction.values['day']}.")


async def test_only_cancel_works_without_a_day():
    """The chat keeps the click on Plan back, so the agent gets no run."""
    agent = ScriptedAgent([call_tool("plan_form", result="shown"), say("OK.")])
    app = ChatApp(agent, cards=cards, actions={"plan": plan})

    async with app.run_test() as pilot:
        await app.session.send("Plan the next shift.")
        await pilot.pause()
        buttons = {str(button.label): button for button in app.query("CardButton")}

        buttons["Plan"].press()
        await pilot.pause()
        assert len(agent.inputs) == 1

        buttons["Cancel"].press()
        await pilot.pause()
        assert agent.inputs[1].messages[-1].content == "Cancel"


# --8<-- [end:form]
