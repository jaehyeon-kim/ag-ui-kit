"""The Local Services Agent: reads and starts local services through odctl.

It needs Docker and odctl: uv tool install "odctl[mcp]>=1.15.0"
Before the first run: odctl init, in this folder
Run it with: uv run --all-extras python -m examples.local_services_agent.agent
"""

import os
from pathlib import Path
from typing import Any

import uvicorn
from fastmcp.client.transports import StdioTransport
from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.conversation_store import InMemoryConversationStore
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.toolsets import AbstractToolset
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from examples.local_services_agent.scripted import answer
from examples.models import example_model

# --8<-- [start:toolset]
FOLDER = Path(__file__).parent
# `down` is left out, because it can remove data
TOOLS = {"list", "explain", "ps", "info", "logs", "up"}


def with_approval(odctl: MCPToolset[Any]) -> AbstractToolset[Any]:
    """
    Keep the tools the agent may use, and ask the user before `up`.

    Args:
        odctl (MCPToolset[Any]): The tools of `odctl mcp --allow-changes`.

    Returns:
        AbstractToolset[Any]: The tools for the agent.
    """
    allowed = odctl.filtered(lambda ctx, tool: tool.name in TOOLS)
    # `up` can replace a container, and with it the data inside
    return allowed.approval_required(lambda ctx, tool, args: tool.name == "up")


odctl = MCPToolset[Any](
    StdioTransport(
        "odctl",
        ["mcp", "--allow-changes"],
        # Docker reads variables such as DOCKER_HOST, so the process gets them all
        env=dict(os.environ),
        cwd=str(FOLDER),
    ),
    init_timeout=30,
    # The first start of a service downloads its images
    read_timeout=1800,
)
# --8<-- [end:toolset]

# --8<-- [start:agent]
agent = Agent(
    example_model(answer),
    name="local_services_agent",
    output_type=[str, DeferredToolRequests],
    toolsets=[with_approval(odctl)],
    instructions=(
        "You look after the local services of a developer with the tools of odctl. "
        "Kafka is the profile kafka-lite. Follow these steps for every message, "
        "because a service can stop at any time and an earlier answer is out of date. "
        "1. Call the tool ps with the profile. 2. If the service does not run and the "
        "user asked to start it, call the tool up with the profile, then the tool ps "
        "again. 3. Answer in one sentence, because the interface shows the containers "
        "as a table. If the user denied up, say so."
    ),
)
# --8<-- [end:agent]

conversations = InMemoryConversationStore()


async def run(request: Request) -> Response:
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(
        request, agent=agent, conversation_store=conversations
    )


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
