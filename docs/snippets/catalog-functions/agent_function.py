"""A card that calls functions of the agent. Run it with `web` or `terminal`."""

import json
import sys

from ag_ui_kit import A2UI, ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, say

SHOP = "https://shop.example.com/a2ui/v1"
PRICES = {"scarf": "48 €"}


def call(name):
    """Return the call of a function of the agent."""
    return {"@call": name, "args": {"article": "scarf"}}


# --8<-- [start:components]
COMPONENTS = [
    {"id": "root", "component": "Column", "children": ["title", "price", "reserve"]},
    {"id": "title", "component": "Text", "variant": "h2", "text": "Wool scarf"},
    {"id": "price", "component": "Text", "text": call("price")},
    {
        "id": "reserve",
        "component": "Button",
        "label": "Reserve one",
        "action": {"functionCall": call("reserve")},
    },
]
# --8<-- [end:components]
surface = {"surfaceId": "scarf"}
CARD = [
    {"version": "1.0", "createSurface": {**surface, "catalogId": SHOP}},
    {"version": "1.0", "updateComponents": {**surface, "components": COMPONENTS}},
]


# --8<-- [start:answer]
def answer_calls(text):
    """Run each function that the card has called, and return the changes for the chat."""
    changes = []
    for message in json.loads(text)["messages"]:
        call = message["callAgentFunction"]
        function = call["callFunction"]
        article = function["args"]["article"]
        if function["@call"] == "price":
            value = PRICES[article]
        else:
            value = f"One {article} is reserved until Friday."
        response = {"functionCallId": call["functionCallId"], "value": value}
        changes.append({"version": "1.0", "agentFunctionResponse": response})
    return {"a2ui_operations": changes}


# --8<-- [end:answer]


def run(run_input):
    """Show the card, or answer its calls, in place of a model."""
    _, is_call, text = run_input.messages[-1].content.partition("A2UI messages:\n")
    if is_call:
        return call_tool("answer_card", {}, result=answer_calls(text))
    card = call_tool("show_article", {}, result={"a2ui_operations": CARD})
    return [card, say("This is the scarf.")]


# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent([run], repeat=True)

# --8<-- [start:options]
options = {
    "title": "Shop Assistant",
    "a2ui": A2UI(agent_values=True),
    "suggestions": ["Show the scarf."],
}
# --8<-- [end:options]

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
