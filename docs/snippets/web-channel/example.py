"""A NiceGUI component in place of a card, and the chat inside a page of your own."""

from nicegui import ui

from ag_ui_kit import ComponentRegistry, ScriptedAgent, web
from ag_ui_kit.client.scripted import call_tool, say

WAYS = [
    {"from": "Web shop", "to": "Packed", "orders": 54},
    {"from": "Web shop", "to": "Cancelled", "orders": 6},
    {"from": "Phone", "to": "Packed", "orders": 12},
    {"from": "Phone", "to": "Cancelled", "orders": 5},
    {"from": "Packed", "to": "Delivered", "orders": 58},
    {"from": "Packed", "to": "Sent back", "orders": 8},
]

agent = ScriptedAgent(
    [[call_tool("follow_orders", result=WAYS), say("Eight orders came back.")]],
    repeat=True,
)

# --8<-- [start:component]
components = ComponentRegistry()


@components.tool("follow_orders")
def follow_orders(result):
    """Draw the ways of the orders as a Sankey diagram, where width is an amount."""
    names = dict.fromkeys(way[end] for way in result for end in ("from", "to"))
    ui.echart(
        {
            "title": {"text": "Orders of this week"},
            "tooltip": {},
            "series": [
                {
                    "type": "sankey",
                    "top": 40,
                    "right": 90,
                    "data": [{"name": name} for name in names],
                    "links": [
                        {
                            "source": way["from"],
                            "target": way["to"],
                            "value": way["orders"],
                        }
                        for way in result
                    ],
                    # From few orders to many
                    "color": ["#93c5fd", "#1d4ed8"],
                    "lineStyle": {"color": "source"},
                }
            ],
        }
    )


# --8<-- [end:component]


# --8<-- [start:page]
@ui.page("/")
def page():
    """Put the chat below a heading of the application."""
    ui.label("Main Street Shop").classes("text-2xl")
    frame = "border border-gray-300 rounded-xl overflow-hidden"
    with ui.column().classes(f"w-full h-[680px] {frame}"):
        web.chat(
            agent,
            title="Shop Assistant",
            components=components,
            suggestions=["What happened to the orders of this week?"],
        )


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(host="127.0.0.1", port=8080, title="Main Street Shop")
# --8<-- [end:page]
