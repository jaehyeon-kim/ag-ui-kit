"""A Pydantic AI agent that shows the page of an MCP server, at http://127.0.0.1:8000."""

import sys
from pathlib import Path
from uuid import uuid4

import uvicorn
from ag_ui.core import ActivitySnapshotEvent
from mcp import Client
from pydantic_ai import Agent, ToolReturn
from pydantic_ai.models.function import DeltaToolCall, FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).parent))
from server import PAGE, server


async def answer(messages, info):
    """Call the tool first, and then answer, as a model would."""
    if any(part.part_kind == "tool-return" for part in messages[-1].parts):
        yield "Here is the parcel of order 1042."
    else:
        yield {0: DeltaToolCall(name="track_parcel", json_args='{"order": 1042}')}


agent = Agent(FunctionModel(stream_function=answer))


# --8<-- [start:tool]
@agent.tool_plain
async def track_parcel(order: int):
    """Show where the parcel of an order is."""
    arguments = {"order": order}
    async with Client(server) as client:
        result = await client.call_tool("track_parcel", arguments)
    page = ActivitySnapshotEvent(
        message_id=str(uuid4()),
        activity_type="mcp-apps",
        content={
            "resourceUri": PAGE,
            "serverId": "parcels",
            "toolInput": arguments,
            "result": result.model_dump(mode="json", by_alias=True, exclude_none=True),
        },
    )
    return ToolReturn(result.structured_content, metadata=[page])


# --8<-- [end:tool]
async def run(request):
    """Answer a run of AG-UI."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
