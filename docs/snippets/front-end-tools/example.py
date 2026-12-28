"""Prints a label on the shop's own computer. Run it with `web` or `terminal`."""

import sys
from pathlib import Path
from tempfile import gettempdir

from ag_ui_kit import ScriptedAgent, frontend_tool
from ag_ui_kit.client.scripted import call_frontend_tool, say

# --8<-- [start:tools]
LABELS = Path(gettempdir()) / "shop-labels.txt"


@frontend_tool
def count_labels() -> int:
    """Count the labels that wait at the printer of this shop."""
    return len(LABELS.read_text().splitlines()) if LABELS.exists() else 0


@frontend_tool(approval=True)
def print_label(order_id: int, copies: int = 1) -> str:
    """Print the address label of an order on the printer of this shop."""
    with LABELS.open("a") as file:
        file.write(f"order {order_id}\n" * copies)
    return f"Labels at the printer for order {order_id}: {copies}"


# --8<-- [end:tools]


# --8<-- [start:script]
def after_tool(run_input):
    """Repeat the result of the tool, which the second run brings."""
    return say(f"The tool answered: {run_input.messages[-1].content}")


agent = ScriptedAgent(
    [call_frontend_tool("print_label", {"order_id": 1042}), after_tool], repeat=True
)
# --8<-- [end:script]

options = {
    "title": "Shop Assistant",
    "tools": [count_labels, print_label],
    "suggestions": ["Print the label of order 1042."],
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
