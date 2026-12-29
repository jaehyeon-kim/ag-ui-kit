"""Shop Operations: a coordinator that delegates to a services and a simulation agent.

It needs Docker, odctl and desflow:
    uv tool install "odctl[mcp]>=1.15.0"
    uv tool install "desflow[mcp,kafka]>=1.11.0"
Before the first run: odctl init, in this folder
Run it with: uv run --all-extras python -m examples.shop_operations.agent
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import uvicorn
from ag_ui.core import (
    BaseEvent,
    RunErrorEvent,
    RunFinishedEvent,
    RunStartedEvent,
    StateSnapshotEvent,
    SubagentFinishedEvent,
    SubagentStartedEvent,
)
from fastmcp.client.transports import StdioTransport
from pydantic import BaseModel
from pydantic_ai import (
    Agent,
    CustomEvent,
    DeferredToolRequests,
    RunContext,
    ToolReturn,
)
from pydantic_ai.conversation_store import InMemoryConversationStore
from pydantic_ai.mcp import CallToolFunc, MCPToolset
from pydantic_ai.ui import StateDeps
from pydantic_ai.ui.ag_ui import AGUIAdapter, AGUIEventStream
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from examples.models import example_model
from examples.shop_operations.scripted import coordinator, services_answer, simulation
from examples.simulation_agent.agent import Run, read_run


# --8<-- [start:deps]
class Found(BaseModel):
    """What the tools of the two delegates found. The agents and the chat share it."""

    containers: list[dict[str, Any]] | None = None
    """The containers, None before the first look."""
    runs: list[Run] = []


Shared = StateDeps[Found]


async def keep(
    ctx: RunContext[Shared], call_tool: CallToolFunc, name: str, args: dict[str, Any]
) -> Any:
    """
    Call a tool of odctl or desflow, and keep its rows for the coordinator.

    Args:
        ctx (RunContext[Shared]): The run of the delegate, which holds the shared rows.
        call_tool (CallToolFunc): Calls the tool on the MCP server.
        name (str): The name of the tool.
        args (dict[str, Any]): The arguments that the model chose.

    Returns:
        Any: What the delegate's model reads.
    """
    result: Any = await call_tool(name, args)
    if name == "ps":
        ctx.deps.state.containers = result["containers"]
    elif name == "run":
        result = read_run(result)
        ctx.deps.state.runs.append(result)
    return result


# --8<-- [end:deps]

FOLDER = str(Path(__file__).parent)

# --8<-- [start:services]
odctl = MCPToolset[Shared](
    StdioTransport(
        "odctl", ["mcp", "--allow-changes"], env=dict(os.environ), cwd=FOLDER
    ),
    process_tool_call=keep,
    init_timeout=30,
    # The first start of a service downloads its images
    read_timeout=1800,
)
READ_ONLY = {"list", "explain", "ps", "info", "logs"}

services_agent = Agent(
    example_model(services_answer),
    name="services_agent",
    deps_type=Shared,
    toolsets=[odctl.filtered(lambda ctx, tool: tool.name in READ_ONLY)],
    instructions=(
        "You report on local services with the tools of odctl. Kafka is the profile "
        "kafka-lite. Call ps with the profile, then answer in one sentence."
    ),
)
# --8<-- [end:services]

# --8<-- [start:simulation]
desflow = MCPToolset[Shared](
    StdioTransport("desflow", ["mcp", "--allow-changes"], cwd=FOLDER),
    process_tool_call=keep,
    init_timeout=30,
    # How often the model may correct a call that desflow refused
    max_retries=3,
)
SIMULATION_TOOLS = {"check", "explain", "run"}

simulation_agent = Agent(
    example_model(simulation),
    name="simulation_agent",
    deps_type=Shared,
    toolsets=[desflow.filtered(lambda ctx, tool: tool.name in SIMULATION_TOOLS)],
    instructions=(
        "You simulate a shop with the tools of desflow. The model of the shop is the "
        "file shop_kafka.yaml. Call check with the file only. Then call run with the "
        'file, until "3600", seed 7 and variables {"PACKERS": "<number>"}, and no '
        "other argument. Only run sends the orders to Kafka, so never answer before "
        "it. Answer in one sentence. Only when the question asks for more than 10 "
        "packers, add that the shop has room for 10, so the run used 10."
    ),
)
# --8<-- [end:simulation]

# --8<-- [start:coordinator]
agent = Agent(
    example_model(coordinator),
    name="shop_operations",
    deps_type=Shared,
    output_type=[str, DeferredToolRequests],
    instructions=(
        "You run the operations of a simulated shop. Ask the services agent whether "
        "Kafka runs. When it does not and the user wants it, start the profile "
        "kafka-lite, then ask again. When Kafka runs, ask the simulation agent for "
        "the run. Never ask for permission in your answer: call the tool, and the "
        "interface asks the user. When the user denies it, say that the user denied "
        "the start. When the user asks again, call the tool again. The interface "
        "shows tables, so answer in one sentence."
    ),
)
# --8<-- [end:coordinator]


# --8<-- [start:show]
@dataclass(kw_only=True)
class Shown(CustomEvent):
    """An event of AG-UI from another agent, which the adapter sends as it is."""

    event: BaseEvent

    def to_payload(self) -> BaseEvent:
        """
        Return what the chat receives.

        Returns:
            BaseEvent: The event.
        """
        return self.event


async def delegate(
    ctx: RunContext[Shared], helper: Agent[Shared, str], question: str
) -> str:
    """
    Let another agent answer a question, and show its work under its name.

    Args:
        ctx (RunContext[Shared]): The run of the coordinator.
        helper (Agent[Shared, str]): The other agent.
        question (str): What the coordinator asks it.

    Returns:
        str: The answer.
    """
    own_id = str(ctx.tool_call_id)
    start = SubagentStartedEvent(subagent_run_id=own_id, name=str(helper.name))
    await ctx.emit(Shown(event=start))
    error = ""
    async with helper.run_stream_events(
        question, deps=ctx.deps, usage=ctx.usage
    ) as work:
        async for event in AGUIEventStream().transform_stream(work):
            if isinstance(event, RunErrorEvent):
                error = event.message
            # The run is that of the coordinator, and has one start and one end
            elif not isinstance(event, RunStartedEvent | RunFinishedEvent):
                owned = event.model_copy(update={"subagent_run_id": own_id})
                await ctx.emit(Shown(event=owned))
    if work.result is None:
        raise RuntimeError(error)
    await ctx.emit(Shown(event=SubagentFinishedEvent(subagent_run_id=own_id)))
    return work.result.output


# --8<-- [end:show]


# --8<-- [start:delegate]
class ServicesReport(BaseModel):
    """The services agent's answer, with the containers it saw."""

    answer: str
    containers: list[dict[str, Any]]


@agent.tool
async def ask_services(
    ctx: RunContext[Shared], question: str
) -> ToolReturn[ServicesReport]:
    """Ask the services agent about the local services, such as whether Kafka runs."""
    answer = await delegate(ctx, services_agent, question)
    found = ctx.deps.state
    report = ServicesReport(answer=answer, containers=found.containers or [])
    # The chat draws the state, so it gets all of it
    return ToolReturn(
        report, metadata=[StateSnapshotEvent(snapshot=found.model_dump())]
    )


# --8<-- [end:delegate]


# --8<-- [start:approval]
@agent.tool_plain(requires_approval=True)
async def start_services(profiles: list[str]) -> str:
    """Start profiles of odctl, such as kafka-lite. A person approves each call."""
    return str(await odctl.direct_call_tool("up", {"profiles": profiles}))


# --8<-- [end:approval]


class SimulationReport(BaseModel):
    """The simulation agent's answer, with its runs and the topic they wrote to."""

    answer: str
    runs: list[Run]
    topic: str = "sim-events"


@agent.tool
async def ask_simulation(
    ctx: RunContext[Shared], question: str
) -> ToolReturn[SimulationReport]:
    """Ask the simulation agent to run the shop and send its orders to Kafka."""
    answer = await delegate(ctx, simulation_agent, question)
    found = ctx.deps.state
    report = SimulationReport(answer=answer, runs=found.runs)
    return ToolReturn(
        report, metadata=[StateSnapshotEvent(snapshot=found.model_dump())]
    )


conversations = InMemoryConversationStore()


async def run(request: Request) -> Response:
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(
        request,
        agent=agent,
        deps=StateDeps(Found()),
        conversation_store=conversations,
    )


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
