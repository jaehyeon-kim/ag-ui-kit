# Shared State

The **shared state** is a JSON value that the agent and the chat both hold and change. A card function for a path of the state draws one card, which changes in place whenever the agent changes the state. The card of a [tool result](../results-and-interfaces/cards-and-widgets.md) is made new for each call instead. This guide sends state from the agent, draws it, and changes it from the interface.

---

## Send State from the Agent

An agent sends its state with two events of AG-UI:

| Event | What it holds | Step of a `ScriptedAgent` |
|---|---|---|
| `STATE_SNAPSHOT` | the whole state | `set_state(state)` |
| `STATE_DELTA` | the changes, as a [JSON Patch](https://jsonpatch.com/) | `patch_state(operations)` |

In Pydantic AI, the state is a model that the agent holds as `StateDeps`:

```python title="docker/shop_agent.py:state"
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

A tool changes the state and returns a `ToolReturn`, whose `metadata` holds the event for the chat:

```python title="docker/shop_agent.py:list-orders" hl_lines="7 8"
@agent.tool
def list_orders(
    ctx: RunContext[StateDeps[ShopState]], status: str | None = None
) -> ToolReturn[list[Order]]:
    """List all orders, or those with one status: late, packed or cancelled."""
    orders = [o for o in ORDERS.values() if status in (None, o.status)]
    ctx.deps.state.orders = orders
    return ToolReturn(orders, metadata=[snapshot(ctx)])
```

```python title="docker/shop_agent.py:snapshot"
def snapshot(ctx: RunContext[StateDeps[ShopState]]) -> StateSnapshotEvent:
    """Return the event that sends the whole state to the interface."""
    return StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())
```

[Connect an Agent](connect-an-agent.md#features-to-switch-on) names the state of the other frameworks. The scripted agent of this guide sends the whole state in its first run, and one change in its second:

```python title="docs/snippets/shared-state/example.py:script"
cancelled = {"op": "replace", "path": "/orders/1/status", "value": "cancelled"}

agent = ScriptedAgent(
    [
        [set_state({"orders": ORDERS}), say("Two orders are late.")],
        [patch_state([cancelled]), say("Order 1042 is cancelled.")],
    ],
    repeat=True,
)
```

---

## Draw a Part of the State

`@cards.state` registers a card function for a part of the state, named by a JSON pointer such as `/orders`. An empty pointer is the whole state:

```python title="docs/snippets/shared-state/example.py:card" hl_lines="5"
cards = ComponentRegistry()
NAMES = {"id": "Order", "customer": "Customer", "status": "Status"}


@cards.state("/orders")
def orders(rows):
    """Draw the orders of the state, and draw them again when they change."""
    late = sum(row["status"] == "late" for row in rows)
    return Card(
        widgets=[
            Header(text="Orders", subtitle=f"{late} late"),
            Table.from_records(rows, columns=NAMES),
        ]
    )
```

- **First value:** the card appears when the path first has a value.
- **Change:** the function is called again when the value differs, and the card changes in its place. What the user typed into a box of the card stays, by the `id` of the box.
- **Removed path:** the card goes away.
- **Wrong pointer:** a pointer that does not start with a slash raises a `ValueError`.

The question "Which orders are late?" shows the card:

```text
┃ Which orders are late?

    Orders
    2 late

    Order   Customer     Status
    ───────────────────────────
    1041    Oskar Lind   late
    1042    Ana Souza    late

  Two orders are late.
```

After "Cancel order 1042", the same card has the new status, above the later messages:

```text
┃ Which orders are late?

    Orders
    1 late

    Order   Customer     Status
    ──────────────────────────────
    1041    Oskar Lind   late
    1042    Ana Souza    cancelled

  Two orders are late.

┃ Cancel order 1042

  Order 1042 is cancelled.
```

=== "Web"

    ![The user cancels order 1042, and its status in the table above changes from late to cancelled](../../assets/moving/shared-state-web.gif)

=== "Terminal"

    ![In a terminal, the user cancels order 1042, and its status in the table above changes from late to cancelled](../../assets/moving/shared-state-terminal.gif)

---

<a id="show-how-far-the-work-has-come"></a>

## Progress of a Run

An agent can change the state many times in one run, so a card can show each step of the work before the answer:

=== "Web"

    ![Three steps of the agent's work start and end one after the other, a bar above them grows, and then the answer arrives](../../assets/moving/shared-state-steps-web.gif)

=== "Terminal"

    ![In a terminal, three steps of the agent's work start and end one after the other, a bar above them grows, and then the answer arrives](../../assets/moving/shared-state-steps-terminal.gif)

This script sets three steps, then changes the status of one step at a time:

```python title="docs/snippets/shared-state/progress.py:script"
TITLES = ["Find the parcel", "Ask the carrier", "Book a new day"]


def change(number, status):
    """Send only the new status of one step."""
    path = f"/steps/{number}/status"
    return patch_state([{"op": "replace", "path": path, "value": status}])


agent = ScriptedAgent(
    [
        [
            set_state({"steps": [{"title": t, "status": "waiting"} for t in TITLES]}),
            *[
                change(number, status)
                for number in range(len(TITLES))
                for status in ("running", "done")
            ],
            say("Order 1042 arrives on Friday."),
        ]
    ],
    repeat=True,
    delay=0.5,
)
```

[`Progress`](../../components/widgets/data/progress.md) draws the bar, and [`Tasks`](../../components/widgets/data/tasks.md) the steps:

```python title="docs/snippets/shared-state/progress.py:card"
cards = ComponentRegistry()


@cards.state("/steps")
def steps(items):
    """Draw how far the work has come."""
    done = sum(item["status"] == "done" for item in items)
    tasks = [Task(title=item["title"], status=item["status"]) for item in items]
    bar = Progress(label="Late order 1042", value=done, max=len(items))
    return Card(widgets=[bar, Tasks(items=tasks)])
```

At the end, every step is done:

```text
┃ Send order 1042 again.

    Late order 1042                                              100 %
    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    3 of 3 done
    ✓ Find the parcel
    ✓ Ask the carrier
    ✓ Book a new day

  Order 1042 arrives on Friday.
```

The status of a `Task` is `waiting`, `running`, `done`, `failed` or `skipped`, and its `text` gives the reason. [Warehouse Operations](../../examples/warehouse-operations.md#progress-of-the-runs) shows the progress of simulations in this way, with an activity in place of the state.

---

<a id="offer-messages-that-fit-the-state"></a>

## Suggestions from the State

`suggestions` takes a list of messages, or a function of the session, sync or async, which returns the list. The chat calls the function at the start and after each run, so the messages can follow `session.state`:

```python title="docs/snippets/shared-state/example.py:suggestions"
def suggestions(session):
    """Offer what fits the state."""
    rows = (session.state or {}).get("orders")
    if not rows:
        return ["Which orders are late?"]
    newest = rows[-1]
    return [f"Cancel order {newest['id']}"] if newest["status"] == "late" else []
```

---

## Change the State from the Interface

The option `state` is the state that a new conversation starts with. The agent gets it with the first message:

```python title="docs/snippets/shared-state/example.py:options" hl_lines="5"
options = {
    "title": "Shop Assistant",
    "cards": cards,
    "suggestions": suggestions,
    "state": {"store": "Main Street"},
}
```

`await session.set_state(value)` replaces the whole state later, and draws its cards again. The agent gets the new state with the next run, because the call itself starts none. The functions in [`actions`](../results-and-interfaces/cards-and-widgets.md#button-clicks), commands and message actions have the session as an argument.

The state goes to the agent with each run, and the user of the chat can change it, so an agent has to check a value before it acts on it. With [`conversations`](../chat-features/conversations.md), the state is kept with the messages.

---

## Runnable Example

`docs/snippets/shared-state/example.py` holds the table of the orders, and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/shared-state/example.py web
uv run --all-extras python docs/snippets/shared-state/example.py terminal
```

`progress.py` in the same folder holds the steps, and takes the same two words.

---

## Full Files

??? example "shop_agent.py"

    ```python title="docker/shop_agent.py"
    """The Shop Assistant, the agent to try in the image: it lists orders and cancels one.

    `serve_shop.py` serves it. The guides on approvals and on the shared state show its parts.
    """

    import os

    from ag_ui.core import StateSnapshotEvent
    from pydantic import BaseModel
    from pydantic_ai import (
        Agent,
        DeferredToolRequests,
        RunContext,
        ToolReturn,
        UsageLimits,
    )
    from pydantic_ai.conversation_store import InMemoryConversationStore
    from pydantic_ai.exceptions import ModelRetry
    from pydantic_ai.ui import StateDeps
    from pydantic_ai.ui.ag_ui import AGUIAdapter
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import Response
    from starlette.routing import Route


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


    def start_orders() -> dict[int, Order]:
        """Return the orders of the shop at the start, by their numbers."""
        rows = [
            (1040, "Mina Park", "Linen shirt", 0, "packed"),
            (1041, "Oskar Lind", "Rain jacket", 3, "late"),
            (1042, "Ana Souza", "Wool scarf", 5, "late"),
            (1043, "Tom Okafor", "Canvas bag", 0, "packed"),
            (1044, "Lena Fischer", "Denim cap", 2, "late"),
        ]
        return {
            id_: Order(id=id_, customer=customer, item=item, days_late=days, status=status)
            for id_, customer, item, days, status in rows
        }


    # The orders start again with the container
    ORDERS = start_orders()

    agent = Agent(
        os.environ.get("LLM_MODEL") or "ollama:qwen3.5:4b",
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


    @agent.tool
    def list_orders(
        ctx: RunContext[StateDeps[ShopState]], status: str | None = None
    ) -> ToolReturn[list[Order]]:
        """List all orders, or those with one status: late, packed or cancelled."""
        orders = [o for o in ORDERS.values() if status in (None, o.status)]
        ctx.deps.state.orders = orders
        return ToolReturn(orders, metadata=[snapshot(ctx)])


    def snapshot(ctx: RunContext[StateDeps[ShopState]]) -> StateSnapshotEvent:
        """Return the event that sends the whole state to the interface."""
        return StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())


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

??? example "example.py"

    ```python title="docs/snippets/shared-state/example.py"
    """A table that follows the agent's state. Run it with `web` or `terminal`."""

    import sys

    from ag_ui_kit import Card, ComponentRegistry, Header, ScriptedAgent, Table
    from ag_ui_kit.client.scripted import patch_state, say, set_state

    ORDERS = [
        {"id": 1041, "customer": "Oskar Lind", "status": "late"},
        {"id": 1042, "customer": "Ana Souza", "status": "late"},
    ]

    cancelled = {"op": "replace", "path": "/orders/1/status", "value": "cancelled"}

    agent = ScriptedAgent(
        [
            [set_state({"orders": ORDERS}), say("Two orders are late.")],
            [patch_state([cancelled]), say("Order 1042 is cancelled.")],
        ],
        repeat=True,
    )

    cards = ComponentRegistry()
    NAMES = {"id": "Order", "customer": "Customer", "status": "Status"}


    @cards.state("/orders")
    def orders(rows):
        """Draw the orders of the state, and draw them again when they change."""
        late = sum(row["status"] == "late" for row in rows)
        return Card(
            widgets=[
                Header(text="Orders", subtitle=f"{late} late"),
                Table.from_records(rows, columns=NAMES),
            ]
        )


    def suggestions(session):
        """Offer what fits the state."""
        rows = (session.state or {}).get("orders")
        if not rows:
            return ["Which orders are late?"]
        newest = rows[-1]
        return [f"Cancel order {newest['id']}"] if newest["status"] == "late" else []


    options = {
        "title": "Shop Assistant",
        "cards": cards,
        "suggestions": suggestions,
        "state": {"store": "Main Street"},
    }

    if __name__ == "__main__":
        if sys.argv[1] == "web":
            from ag_ui_kit import web

            web.run(agent, **options)
        else:
            from ag_ui_kit import terminal

            terminal.run(agent, **options)
    ```

??? example "progress.py"

    ```python title="docs/snippets/shared-state/progress.py"
    """Steps that change while the agent works. Run it with `web` or `terminal`."""

    import sys

    from ag_ui_kit import Card, ComponentRegistry, Progress, ScriptedAgent, Task, Tasks
    from ag_ui_kit.client.scripted import patch_state, say, set_state

    TITLES = ["Find the parcel", "Ask the carrier", "Book a new day"]


    def change(number, status):
        """Send only the new status of one step."""
        path = f"/steps/{number}/status"
        return patch_state([{"op": "replace", "path": path, "value": status}])


    agent = ScriptedAgent(
        [
            [
                set_state({"steps": [{"title": t, "status": "waiting"} for t in TITLES]}),
                *[
                    change(number, status)
                    for number in range(len(TITLES))
                    for status in ("running", "done")
                ],
                say("Order 1042 arrives on Friday."),
            ]
        ],
        repeat=True,
        delay=0.5,
    )

    cards = ComponentRegistry()


    @cards.state("/steps")
    def steps(items):
        """Draw how far the work has come."""
        done = sum(item["status"] == "done" for item in items)
        tasks = [Task(title=item["title"], status=item["status"]) for item in items]
        bar = Progress(label="Late order 1042", value=done, max=len(items))
        return Card(widgets=[bar, Tasks(items=tasks)])


    options = {
        "title": "Shop Assistant",
        "cards": cards,
        "suggestions": ["Send order 1042 again."],
    }

    if __name__ == "__main__":
        if sys.argv[1] == "web":
            from ag_ui_kit import web

            web.run(agent, **options)
        else:
            from ag_ui_kit import terminal

            terminal.run(agent, **options)
    ```
