"""A NiceGUI component in place of a card, and the chat inside a page of your own."""

from nicegui import ui

from ag_ui_kit import ComponentRegistry, ScriptedAgent, web
from ag_ui_kit.client.scripted import call_tool, say

ORDERS_AN_HOUR = [4, 9, 14, 11, 6, 18, 22, 13]

agent = ScriptedAgent(
    [[call_tool("orders_today", result=ORDERS_AN_HOUR), say("The peak was at 3 pm.")]],
    repeat=True,
)

# --8<-- [start:component]
components = ComponentRegistry()


@components.tool("orders_today")
def orders_today(result):
    """Draw the orders of each hour as bars."""
    hours = [f"{hour}:00" for hour in range(9, 9 + len(result))]
    ui.echart(
        {
            "title": {"text": "Orders of today"},
            "grid": {"top": 40},
            "xAxis": {"type": "category", "data": hours},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar", "data": result}],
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
            suggestions=["How many orders came today?"],
        )


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(host="127.0.0.1", port=8080, title="Main Street Shop")
# --8<-- [end:page]
