"""An agent that asks the user before some tools of an MCP server run.

Start the agent with `agent` first, then run this file again with `web` or `terminal`.
"""

import sys

import uvicorn
from ag_ui.core import StateSnapshotEvent
from mcp.server import MCPServer
from pydantic import BaseModel
from pydantic_ai import Agent, DeferredToolRequests, ToolReturn, UsageLimits
from pydantic_ai.conversation_store import InMemoryConversationStore
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.function import DeltaToolCall, FunctionModel
from pydantic_ai.ui import StateDeps
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

from ag_ui_kit import Card, ComponentRegistry, Table

server = MCPServer("Stock")
STOCK = {"Wool scarf": 2, "Rain jacket": 14}


@server.tool()
def read_stock() -> dict[str, int]:
    """Return how many pieces of each item the shop has."""
    return STOCK


@server.tool()
def order_item(item: str, pieces: int) -> dict[str, int]:
    """Order more pieces of an item, and return the new stock."""
    STOCK[item] += pieces
    return STOCK


@server.tool()
def delete_item(item: str) -> dict[str, int]:
    """Take an item out of the shop. The agent does not get this tool."""
    del STOCK[item]
    return STOCK


async def answer(messages, info):
    """Read the stock, order scarves, then say so, in place of a real model."""
    part = messages[-1].parts[-1]
    if part.part_kind != "tool-return":
        yield {0: DeltaToolCall(name="read_stock", json_args="{}")}
    elif part.tool_name == "read_stock":
        arguments = '{"item": "Wool scarf", "pieces": 20}'
        yield {0: DeltaToolCall(name="order_item", json_args=arguments)}
    elif part.outcome == "denied":
        yield "I ordered nothing."
    else:
        yield "I ordered 20 wool scarves."


# --8<-- [start:record]
class Shop(BaseModel):
    """What the interface shows."""

    stock: dict[str, int] = {}


async def record(ctx, call_tool, name, args):
    """Call a tool of the server, and send its result to the interface as state."""
    result = await call_tool(name, args)
    ctx.deps.state.stock = result
    changed = StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())
    return ToolReturn(result, metadata=[changed])


# --8<-- [end:record]

# --8<-- [start:toolset]
# `server` is a server of the MCP SDK in the same program. An address works too, such
# as MCPToolset("https://example.com/mcp")
stock = MCPToolset(server, process_tool_call=record)
allowed = stock.filtered(lambda ctx, tool: tool.name != "delete_item")

agent = Agent(
    FunctionModel(stream_function=answer),
    deps_type=StateDeps[Shop],
    output_type=[str, DeferredToolRequests],
    toolsets=[
        allowed.approval_required(lambda ctx, tool, args: tool.name == "order_item")
    ],
)
# --8<-- [end:toolset]

conversations = InMemoryConversationStore()


async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(
        request,
        agent=agent,
        deps=StateDeps(Shop()),
        conversation_store=conversations,
        # The store counts the requests of the whole conversation, and the default
        # limit of 50 would end a long one
        usage_limits=UsageLimits(request_limit=1000),
    )


app = Starlette(routes=[Route("/", run, methods=["POST"])])
cards = ComponentRegistry()


@cards.state("/stock")
def show_stock(stock):
    """Show the pieces of each item."""
    rows = [[item, pieces] for item, pieces in stock.items()]
    return Card(widgets=[Table(columns=["Item", "Pieces"], rows=rows)])


options = {
    "title": "Stock",
    "cards": cards,
    "suggestions": ["Do we have enough wool scarves?"],
}

if __name__ == "__main__":
    if sys.argv[1] == "agent":
        uvicorn.run(app, host="127.0.0.1", port=8000)
    elif sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run("http://127.0.0.1:8000", **options)
    else:
        from ag_ui_kit import terminal

        terminal.run("http://127.0.0.1:8000", **options)
