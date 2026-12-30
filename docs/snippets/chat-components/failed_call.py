"""A tool call that failed, with the reason that the agent gave."""

# --8<-- [start:example]
from ag_ui_kit import Card, ComponentRegistry, ScriptedAgent, Table
from ag_ui_kit.client.scripted import call_tool, say

cards = ComponentRegistry()


@cards.tool("list_orders")
def list_orders(result):
    """Draw the orders as a table. A failed call does not reach this function."""
    return Card(widgets=[Table.from_records(result)])


agent = ScriptedAgent(
    [
        [
            call_tool(
                "list_orders",
                {"status": "late"},
                result="",
                error="The order service does not answer.",
            ),
            say("I cannot read the orders now."),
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
