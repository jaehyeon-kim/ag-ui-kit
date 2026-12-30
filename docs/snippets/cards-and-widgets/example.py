"""Draws the result of a tool as a table and a chart, with a button. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import (
    BarChart,
    Button,
    Card,
    ComponentRegistry,
    Header,
    ScriptedAgent,
    Tab,
    Table,
    Tabs,
)
from ag_ui_kit.client.scripted import call_tool, say

# --8<-- [start:script]
ORDERS = [
    {"id": 1041, "customer": "Oskar Lind", "days_late": 3},
    {"id": 1042, "customer": "Ana Souza", "days_late": 5},
    {"id": 1044, "customer": "Lena Fischer", "days_late": 2},
]

# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent(
    [
        [
            call_tool("list_orders", {"status": "late"}, result=ORDERS),
            say("3 are late."),
        ],
        say("Order 1042 has waited longest: 5 days."),
    ],
    repeat=True,
)
# --8<-- [end:script]

# --8<-- [start:card]
cards = ComponentRegistry()


@cards.tool("list_orders")
def orders(result):
    """Draw the orders that the tool returned."""
    columns = {"id": "Order", "customer": "Customer", "days_late": "Days late"}
    table = Table.from_records(result, columns=columns)
    chart = BarChart.from_records(
        result, labels="customer", series={"days_late": "Days late"}, unit="days"
    )
    return Card(
        widgets=[
            Header(text="Late orders"),
            Tabs(
                tabs=[
                    Tab(label="Table", widgets=[table]),
                    Tab(label="Chart", widgets=[chart]),
                ]
            ),
            Button(
                id="longest",
                label="Which has waited longest?",
                value="Which of these orders has waited longest?",
            ),
        ]
    )


# --8<-- [end:card]

options = {
    "title": "Shop Assistant",
    "cards": cards,
    "suggestions": ["Which orders are late?"],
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
