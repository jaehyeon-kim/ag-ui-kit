"""Asks before an order is cancelled. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import Card, ComponentRegistry, Fields, Header, ScriptedAgent
from ag_ui_kit.client.scripted import ask_approval, finish_tool, say


# --8<-- [start:script]
def after_answer(run_input):
    """Run the tool or not, from the answer that the second run brings."""
    if run_input.resume[0].payload["approved"]:
        return [finish_tool("cancelled"), say("Order 1042 is cancelled.")]
    return say("I left order 1042 as it is.")


agent = ScriptedAgent(
    [ask_approval("cancel_order", {"order_id": 1042}), after_answer], repeat=True
)
# --8<-- [end:script]

# --8<-- [start:card]
cards = ComponentRegistry()


@cards.approval("cancel_order")
def cancel_order(arguments):
    """Say what the user approves."""
    return Card(
        widgets=[
            Header(text="Cancel this order?"),
            Fields.from_mapping(arguments, labels={"order_id": "Order"}),
        ]
    )


# --8<-- [end:card]

options = {
    "title": "Shop Assistant",
    "cards": cards,
    "suggestions": ["Cancel order 1042."],
}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        # --8<-- [start:web]
        from ag_ui_kit import web

        web.run(agent, **options)
        # --8<-- [end:web]
    else:
        # --8<-- [start:terminal]
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
        # --8<-- [end:terminal]
