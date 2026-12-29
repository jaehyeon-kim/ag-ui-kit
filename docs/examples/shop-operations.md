# Shop Operations

Three agents that work together. A coordinator talks to the user. It asks a services agent whether Kafka runs, and a simulation agent to send an hour of orders to it. It joins the [Simulation Agent](simulation-agent.md) and the [Local Services Agent](local-services-agent.md).

=== "Web"

    ![The coordinator finds that Kafka is not running, starts it after the user approves, and lets the simulated hour run. One card has a tab with the containers and a tab with the figures of the hour, which the user opens](../assets/moving/shop-operations-web.gif)

=== "Terminal"

    ![In a terminal, the coordinator starts Kafka after the user approves, and lets the simulated hour run. One card has a tab with the containers and a tab with the figures of the hour, which the user opens](../assets/moving/shop-operations-terminal.gif)

## Before the First Run

It needs Docker, odctl and desflow:

```bash
uv tool install "odctl[mcp]>=1.15.0"
uv tool install "desflow[mcp,kafka]>=1.11.0"
(cd examples/shop_operations && odctl init)
```

## Tools of the Coordinator

| Tool | What it does | What the chat shows |
|---|---|---|
| `ask_services` | runs the services agent, whose tools only read | the containers, in the tab Services |
| `start_services` | starts profiles of odctl after an approval | the approval |
| `ask_simulation` | runs the simulation agent | the figures of the run, in the tab Simulation |

```python title="examples/shop_operations/agent.py:coordinator"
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
```

## Delegate to Another Agent

A tool runs the other agent and returns its answer:

```python title="examples/shop_operations/agent.py:delegate"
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
```

The user must see the containers themselves, and not a sentence about them. So `deps=ctx.deps` gives the three agents one state, and the tools of the services agent and the simulation agent store their rows in it. The tools of the coordinator send it to the chat:

```python title="examples/shop_operations/agent.py:deps"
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
```

The simulation agent has three tools of desflow, on the same shop with Kafka as the place for its orders:

```python title="examples/shop_operations/agent.py:simulation"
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
```

## Show the Work of an Agent

The AG-UI adapter of Pydantic AI sends only what the coordinator does. `delegate` also sends the events of the other agent, between a `SUBAGENT_STARTED` and a `SUBAGENT_FINISHED`, and the chat shows them [under its name](../guides/several-agents.md#show-the-work-of-sub-agents). `usage=ctx.usage` counts the tokens of all three agents together:

```python title="examples/shop_operations/agent.py:show"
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
```

An error of the other agent goes to the coordinator as an error of its tool, which ends the run.

## Approval in the Coordinator

The services agent can only read. Starting a service is a tool of the coordinator, so the question reaches the user directly. It starts exactly the profiles that the user approved:

```python title="examples/shop_operations/agent.py:services"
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
```

```python title="examples/shop_operations/agent.py:approval"
@agent.tool_plain(requires_approval=True)
async def start_services(profiles: list[str]) -> str:
    """Start profiles of odctl, such as kafka-lite. A person approves each call."""
    return str(await odctl.direct_call_tool("up", {"profiles": profiles}))
```

## One Card with Tabs

One function draws the whole state, with a tab for each agent. It puts the cards of the other two examples into the tabs. The card changes in place, and the tab that the user opened stays open:

```python title="examples/shop_operations/cards.py:shop"
@cards.state()
def shop(found: dict[str, Any]) -> Card | None:
    """
    Show what the two agents found, each in its own tab.

    Args:
        found (dict[str, Any]): The state of the coordinator.

    Returns:
        Card | None: The two tabs, or nothing before the first look.
    """
    if found.get("containers") is None:
        return None
    services = containers_card(found["containers"])
    simulation = runs(found["runs"])
    if simulation is None:
        text = Text(text="No orders were sent.", style="muted")
        simulation = Card(widgets=[text])
    else:
        topic = Link(title="Orders in Kafka UI", url=KAFKA_UI, text="Topic sim-events")
        simulation.widgets.append(Links(items=[topic]))
    tabs = [
        Tab(label="Services", widgets=services.widgets),
        Tab(label="Simulation", widgets=simulation.widgets),
    ]
    return Card(widgets=[Tabs(tabs=tabs)])
```

## Runnable Example

The folder [`examples/shop_operations`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/shop_operations) holds the complete example. Start the agent, then open the chat in a second terminal:

```bash
uv run --all-extras python -m examples.shop_operations.agent
```

```bash
uv run --all-extras python -m examples.shop_operations.web
# or
uv run --all-extras python -m examples.shop_operations.terminal
```

The user types "Send an hour of orders with 3 packers to Kafka, and start Kafka if it is not running.", approves the start, and opens the tab Simulation. This output is from the test of the example, which replays the answers of odctl and runs desflow without Kafka:

```text
┃ Send an hour of orders with 3 packers to Kafka, and start Kafka if it
┃ is not running.

✓ Ask services ▸

✓ Services agent: done ▸

     Services  Simulation
    ━━━━━━━━━━╸━━━━━━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    An hour of the shop
    Newest run: 3 packers

    Mean wait                         Utilisation
    0.95 s                            59 %

    Orders packed
    2086

    ▶ All figures

    • Orders in Kafka UI
      http://127.0.0.1:8086
      Topic sim-events

✓ Start services ▸

  ┃
  ┃  Start these services?
  ┃
  ┃  Profiles   kafka-lite
  ┃
  ┃  Approved
  ┃

✓ Ask services ▸

✓ Services agent: done ▸

✓ Ask simulation ▸

✓ Simulation agent: done ▸

  The events of 2086 orders are in the topic sim-events.
```

Kafka UI at `http://127.0.0.1:8086` shows the orders in the topic `sim-events`. `odctl down kafka-lite`, in the example's folder, stops Kafka again.
