# Pydantic AI

How to give a Pydantic AI agent an AG-UI endpoint, and the parts of the agent that an interface depends on. The code comes from the examples of ag-ui-kit, and the comment above each block names its file.

- [A Whole Agent](#a-whole-agent)
- [Shared State](#shared-state)
- [Approvals](#approvals)
- [Tools of an MCP Server](#tools-of-an-mcp-server)
- [Results of MCP Tools as State](#results-of-mcp-tools-as-state)
- [Several Agents](#several-agents)

## A Whole Agent

The endpoint is one POST route that hands the request to `AGUIAdapter`. The model here is a fixed answer; put the user's model in its place:

```python
# docs/snippets/getting-started/agent.py
"""A Pydantic AI agent with an AG-UI endpoint at http://127.0.0.1:8000."""

import asyncio

import uvicorn
from pydantic_ai import Agent
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route


async def answer(messages, info):
    """Give the same answer to every question, one word at a time."""
    for word in ["Orders", "1041,", "1042", "and", "1044", "are", "**late**."]:
        yield f"{word} "
        await asyncio.sleep(0.05)


model = FunctionModel(stream_function=answer)

agent = Agent(model, instructions="You help the staff of a shop with its orders.")


async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

The route is at `/`, so the interface opens `http://127.0.0.1:8000/`. An existing FastAPI or Starlette application gets the same route beside its others.

## Shared State

The interface draws a card from the state, and the card changes when the state does. The state is a Pydantic model that the agent has as `StateDeps`:

```python
# examples/shop_assistant/agent.py
class Order(BaseModel):
    """One order of the shop."""

    id: int
    customer: str
    item: str
    days_late: int
    status: str


class ShopState(BaseModel):
    """The orders on the screen. Every change of it is sent to the interface."""

    orders: list[Order] = []
```

A tool changes the state and returns a `ToolReturn` whose metadata holds a snapshot. The adapter sends the snapshot to the interface:

```python
# examples/shop_assistant/agent.py
@agent.tool
def list_orders(
    ctx: RunContext[StateDeps[ShopState]], status: str | None = None
) -> ToolReturn[list[Order]]:
    """List the orders, all of them or those with one status: late, packed, delivered or cancelled."""
    orders = [o for o in ORDERS.values() if status in (None, o.status)]
    ctx.deps.state.orders = orders
    return ToolReturn(orders, metadata=[_snapshot(ctx)])
```

```python
# examples/shop_assistant/agent.py
def _snapshot(ctx: RunContext[StateDeps[ShopState]]) -> StateSnapshotEvent:
    """The event that sends the whole state to the interface."""
    return StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())
```

The names come from `from ag_ui.core import StateSnapshotEvent`, `from pydantic_ai import RunContext, ToolReturn` and `from pydantic_ai.ui import StateDeps`. The card for it is registered with `@cards.state("/orders")`.

## Approvals

The agent needs `DeferredToolRequests` in its `output_type`, so that a run can end with a question:

```python
# examples/shop_assistant/agent.py
agent = Agent(
    example_model(answer),
    name="shop_assistant",
    deps_type=StateDeps[ShopState],
    # DeferredToolRequests lets a run end with a question for the user
    output_type=[str, DeferredToolRequests],
    instructions=(
        "You help the staff of a shop with its orders. "
        "The interface shows the orders as a table, so do not repeat them. "
        "Only a delivered order can be returned. Ask for the reason and the day of the "
        "pick-up, with the tool return_form if you have it."
    ),
)
```

`example_model(answer)` stands for the user's model. The tool that waits has `requires_approval=True`:

```python
# examples/shop_assistant/agent.py
@agent.tool(requires_approval=True)
def cancel_order(
    ctx: RunContext[StateDeps[ShopState]], order_id: int
) -> ToolReturn[str]:
    """Cancel one order. A person approves each call before it runs."""
    if order_id not in ORDERS:
        raise ModelRetry(f"There is no order {order_id}.")
    cancelled = ORDERS[order_id].model_copy(update={"status": "cancelled"})
    ORDERS[order_id] = cancelled
    HISTORY[order_id].append(Event(time="Today", title="Cancelled"))
    state = ctx.deps.state
    state.orders = [cancelled if o.id == order_id else o for o in state.orders]
    return ToolReturn(f"Order {order_id} is cancelled.", metadata=[_snapshot(ctx)])
```

The endpoint keeps the conversation on its side, with `from pydantic_ai.conversation_store import InMemoryConversationStore`:

```python
# examples/shop_assistant/agent.py
# Keeps the messages of each thread on this side. A resumed run then continues from the
# call that the agent really made, and not from what a client sends back.
conversations = InMemoryConversationStore()


async def run(request: Request) -> Response:
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(
        request,
        agent=agent,
        deps=StateDeps(ShopState()),
        conversation_store=conversations,
    )


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

After Deny, the tool does not run, and the model learns that the call was denied.

## Tools of an MCP Server

`MCPToolset` starts a server as a process on the first call. `.filtered()` leaves tools out, and `.approval_required()` asks the user before those that change something:

```python
# examples/local_services_agent/agent.py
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
```

The agent takes the result as `toolsets=[with_approval(odctl)]`, with `DeferredToolRequests` in its `output_type` and a conversation store in its endpoint, as above. `report_start` tells the chat how far a start has come. Leave `process_tool_call` out when no call needs that.

## Results of MCP Tools as State

A `process_tool_call` function sees each result. This one adds the results to the state, so the cards change as the calls end:

```python
# examples/simulation_agent/agent.py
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

## Several Agents

A tool of the coordinator runs the other agent, with the same `deps` and `usage`. `Shared` is the `StateDeps` of all agents. This function does it, and shows the work of the other agent under its name:

```python
# examples/shop_operations/agent.py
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

The tool calls it:

```python
# examples/shop_operations/agent.py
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

An approval sits on a tool of the coordinator, and not on a tool of the other agent. The tool then calls the MCP server with exactly what the user approved:

```python
# examples/shop_operations/agent.py
@agent.tool_plain(requires_approval=True)
async def start_services(profiles: list[str]) -> str:
    """Start profiles of odctl, such as kafka-lite. A person approves each call."""
    return str(await odctl.direct_call_tool("up", {"profiles": profiles}))
```
