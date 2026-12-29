# Simulation Agent

An agent that answers "How long does an order wait with 2, 3 and 4 packers?" by simulating a shop. It uses the tools of [desflow](https://jaehyeon.me/desflow/), a simulation library, through its MCP server.

=== "Web"

    ![The table of the simulated shop gets one row after the other, for 2, 3 and 4 packers, and the agent gives the three waits](../assets/moving/simulation-agent-web.gif)

=== "Terminal"

    ![In a terminal, the table of the simulated shop shows 2, 3 and 4 packers, and the agent gives the three waits](../assets/moving/simulation-agent-terminal.gif)

## Before the First Run

Install desflow. The agent starts its server as a process:

```bash
uv tool install "desflow[mcp,kafka]>=1.11.0"
```

## Model of the Shop

```yaml title="examples/simulation_agent/shop.yaml"
# A shop that packs orders. PACKERS sets how many people pack.
# It has no sink, so a run writes nothing.
simulation:
  sim_id: Shop
  factor: 0  # as fast as the computer allows: an hour takes less than a second
  random_seed: 7

resources:
  packers: {current_cap: "${PACKERS:-2}", max_cap: 10}

services:
  # An order takes 3 seconds to pack on average
  packing: {dist: exponential, rate: 0.3333}

arrivals:
  # An order arrives every 1.7 seconds on average
  orders: {dist: exponential, rate: 0.6, spawn: pack}

tasks:
  pack:
    service: packing
    resource: packers
    payload: {event_type: order_packed}

run: {until: 3600}
```

A run covers an hour of the shop and takes about a second. The file names no place to write to, so a run writes nothing.

## Tools from an MCP Server

The agent gets three tools of desflow: `check`, `explain` and `run`. The others are filtered out:

```python title="examples/simulation_agent/agent.py:toolset"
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
        "interface shows the results as a table. At the end, answer in one sentence "
        "with the mean wait of each run in seconds. Only when the question asks for "
        "more than 10 packers, add that the shop has room for 10, so the run used 10."
    ),
)
```

## A Table That Grows

The state holds one row for each run:

```python title="examples/simulation_agent/agent.py:state"
class Run(BaseModel):
    """One simulated hour of the shop."""

    packers: int
    packed: int
    mean_wait: float  # seconds
    utilisation: float  # percent


class SimulationState(BaseModel):
    """What the interface shows: where the shop is slow, and one row for each run."""

    bottleneck: str | None = None
    hint: str | None = None
    runs: list[Run] = []
```

`process_tool_call` names a function that makes each call to the server. It adds each result to the state and sends the state to the chat, so a row appears as soon as its run ends:

```python title="examples/simulation_agent/agent.py:record"
def read_run(summary: dict[str, Any]) -> Run:
    """
    Take the figures of the table from the summary that desflow writes.

    Args:
        summary (dict[str, Any]): The result of the tool `run`.

    Returns:
        Run: One row of the table.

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
        state.bottleneck = result["bottleneck"]
        state.hint = result["hints"][0]["text"] if result["hints"] else None
        result = {"bottleneck": state.bottleneck, "hint": state.hint}
    elif name == "run":
        result = read_run(result)
        # A second run with the same packers replaces the row of the first
        others = [run for run in state.runs if run.packers != result.packers]
        state.runs = [*others, result]
    else:
        return result
    return ToolReturn(
        result, metadata=[StateSnapshotEvent(snapshot=state.model_dump())]
    )
```

The card rounds the figures of desflow and changes nothing else:

```python title="examples/simulation_agent/cards.py:runs"
@cards.state("/runs")
def runs(rows: list[dict[str, Any]]) -> Card | None:
    """
    Show one row for each run. The table grows as the runs end.

    Args:
        rows (list[dict[str, Any]]): The runs so far.

    Returns:
        Card | None: A header and the table, or nothing before the first run.
    """
    if not rows:
        return None
    return Card(widgets=[Header(text="An hour of the shop"), runs_table(rows)])


def runs_table(rows: list[dict[str, Any]]) -> Table:
    """
    Turn runs into a table, with the figures as desflow gave them.

    Args:
        rows (list[dict[str, Any]]): The runs.

    Returns:
        Table: One row for each run.
    """
    return Table(
        columns=["Packers", "Orders packed", "Mean wait (s)", "Utilisation (%)"],
        rows=[
            [
                row["packers"],
                row["packed"],
                round(row["mean_wait"], 2),
                round(row["utilisation"], 1),
            ]
            for row in rows
        ],
    )
```

## Runnable Example

The folder [`examples/simulation_agent`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/simulation_agent) holds the complete example. Start the agent, then open the chat in a second terminal:

```bash
uv run --all-extras python -m examples.simulation_agent.agent
```

```bash
uv run --all-extras python -m examples.simulation_agent.web
# or
uv run --all-extras python -m examples.simulation_agent.terminal
```

At the end, the terminal shows the whole conversation:

```text
┃ How long does an order wait with 2, 3 and 4 packers?

✓ Used 2 tools ▸

    Bottleneck
    packers

    What to change
    packers with 3 units: utilisation 0.6, at most 0.85

✓ Run the shop ▸

    An hour of the shop

    Packers   Orders packed   Mean wait (s)   Utilisation (%)
    ─────────────────────────────────────────────────────────
    2                  2086           10.45              88.6
    3                  2086            0.95              59.0
    4                  2086            0.19              44.3

✓ Used 2 tools ▸

  An order waits 10.45 seconds with 2 packers, 0.95 seconds with 3
  packers, 0.19 seconds with 4 packers.
```

One more packer takes the mean wait from about 10 seconds to about 1. The advice below "What to change" is desflow's own text, which writes 59 percent as 0.6.
