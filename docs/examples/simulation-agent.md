# Simulation Agent

The Simulation Agent is a Pydantic AI agent that simulates a shop, and answers how long an order waits with 2, 3 and 4 packers. Its tools come from the MCP server of [desflow](https://jaehyeon.me/desflow/), a simulation library. It shows:

- [tools from an MCP server](#tools-from-an-mcp-server) in place of Python functions
- [shared state](#state-of-the-runs) that each call of a tool changes
- [a diagram](#draw-the-model) of the simulated shop
- [figures and a chart](#draw-the-runs) that grow with each run

=== "Web"

    ![The agent draws the model of the shop with its bottleneck. The figures of each run follow, and below them a chart compares the waits for 2, 3 and 4 packers](../assets/moving/simulation-agent-web.gif)

=== "Terminal"

    ![In a terminal, the agent lists the parts of the shop with its bottleneck. The figures of each run follow, and below them bars compare the waits for 2, 3 and 4 packers](../assets/moving/simulation-agent-terminal.gif)

---

<a id="before-the-first-run"></a>

## Requirements

The agent starts the MCP server of desflow as a process, so the command `desflow` has to be installed:

```bash
uv tool install "desflow[mcp,kafka]>=1.11.0"
```

---

## Model of the Shop

`shop.yaml` describes the shop for desflow, with the number of packers as a variable:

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

A run covers an hour of the shop. The file names no sink, so a run writes nothing.

---

## Tools from an MCP Server

`MCPToolset` of Pydantic AI starts the server and offers its tools to the model. `filtered` keeps `check`, `explain` and `run`:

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
        "interface shows the results as a chart. At the end, answer in one sentence "
        "with the mean wait of each run in seconds. Only when the question asks for "
        "more than 10 packers, add that the shop has room for 10, so the run used 10."
    ),
)
```

---

## State of the Runs

The [shared state](../guides/shared-state.md) holds the model of the shop and the figures of each run:

```python title="examples/simulation_agent/agent.py:state"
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
```

`process_tool_call` of the toolset takes a function that makes each call to the server. `record` adds the result to the state and returns a state snapshot with it, so a card changes as soon as a run ends:

```python title="examples/simulation_agent/agent.py:record"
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
```

---

## Draw the Model

The card function for `/model` draws the parts of the shop and the ways between them as a [`Diagram`](../widgets/data/diagram.md), with the style `warning` for the bottleneck:

```python title="examples/simulation_agent/cards.py:model"
@cards.state("/model")
def model(shop: dict[str, Any] | None) -> Card | None:
    """
    Draw the parts of the shop, with a warning on the one where orders wait longest.

    Args:
        shop (dict[str, Any] | None): The model, once the agent has read it.

    Returns:
        Card | None: A diagram, or nothing before the agent has read the model.
    """
    if shop is None:
        return None
    nodes = [
        DiagramNode(
            id=part["id"],
            label=part["label"],
            style="warning" if part["label"] == shop["bottleneck"] else "normal",
        )
        for part in shop["parts"]
    ]
    edges = [
        DiagramEdge(source=step["source"], target=step["target"], label=step["kind"])
        for step in shop["steps"]
    ]
    header = Header(text="Model of the shop", subtitle="The bottleneck has a warning")
    hint = [Section(title="What to change", text=shop["hint"])] if shop["hint"] else []
    return Card(widgets=[header, Diagram(nodes=nodes, edges=edges), *hint])
```

The browser shows boxes and arrows. The terminal writes each arrow as a line.

---

## Draw the Runs

The card function for `/runs` shows the newest run as [`Metrics`](../widgets/data/metrics.md). From the second run on, a [`BarChart`](../widgets/charts/bar-chart.md) compares the waits of all runs. With `better="down"`, a shorter wait is green:

```python title="examples/simulation_agent/cards.py:runs"
@cards.state("/runs")
def runs(rows: list[dict[str, Any]]) -> Card | None:
    """
    Show the newest run in figures. From the second run on, bars compare the waits.

    Args:
        rows (list[dict[str, Any]]): The runs so far.

    Returns:
        Card | None: The figures, the chart and a table, or nothing before the first run.
    """
    if not rows:
        return None
    waits = BarChart.from_records(
        [{**row, "mean_wait": round(row["mean_wait"], 2)} for row in rows],
        labels="packers",
        series={"mean_wait": "Mean wait"},
        title="Mean wait by number of packers",
        unit="s",
    )
    return Card(
        widgets=[
            Header(
                text="An hour of the shop",
                subtitle=f"Newest run: {rows[-1]['packers']} packers",
            ),
            runs_metrics(rows),
            *([waits] if len(rows) > 1 else []),
            Collapsible(title="All figures", widgets=[runs_table(rows)]),
        ]
    )


def runs_metrics(rows: list[dict[str, Any]]) -> Metrics:
    """
    Show the figures of the newest run, with the change since the run before it.

    Args:
        rows (list[dict[str, Any]]): The runs.

    Returns:
        Metrics: The wait, the utilisation and the packed orders.
    """
    newest = rows[-1]
    waits = [round(row["mean_wait"], 2) for row in rows]
    change = None
    if len(waits) > 1 and waits[-2]:
        change = f"{(newest['mean_wait'] / rows[-2]['mean_wait'] - 1) * 100:+.0f} %"
    return Metrics(
        items=[
            Metric(
                label="Mean wait",
                value=waits[-1],
                unit="s",
                change=change,
                better="down",
                trend=waits if len(waits) > 1 else [],
            ),
            Metric(
                label="Utilisation", value=round(newest["utilisation"], 1), unit="%"
            ),
            Metric(label="Orders packed", value=newest["packed"]),
        ]
    )
```

The card rounds the figures of desflow and changes nothing else. A closed [`Collapsible`](../widgets/layout/collapsible.md) holds all of them as a table:

```python title="examples/simulation_agent/cards.py:table"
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

---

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

    Model of the shop
    The bottleneck has a warning

    orders → pack: spawn
    pack → ⚠ packers: uses
    pack → exit: next

    What to change
    packers with 3 units: utilisation 0.6, at most 0.85

✓ Run the shop ▸

    An hour of the shop
    Newest run: 4 packers

    Mean wait                         Utilisation
    0.19 s                            44.3 %
    ↓ 80 %
    ███████████▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁▁

    Orders packed
    2086

    Mean wait by number of packers
    2 ████████████████████████████████████████████████████████ 10.45 s
    3 █████                                                    0.95 s
    4 █                                                        0.19 s

    ▶ All figures

✓ Used 2 tools ▸

  An order waits 10.45 seconds with 2 packers, 0.95 seconds with 3
  packers, 0.19 seconds with 4 packers.
```

The words on the arrows and the advice below "What to change" come from desflow. Its 0.6 is the utilisation as a share of 1.
