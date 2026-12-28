"""A table that follows the agent's state. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import Card, ComponentRegistry, Header, ScriptedAgent, Table
from ag_ui_kit.client.scripted import patch_state, say, set_state

ORDERS = [
    {"id": 1041, "customer": "Oskar Lind", "status": "late"},
    {"id": 1042, "customer": "Ana Souza", "status": "late"},
]

# --8<-- [start:script]
cancelled = {"op": "replace", "path": "/orders/1/status", "value": "cancelled"}

agent = ScriptedAgent(
    [
        [set_state({"orders": ORDERS}), say("Two orders are late.")],
        [patch_state([cancelled]), say("Order 1042 is cancelled.")],
    ],
    repeat=True,
)
# --8<-- [end:script]

# --8<-- [start:card]
cards = ComponentRegistry()
NAMES = {"id": "Order", "customer": "Customer", "status": "Status"}


@cards.state("/orders")
def orders(rows):
    """Draw the orders of the state, and draw them again when they change."""
    late = sum(row["status"] == "late" for row in rows)
    return Card(
        widgets=[
            Header(text="Orders", subtitle=f"{late} late"),
            Table.from_records(rows, columns=NAMES),
        ]
    )


# --8<-- [end:card]


# --8<-- [start:suggestions]
def suggestions(session):
    """Offer what fits the state."""
    rows = (session.state or {}).get("orders")
    if not rows:
        return ["Which orders are late?"]
    newest = rows[-1]
    return [f"Cancel order {newest['id']}"] if newest["status"] == "late" else []


# --8<-- [end:suggestions]

# --8<-- [start:options]
options = {
    "title": "Shop Assistant",
    "cards": cards,
    "suggestions": suggestions,
    "state": {"store": "Main Street"},
}
# --8<-- [end:options]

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
