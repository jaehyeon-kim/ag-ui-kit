"""Shows the page of an MCP server in the chat of a shop."""

import sys
from pathlib import Path

from mcp import Client

from ag_ui_kit import Apps, ScriptedAgent, web
from ag_ui_kit.client.scripted import say, show_activity

sys.path.insert(0, str(Path(__file__).parent))
from server import PAGE, server

parcel = show_activity(
    "mcp-apps",
    {
        "resourceUri": PAGE,
        "serverId": "parcels",
        "toolInput": {"order": 1042},
        "result": {
            "content": [{"type": "text", "text": "At the warehouse"}],
            "structuredContent": {"step": 1, "place": "At the warehouse"},
        },
    },
)
agent = ScriptedAgent(
    [
        [parcel, say("Here is the parcel of order 1042.")],
        say("The carrier brings order 1042 on **Saturday**."),
    ],
    repeat=True,
    delay=0.05,
)


# --8<-- [start:web]
async def ask(request):
    """Pass a request of the chat on to the MCP server."""
    async with Client(server) as client:
        if request.method == "tools/call":
            return await client.call_tool(**request.params)
        return await client.read_resource(**request.params)


apps = Apps(request=ask, allowed_tools=["track_parcel"])

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        suggestions=["Where is order 1042?"],
        apps=apps,
    )
# --8<-- [end:web]
