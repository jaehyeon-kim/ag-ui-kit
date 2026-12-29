"""An MCP server with a tool that has a page of its own."""

from pathlib import Path

from mcp.server.mcpserver import MCPServer

PAGE = "ui://parcels/track.html"
PLACES = ["At the warehouse", "In a van near Porto", "At the depot in Lisbon"]
asked = []

server = MCPServer("parcels")


# --8<-- [start:server]
@server.tool(meta={"ui": {"resourceUri": PAGE}})
def track_parcel(order: int) -> dict[str, int | str]:
    """Say where the parcel of an order is."""
    asked.append(order)
    step = min(len(asked) + 1, len(PLACES))
    return {"step": step, "place": PLACES[step - 1]}


@server.resource(PAGE, mime_type="text/html;profile=mcp-app")
def page() -> str:
    """The page that shows a parcel."""
    return Path(__file__).with_name("track.html").read_text(encoding="utf-8")


# --8<-- [end:server]
