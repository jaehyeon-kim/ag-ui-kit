"""The Shop Assistant with the colours and the words of the shop."""

from textual.theme import Theme
from textual.widgets import Static

from ag_ui_kit import Labels, ScriptedAgent, terminal
from ag_ui_kit.client.scripted import ask_approval, finish_tool, say

agent = ScriptedAgent(
    [
        ask_approval("cancel_order", {"order": 1042, "reason": "Five days late"}),
        [finish_tool("cancelled"), say("Order **1042** is cancelled.")],
    ],
    repeat=True,
)

# --8<-- [start:style]
themes = [
    Theme(name="shop-dark", primary="#0f766e", accent="#5eead4"),
    Theme(name="shop-light", primary="#0f766e", background="#faf8f3", dark=False),
]
labels = Labels(welcome="What can we do for you?", hint="Ask about an order.")


def footer(session):
    """Say below the message box who answers."""
    return Static("    An assistant answers, and it can be wrong.")


if __name__ == "__main__":
    terminal.run(
        agent,
        title="Main Street Shop",
        theme=themes,
        labels=labels,
        parts={"footer": footer},
        suggestions=["Cancel order 1042."],
    )
# --8<-- [end:style]
