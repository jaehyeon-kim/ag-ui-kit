"""The Shop Assistant with the colours, the logo and the words of the shop."""

from pathlib import Path

from nicegui import ui

from ag_ui_kit import Labels, ScriptedAgent, web
from ag_ui_kit.client.scripted import ask_approval, finish_tool, say

HERE = Path(__file__).parent

agent = ScriptedAgent(
    [
        ask_approval("cancel_order", {"order": 1042, "reason": "Five days late"}),
        [finish_tool("cancelled"), say("Order **1042** is cancelled.")],
    ],
    repeat=True,
)

# --8<-- [start:style]
theme = web.Theme(
    light=web.Colors(primary="#0f766e", page="#faf8f3", quiet="#efebe1"),
    font="Georgia, serif",
    radius=6,
    css=HERE / "shop.css",
)
brand = web.Brand(logo=HERE / "logo.svg", icon=HERE / "logo.svg", assistant="SA")
labels = Labels(welcome="What can we do for you?", hint="Ask about an order.")


def footer(session):
    """Say below the message box who answers."""
    ui.label("An assistant answers, and it can be wrong.")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Main Street Shop",
        theme=theme,
        brand=brand,
        labels=labels,
        parts={"footer": footer},
        suggestions=["Cancel order 1042."],
    )
# --8<-- [end:style]
