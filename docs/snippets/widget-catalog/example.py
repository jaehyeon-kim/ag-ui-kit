"""Shows a card that an agent writes with the widgets that the application offers."""

import json

from ag_ui_kit import (
    A2UI,
    Actions,
    BarChart,
    Button,
    Catalog,
    Header,
    ScriptedAgent,
    Slider,
    web,
)
from ag_ui_kit.client.scripted import call_frontend_tool, say

# --8<-- [start:components]
COMPONENTS = [
    {
        "id": "root",
        "component": "Card",
        "widgets": ["title", "waits", "packers", "plan"],
    },
    {"id": "title", "component": "Header", "text": "Packers for tomorrow"},
    {
        "id": "waits",
        "component": "BarChart",
        "title": "Wait with each number of packers",
        "unit": "min",
        "labels": ["2", "3", "4"],
        "series": [{"name": "Wait", "values": {"@path": "/waits"}}],
    },
    {
        "id": "packers",
        "component": "Slider",
        "label": "Packers",
        "min": 2,
        "max": 4,
        "value": 3,
    },
    {
        "id": "plan",
        "component": "Button",
        "label": "Plan the shift",
        "style": "primary",
    },
]
DATA = {"waits": [18, 9, 7]}
# --8<-- [end:components]


# --8<-- [start:action]
def planned(run_input):
    """Read the answers of the card from the user's last message."""
    _, sent, text = run_input.messages[-1].content.partition("A2UI user action:\n")
    if not sent:
        return say("Press **Plan the shift** in the card.")
    context = json.loads(text)["context"]
    return say(f"I planned **{context['packers']} packers** for tomorrow.")


# --8<-- [end:action]
# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent(
    [
        call_frontend_tool(
            "render_a2ui",
            {"surfaceId": "shift", "components": COMPONENTS, "data": DATA},
        ),
        say("With 3 packers, an order waits half as long as with 2."),
        planned,
    ],
    repeat=True,
    delay=0.05,
)

# --8<-- [start:web]
catalog = Catalog(widgets=[Header, BarChart, Slider, Actions, Button])
interfaces = A2UI(tool=True, catalog=catalog)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Operations",
        suggestions=["How many packers do we need tomorrow?"],
        a2ui=interfaces,
    )
# --8<-- [end:web]
