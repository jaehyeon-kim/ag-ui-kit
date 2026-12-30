"""A card of the agent that calls Python functions. Run it with `web` or `terminal`."""

import json
import sys

from ag_ui_kit import (
    A2UI,
    Button,
    Catalog,
    Header,
    Metrics,
    NumberInput,
    ScriptedAgent,
    catalog_function,
)
from ag_ui_kit.client.scripted import call_frontend_tool, call_tool, say

SHOP = "https://shop.example.com/a2ui/v1"
SHELVES = {"scarf": 4, "cup": 31}


# --8<-- [start:functions]
@catalog_function(called_by="both")
def stock(article: str) -> int:
    """Return how many pieces of an article are in the warehouse."""
    return SHELVES[article]


@catalog_function
def fits(count: int) -> bool:
    """Tell whether the shelf has space for this many pieces."""
    return count <= 40


@catalog_function(needs_click=True)
def reorder(article: str, count: int) -> str:
    """Order more pieces of an article."""
    SHELVES[article] += count
    return f"Ordered {count} pieces. The new stock is {SHELVES[article]}."


catalog = Catalog(
    widgets=[Header, Metrics, NumberInput, Button],
    functions=[stock, fits, reorder],
    id=SHOP,
)
# --8<-- [end:functions]

# --8<-- [start:components]
COMPONENTS = [
    {
        "id": "root",
        "component": "Card",
        "widgets": ["title", "stock", "count", "order"],
    },
    {"id": "title", "component": "Header", "text": "Wool scarf"},
    {
        "id": "stock",
        "component": "Metrics",
        "items": [
            {
                "label": "In the warehouse",
                "value": {"@call": "stock", "args": {"article": "scarf"}},
            }
        ],
    },
    {
        "id": "count",
        "component": "NumberInput",
        "label": "Pieces to order",
        "value": {"@path": "/count"},
        "@checks": [
            {
                "condition": {
                    "@call": "fits",
                    "args": {"count": {"@path": "/count"}},
                },
                "message": "The shelf has space for 40 pieces.",
            }
        ],
    },
    {
        "id": "order",
        "component": "Button",
        "label": "Order",
        "style": "primary",
        "action": {
            "functionCall": {
                "@call": "reorder",
                "args": {"article": "scarf", "count": {"@path": "/count"}},
            }
        },
    },
]
# --8<-- [end:components]

# --8<-- [start:call]
CALL = {
    "version": "1.0",
    "callRendererFunction": {
        "functionCallId": "cups",
        "callFunction": {
            "@call": "stock",
            "catalogId": SHOP,
            "args": {"article": "cup"},
        },
    },
}


def count_cups(run_input):
    """Read what the function returned from the last message."""
    _, _, text = run_input.messages[-1].content.partition("A2UI messages:\n")
    result = json.loads(text)["messages"][0]["rendererFunctionResponse"]
    return say(f"There are **{result['value']} cups** in the warehouse.")


# --8<-- [end:call]


def answer(run_input):
    """Show the card, or call the function `stock`, in place of a model."""
    if "cups" in run_input.messages[-1].content:
        return call_tool("look_up", {}, result={"a2ui_operations": [CALL]})
    arguments = {"surfaceId": "scarf", "components": COMPONENTS, "data": {"count": 30}}
    return call_frontend_tool("render_a2ui", arguments)


def after_answer(run_input):
    """Go on after the card was shown, or after the function has returned."""
    if "A2UI messages" in str(run_input.messages[-1].content):
        return count_cups(run_input)
    return say("Only a few scarves are left.")


# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent([answer, after_answer], repeat=True)

# --8<-- [start:options]
options = {
    "title": "Shop Operations",
    "a2ui": A2UI(tool=True, catalog=catalog),
    "suggestions": ["Show the scarves.", "How many cups are there?"],
}
# --8<-- [end:options]

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
