"""Tests the orders table and the approval without a model or a screen."""

from ag_ui_kit import (
    Card,
    ChatSession,
    ComponentRegistry,
    Interaction,
    ScriptedAgent,
    Table,
)
from ag_ui_kit.client.scripted import ask_approval, call_tool, say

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
