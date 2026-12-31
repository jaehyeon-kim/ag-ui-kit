# Pydantic AI

An AG-UI endpoint for a Pydantic AI agent, and the parts of the agent that an interface depends on. The code comes from the examples of ag-ui-kit, and the comment above each block names its file.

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
# docker/shop_agent.py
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
# docker/shop_agent.py
@agent.tool
def list_orders(
    ctx: RunContext[StateDeps[ShopState]], status: str | None = None
) -> ToolReturn[list[Order]]:
    """List all orders, or those with one status: late, packed or cancelled."""
    orders = [o for o in ORDERS.values() if status in (None, o.status)]
    ctx.deps.state.orders = orders
    return ToolReturn(orders, metadata=[snapshot(ctx)])
```

```python
# docker/shop_agent.py
def snapshot(ctx: RunContext[StateDeps[ShopState]]) -> StateSnapshotEvent:
    """Return the event that sends the whole state to the interface."""
    return StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())
```

The names come from `from ag_ui.core import StateSnapshotEvent`, `from pydantic_ai import RunContext, ToolReturn` and `from pydantic_ai.ui import StateDeps`. The card for it is registered with `@cards.state("/orders")`.

## Approvals

The agent needs `DeferredToolRequests` in its `output_type`, so that a run can end with a question:

```python
# docker/shop_agent.py
agent = Agent(
    os.environ.get("LLM_MODEL"),
    name="shop_assistant",
    deps_type=StateDeps[ShopState],
    # DeferredToolRequests lets a run end with a question for the user
    output_type=[str, DeferredToolRequests],
    instructions=(
        "You help the staff of a shop with its orders. "
        "The interface shows the orders as a table, so answer in one short sentence and "
        "do not repeat them. "
        "To cancel an order, call cancel_order at once: the interface asks for the "
        "approval, so never ask for it yourself."
    ),
    # The model is looked up when the first message arrives
    defer_model_check=True,
)
```

The first argument is the user's model from the variable `LLM_MODEL`, as a name with its provider, such as `anthropic:claude-sonnet-5-6`. A model of Ollama also needs the variable `OLLAMA_BASE_URL`. The tool that waits has `requires_approval=True`:

```python
# docker/shop_agent.py
@agent.tool(requires_approval=True)
def cancel_order(
    ctx: RunContext[StateDeps[ShopState]], order_id: int
) -> ToolReturn[str]:
    """Cancel one order. A person approves each call before it runs."""
    if order_id not in ORDERS:
        raise ModelRetry(f"There is no order {order_id}.")
    cancelled = ORDERS[order_id].model_copy(update={"status": "cancelled"})
    ORDERS[order_id] = cancelled
    state = ctx.deps.state
    state.orders = [cancelled if o.id == order_id else o for o in state.orders]
    return ToolReturn(f"Order {order_id} is cancelled.", metadata=[snapshot(ctx)])
```

The endpoint keeps the conversation on its side, with `from pydantic_ai.conversation_store import InMemoryConversationStore`. With a store, the request limit of a run counts the whole conversation, so set one above the default of 50:

```python
# docker/shop_agent.py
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
        # The store counts the requests of the whole conversation, and the default
        # limit of 50 would end a long one
        usage_limits=UsageLimits(request_limit=1000),
    )


app = Starlette(routes=[Route("/", run, methods=["POST"])])
```

After Deny, the tool does not run, and the model learns that the call was denied.

## Tools of an MCP Server

`MCPToolset`, from `pydantic_ai.mcp`, takes the address of a server, a transport that starts one as a process, or a server object of the MCP SDK. `.filtered()` leaves tools out, and `.approval_required()` asks the user before those that change something:

```python
# docs/snippets/approvals/mcp_tools.py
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
```

The `FunctionModel` stands for the user's model. The endpoint needs a conversation store, as above. Leave `process_tool_call` out when the interface shows no state.

## Results of MCP Tools as State

A `process_tool_call` function sees each result. This one puts the results into the state, so the cards change as the calls end:

```python
# docs/snippets/approvals/mcp_tools.py
class Shop(BaseModel):
    """What the interface shows."""

    stock: dict[str, int] = {}


async def record(ctx, call_tool, name, args):
    """Call a tool of the server, and send its result to the interface as state."""
    result = await call_tool(name, args)
    ctx.deps.state.stock = result
    changed = StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())
    return ToolReturn(result, metadata=[changed])
```

## Several Agents

A tool of the coordinator runs the other agent, with the same `deps` and `usage`. `Shared` is the `StateDeps` of all agents. This function does it, and shows the work of the other agent under its name:

```python
# examples/warehouse_operations/agent.py
@dataclass(kw_only=True)
class Shown(CustomEvent):
    """An event of AG-UI, which the adapter sends as it is."""

    event: BaseEvent

    def to_payload(self) -> BaseEvent:
        """
        Return what the chat receives.

        Returns:
            BaseEvent: The event.
        """
        return self.event


async def until_result(
    events: AsyncIterator[Any], results: list[str]
) -> AsyncIterator[Any]:
    """
    End the work of an agent at the first result of a tool. A small model may
    otherwise call its tool again and again.

    Args:
        events (AsyncIterator[Any]): The events of the agent.
        results (list[str]): Gets the result, with its exact figures.

    Yields:
        Any: The events up to the result.
    """
    async for event in events:
        yield event
        is_result = isinstance(event, FunctionToolResultEvent)
        if is_result and event.part.outcome == "success":
            results.append(str(event.part.content))
            return


async def attempt(
    ctx: RunContext[Shared], helper: Agent[Shared, str], question: str
) -> list[str]:
    """
    Let another agent work once, and send its events to the chat.

    Args:
        ctx (RunContext[Shared]): The run of the coordinator.
        helper (Agent[Shared, str]): The other agent.
        question (str): What the coordinator asks it.

    Returns:
        list[str]: The result of its tool, or nothing. Its own words are no result,
            because a small model invents figures.
    """
    results: list[str] = []
    limits = UsageLimits(request_limit=MOST_REQUESTS)
    async with helper.run_stream_events(
        question, deps=ctx.deps, usage_limits=limits
    ) as work:
        shown = until_result(work, results)
        async for event in AGUIEventStream().transform_stream(shown):
            if isinstance(event, RunErrorEvent):
                print(f"The simulation agent failed: {event.message}")
            elif not isinstance(event, LEFT_OUT):
                owned = event.model_copy(update={"subagent_run_id": ctx.tool_call_id})
                await ctx.emit(Shown(event=owned))
    return results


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
        str: The result of its tool, or a sentence that there is none.
    """
    answered = ctx.deps.answered
    if question in answered or len(answered) >= MOST_RESULTS:
        return "You have the results already. Answer the user now, and call no tool."
    own_id = str(ctx.tool_call_id)
    start = SubagentStartedEvent(subagent_run_id=own_id, name="Simulation agent")
    await ctx.emit(Shown(event=start))
    before = ctx.deps.state.questions
    for _ in range(ATTEMPTS):
        if results := await attempt(ctx, helper, question):
            await ctx.emit(Shown(event=SubagentFinishedEvent(subagent_run_id=own_id)))
            # A refusal and an error change no view, and may be asked again
            if ctx.deps.state.questions > before:
                answered.add(question)
            return results[0]
    failed = SubagentErrorEvent(subagent_run_id=own_id, message=NO_RESULT)
    await ctx.emit(Shown(event=failed))
    return f"{NO_RESULT} Tell the user this, and name no figures."
```

The tools of the coordinator call it:

```python
# examples/warehouse_operations/agent.py
def last_questions(messages: list[ModelMessage]) -> list[ModelMessage]:
    """
    Keep the last two questions. "And a fourth?" needs the one before, and a small
    model mixes the numbers of older ones into its answer.

    Args:
        messages (list[ModelMessage]): The conversation.

    Returns:
        list[ModelMessage]: The messages for the model.
    """
    asked = [
        number
        for number, message in enumerate(messages)
        if any(isinstance(part, UserPromptPart) for part in message.parts)
    ]
    return messages[asked[-2:][0] :]


agent = Agent(
    language_model(),
    name="warehouse_operations",
    deps_type=Shared,
    capabilities=[ProcessHistory(last_questions)],
    instructions=(
        "You help the manager of a warehouse, where orders are picked, packed and "
        "loaded. You know nothing about its days yourself, so start with a tool:\n"
        "- try_numbers: the question names a number of packers or of orders, or asks "
        "whether one more or one fewer helps, or somebody is ill\n"
        "- look_at_today: every other question, such as when it is busiest, where the "
        "time goes, or how the simulation works\n"
        "- experiment_form: the user wants to choose the numbers in a form\n"
        "Examples:\n"
        "- And a fourth? 4 packers\n"
        "- One packer is ill. 1 packer\n"
        "- Can 3 packers handle 45 orders? 3 packers, 45 orders an hour\n"
        "- Is 5 or 6 better? Call try_numbers twice, for 5 packers and for 6\n"
        f"Leave out what the question does not name. It is then as today: {PACKERS} "
        f"packers and {ORDERS} orders an hour.\n"
        "After the result, call no other tool. The interface shows the charts, so answer "
        "in one or two short sentences, with the numbers you got."
    ),
)


# One after the other, so that the second day finds today's day of the first
@agent.tool(sequential=True)
async def try_numbers(
    ctx: RunContext[Shared], packers: int = PACKERS, orders_per_hour: int = ORDERS
) -> str:
    """
    Let the simulation agent simulate a day with other numbers than today's.

    Args:
        ctx (RunContext[Shared]): The run of the coordinator.
        packers (int): All packers of the day.
        orders_per_hour (int): Only when the question names a number of orders.
    """
    question = question_of(packers, orders_per_hour)
    return await delegate(ctx, simulation_agent, question)


@agent.tool(sequential=True)
async def look_at_today(
    ctx: RunContext[Shared], topic: Literal["busy_hours", "order_time", "show_model"]
) -> str:
    """
    Let the simulation agent look at a day as it is today.

    Args:
        ctx (RunContext[Shared]): The run of the coordinator.
        topic (Literal["busy_hours", "order_time", "show_model"]): busy_hours for when it
            is busiest, order_time for where the time goes, show_model only for how the
            simulation works.
    """
    return await delegate(ctx, simulation_agent, f"{topic}: look at today")


@agent.output_validator
def with_a_result(ctx: RunContext[Shared], answer: str) -> str:
    """Refuse figures that no tool gave, because a small model invents them."""
    for message in reversed(ctx.messages):
        if any(isinstance(part, ToolReturnPart) for part in message.parts):
            return answer
        if any(isinstance(part, UserPromptPart) for part in message.parts):
            break
    if FIGURE.search(answer):
        raise ModelRetry("You have no result yet. Call a tool, and answer after it.")
    return answer


@agent.tool_plain
def experiment_form() -> str:
    """Show a form in which the user chooses the packers and the orders an hour."""
    return (
        "The form is on the screen, and the user fills it in. Call no other tool. Say in "
        "one sentence that it is ready."
    )
```

`language_model()` and the numbers belong to that example. A coordinator needs only the user's model, `deps_type` and instructions that say when to call each tool.

An approval sits on a tool of the coordinator, and not on a tool of the other agent, because `delegate` runs the other agent to its end.
