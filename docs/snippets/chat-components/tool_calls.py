"""Calls of tools: one as a line that opens, and one with a card for its result."""

# --8<-- [start:example]
from ag_ui_kit import Card, ComponentRegistry, ScriptedAgent, Table
from ag_ui_kit.client.scripted import call_tool, say

cards = ComponentRegistry()


@cards.tool("list_orders")
def list_orders(result):
    """Draw the orders as a table."""
    return Card(widgets=[Table.from_records(result)])


orders = [{"order": 1041, "days late": 2}, {"order": 1042, "days late": 5}]
agent = ScriptedAgent(
    [
        [
            call_tool("read_calendar", {"week": 27}, result="no holidays"),
            call_tool("list_orders", {"status": "late"}, result=orders),
            say("Order **1042** has waited longest."),
        ]
    ],
    repeat=True,
)
options = {
    "title": "Shop Assistant",
    "cards": cards,
    "suggestions": ["Which orders are late?"],
}
# --8<-- [end:example]


if __name__ == "__main__":
    from open_chat import open_chat

    open_chat(agent, options)
