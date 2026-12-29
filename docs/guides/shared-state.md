# Shared State

In [Cards and Widgets](cards-and-widgets.md), each call of a tool adds a new table to the chat. When an order is cancelled, the old table is wrong. This guide draws the orders from the agent's state, so one table stays right.

## Send State from the Agent

The Shop Assistant keeps the orders on the screen in its state:

```python title="examples/shop_assistant/agent.py:state"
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

A tool changes the state, then returns its result with an event that sends the whole state to the interface:

```python title="examples/shop_assistant/agent.py:list-orders"
@agent.tool
def list_orders(
    ctx: RunContext[StateDeps[ShopState]], status: str | None = None
) -> ToolReturn[list[Order]]:
    """List the orders, all of them or those with one status: late, packed or cancelled."""
    orders = [o for o in ORDERS.values() if status in (None, o.status)]
    ctx.deps.state.orders = orders
    return ToolReturn(orders, metadata=[_snapshot(ctx)])
```

```python title="examples/shop_assistant/agent.py:snapshot"
def _snapshot(ctx: RunContext[StateDeps[ShopState]]) -> StateSnapshotEvent:
    """The event that sends the whole state to the interface."""
    return StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())
```

The guide's example plays the same agent with a script. Its second run sends only the change, as a JSON Patch:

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

## Draw a Part of the State

Register a function for a path in the state, written as a JSON pointer:

```python title="docs/snippets/shared-state/example.py:card"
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

The card appears when the path first has a value, and goes away when the agent removes the path from the state. The question "Which orders are late?" shows it:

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

After "Cancel order 1042", the same table changes in its place, above the later messages:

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

    ![The user cancels order 1042, and its status in the table above changes from late to cancelled](../assets/moving/shared-state-web.gif)

=== "Terminal"

    ![In a terminal, the user cancels order 1042, and its status in the table above changes from late to cancelled](../assets/moving/shared-state-terminal.gif)

## Offer Messages That Fit the State

`suggestions` can be a function of the session, which runs after each run of the agent:

```python title="docs/snippets/shared-state/example.py:suggestions"
def suggestions(session):
    """Offer what fits the state."""
    rows = (session.state or {}).get("orders")
    if not rows:
        return ["Which orders are late?"]
    newest = rows[-1]
    return [f"Cancel order {newest['id']}"] if newest["status"] == "late" else []
```

## Change the State from the Interface

`state` is what the chat starts with. The agent receives it with the first message:

```python title="docs/snippets/shared-state/example.py:options"
options = {
    "title": "Shop Assistant",
    "cards": cards,
    "suggestions": suggestions,
    "state": {"store": "Main Street"},
}
```

Later, `session.set_state(value)` replaces the state, and the agent receives it with the next message. A function in [`actions`](cards-and-widgets.md#what-a-button-does) has the session as its second argument.

## Runnable Example

[`docs/snippets/shared-state/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/shared-state/example.py) holds the whole guide in one file. Give it the channel to open:

```bash
uv run --all-extras python docs/snippets/shared-state/example.py web
uv run --all-extras python docs/snippets/shared-state/example.py terminal
```

Press the suggestion that the chat offers, twice, to see the two tables above.
