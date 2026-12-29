"""The Simulation Agent: runs a shop in desflow and compares how long an order waits.

It needs desflow: uv tool install "desflow[mcp,kafka]>=1.11.0"
Run it with: uv run --all-extras python -m examples.simulation_agent.agent
"""

from pathlib import Path
from typing import Any

import uvicorn
from ag_ui.core import StateSnapshotEvent
from fastmcp.client.transports import StdioTransport
from pydantic import BaseModel, ValidationError
from pydantic_ai import Agent, RunContext, ToolReturn
from pydantic_ai.exceptions import ModelRetry
from pydantic_ai.mcp import CallToolFunc, MCPToolset
from pydantic_ai.ui import StateDeps
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from examples.models import example_model
from examples.simulation_agent.scripted import answer


# --8<-- [start:state]
class Run(BaseModel):
    """One simulated hour of the shop."""

    packers: int
    packed: int
    mean_wait: float  # seconds
    utilisation: float  # percent


class Part(BaseModel):
    """One part of the shop, such as its packers."""

    id: str
    label: str


class Step(BaseModel):
    """A way between two parts, such as an order that uses a packer."""

    source: str
    target: str
    kind: str


class ShopModel(BaseModel):
    """What desflow reads in the file of the shop."""

    parts: list[Part]
    steps: list[Step]
    bottleneck: str | None
    hint: str | None


class SimulationState(BaseModel):
    """What the interface shows: the model of the shop, and the figures of each run."""

    model: ShopModel | None = None
    runs: list[Run] = []


# --8<-- [end:state]


# --8<-- [start:record]
def read_model(explained: dict[str, Any]) -> ShopModel:
    """
    Take the parts of the shop and its bottleneck from what desflow explains.

    Args:
        explained (dict[str, Any]): The result of the tool `explain`.

    Returns:
        ShopModel: The parts, the ways between them, and what desflow would change.
    """
    graph, hints = explained["graph"], explained["hints"]
    return ShopModel(
        parts=graph["nodes"],
        steps=graph["edges"],
        bottleneck=explained["bottleneck"],
        hint=hints[0]["text"] if hints else None,
    )


def read_run(summary: dict[str, Any]) -> Run:
    """
    Take the figures of a run from the summary that desflow writes.

    Args:
        summary (dict[str, Any]): The result of the tool `run`.

    Returns:
        Run: The figures that the cards show.

    Raises:
        ModelRetry: The model chose arguments that give no such figures.
    """
    figures = {s["statistic"]: s["value"] for s in summary.get("statistics", [])}
    try:
        return Run(
            packers=figures["resources.packers.capacity"],
            packed=figures["tasks.pack.finished"],
            mean_wait=figures["tasks.pack.wait_mean"],
            utilisation=figures["resources.packers.utilization_avg"],
        )
    except (KeyError, ValidationError) as error:
        raise ModelRetry(
            'This run has no mean wait. Use until "3600" and no replications.'
        ) from error


async def record(
    ctx: RunContext[StateDeps[SimulationState]],
    call_tool: CallToolFunc,
    name: str,
    args: dict[str, Any],
) -> Any:
    """
    Call a tool of desflow, and add its result to the state.

    Args:
        ctx (RunContext[StateDeps[SimulationState]]): The run, which holds the state.
        call_tool (CallToolFunc): Calls the tool on the MCP server.
        name (str): The name of the tool.
        args (dict[str, Any]): The arguments that the model chose.

    Returns:
        Any: What the model reads. For `explain` and `run` it carries a state snapshot.
    """
    result: Any = await call_tool(name, args)
    state = ctx.deps.state
    if name == "explain":
        state.model = read_model(result)
        result = {"bottleneck": state.model.bottleneck, "hint": state.model.hint}
    elif name == "run":
        result = read_run(result)
        # A second run with the same packers replaces the first one
        others = [run for run in state.runs if run.packers != result.packers]
        state.runs = [*others, result]
    else:
        return result
    return ToolReturn(
        result, metadata=[StateSnapshotEvent(snapshot=state.model_dump())]
    )


# --8<-- [end:record]

# --8<-- [start:toolset]
FOLDER = Path(__file__).parent
TOOLS = {"check", "explain", "run"}

desflow = MCPToolset[StateDeps[SimulationState]](
    # The server works in this folder, so the model names the file as shop.yaml.
    # `run` exists only with --allow-changes, because a run can write to a sink.
    StdioTransport("desflow", ["mcp", "--allow-changes"], cwd=str(FOLDER)),
    process_tool_call=record,
    init_timeout=30,
    # How often the model may correct a call that desflow refused
    max_retries=3,
)

agent = Agent(
    example_model(answer),
    name="simulation_agent",
    deps_type=StateDeps[SimulationState],
    toolsets=[desflow.filtered(lambda ctx, tool: tool.name in TOOLS)],
    instructions=(
        "You answer questions about a shop by simulating it. The model of the shop is "
        "the file shop.yaml. First call check and explain, with the file only. Then "
        "call run once for each number of packers in the question, with the file, "
        'until "3600", seed 7 and variables {"PACKERS": "<number>"}, and no other '
        "argument. Only run gives waiting times, so never answer before it. The "
        "interface shows the results as a chart. At the end, answer in one sentence "
        "with the mean wait of each run in seconds. Only when the question asks for "
        "more than 10 packers, add that the shop has room for 10, so the run used 10."
    ),
)
# --8<-- [end:toolset]


async def run(request: Request) -> Response:
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(
        request, agent=agent, deps=StateDeps(SimulationState())
    )


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
