"""Lets the user choose a model and a length for the answers. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import Card, Checkbox, Option, ScriptedAgent, Select
from ag_ui_kit.client.scripted import say


def answer(run_input):
    """Say what arrived. An agent picks its model with the same values."""
    props = run_input.forwarded_props
    length = "short" if props["short"] else "full"
    return say(f"A {length} answer from **{props['model']}** for {props['shop']}.")


agent = ScriptedAgent([answer], repeat=True, delay=0.05)

# --8<-- [start:settings]
settings = Card(
    widgets=[
        Select(
            id="model",
            label="Model",
            options=[
                Option(label="Fast", value="small-model"),
                Option(label="Thorough", value="large-model"),
            ],
            value="small-model",
            look="list",
        ),
        Checkbox(id="short", label="Short answers", value=False),
    ]
)
options = {
    "title": "Shop Assistant",
    "settings": settings,
    "forwarded_props": {"shop": "Main Street"},
    "suggestions": ["Which orders are late?"],
}
# --8<-- [end:settings]

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
