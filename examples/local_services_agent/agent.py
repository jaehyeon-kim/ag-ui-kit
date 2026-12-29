"""The Local Services Agent: reads and starts local services through odctl.

It needs Docker and odctl: uv tool install "odctl[mcp]>=1.15.0"
Before the first run: odctl init, in this folder
Run it with: uv run --all-extras python -m examples.local_services_agent.agent
"""

import asyncio
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import uvicorn
from ag_ui.core import ActivitySnapshotEvent
from fastmcp.client.transports import StdioTransport
from pydantic_ai import (
    Agent,
    CustomEvent,
    DeferredToolRequests,
    ModelRetry,
    RunContext,
)
from pydantic_ai.conversation_store import InMemoryConversationStore
from pydantic_ai.mcp import CallToolFunc, MCPToolset
from pydantic_ai.toolsets import AbstractToolset
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from examples.local_services_agent.scripted import answer
from examples.models import example_model

FOLDER = Path(__file__).parent

# --8<-- [start:progress]
# A server of odctl runs one tool at a time, so a second one looks while `up` runs.
# Without --allow-changes it can only read.
watcher = MCPToolset[Any](
    StdioTransport("odctl", ["mcp"], env=dict(os.environ), cwd=str(FOLDER)),
    init_timeout=30,
)
SECONDS_BETWEEN_LOOKS = 1.0


@dataclass(kw_only=True)
class StartProgress(CustomEvent):
    """How far the services have come, which the chat receives as an activity."""

    call_id: str
    services: list[dict[str, str]]

    def to_payload(self) -> ActivitySnapshotEvent:
        """
        Return what the chat receives.

        Returns:
            ActivitySnapshotEvent: The event. The same id changes the same card.
        """
        return ActivitySnapshotEvent(
            message_id=f"start-{self.call_id}",
            activity_type="start_services",
            content={"services": self.services},
        )


async def report_start(
    ctx: RunContext[Any], call_tool: CallToolFunc, name: str, args: dict[str, Any]
) -> Any:
    """
    Call a tool of odctl. While `up` runs, tell the chat how far each service has come.

    Args:
        ctx (RunContext[Any]): The run of the agent.
        call_tool (CallToolFunc): Calls the tool on the MCP server.
        name (str): The name of the tool.
        args (dict[str, Any]): The arguments that the model chose.

    Returns:
        Any: The result of the tool.
    """
    if name != "up":
        return await call_tool(name, args)

    async def look(end: str | None = None) -> None:
        try:
            found = await watcher.direct_call_tool("ps", {"profiles": args["profiles"]})
        except ModelRetry:
            return  # a look that fails must not end the start
        containers = {c["service"]: c for c in found["containers"]}
        services = [
            {"name": service, "status": status_of(containers.get(service), end)}
            for service in names
        ]
        await ctx.emit(StartProgress(call_id=str(ctx.tool_call_id), services=services))

    async with watcher:
        names: list[str] = []
        for profile in args["profiles"]:
            found = await watcher.direct_call_tool("explain", {"profile": profile})
            names += [s["name"] for s in found["services"] if s["name"] not in names]
        starting = asyncio.ensure_future(call_tool(name, args))
        try:
            while not starting.done():
                await look()
                await asyncio.wait([starting], timeout=SECONDS_BETWEEN_LOOKS)
        finally:
            # The user can stop the run while the services start
            starting.cancel()
        await look("failed" if starting.exception() else "done")
        return starting.result()


def status_of(container: dict[str, Any] | None, end: str | None = None) -> str:
    """
    Turn the state of a container into the status of a step.

    Args:
        container (dict[str, Any] | None): The container, as odctl describes it.
        end (str | None): How `up` ended, "done" or "failed", or None while it runs.

    Returns:
        str: A status of `Task`.
    """
    if container is None:
        return "skipped" if end else "waiting"
    if container["state"] == "running" and container["health"] in (None, "healthy"):
        return "done"
    if end == "done" and container["state"] == "exited":
        # A service that only prepares another one ends by itself
        return "done"
    return "failed" if end else "running"


# --8<-- [end:progress]

# --8<-- [start:toolset]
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
    process_tool_call=report_start,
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
