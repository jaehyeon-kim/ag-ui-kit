"""An MCP app that tells the agent what is packed, keeps its state and saves a file."""

from pathlib import Path

from ag_ui_kit import Apps, ScriptedAgent, web
from ag_ui_kit.client.scripted import say, show_activity

PAGE = "ui://packing/order.html"
ARTICLES = ["Wool scarf", "Tea cup", "Candle"]


def read(request):
    """Return the page, in place of an MCP server."""
    page = Path(__file__).with_name("packing.html").read_text(encoding="utf-8")
    kind = "text/html;profile=mcp-app"
    return {"contents": [{"uri": PAGE, "mimeType": kind, "text": page}]}


def answer(run_input):
    """Show the page, or repeat what it says is packed."""
    if "packed" in run_input.messages[-1].content:
        notes = [entry.value for entry in run_input.context]
        return say(notes[0] if notes else "The page does not tell me.")
    result = {
        "content": [{"type": "text", "text": ", ".join(ARTICLES)}],
        "structuredContent": {"articles": ARTICLES},
    }
    app = {"resourceUri": PAGE, "serverId": "packing", "result": result}
    return [show_activity("mcp-apps", app), say("These articles are in order 1042.")]


# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent([answer], repeat=True)

# --8<-- [start:options]
options = {
    "title": "Shop Assistant",
    "apps": Apps(request=read, context_servers=["packing"]),
    "suggestions": ["Pack order 1042.", "What is packed?"],
}
# --8<-- [end:options]

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, **options)
