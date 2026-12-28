"""A Textual widget in place of a card."""

from textual.widgets import Sparkline

from ag_ui_kit import ComponentRegistry, ScriptedAgent, terminal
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
    chart = Sparkline(result)
    chart.styles.height = 4
    chart.styles.width = 40
    return chart


# --8<-- [end:component]

# --8<-- [start:run]
if __name__ == "__main__":
    terminal.run(
        agent,
        title="Shop Assistant",
        components=components,
        suggestions=["How many orders came today?"],
    )
# --8<-- [end:run]
