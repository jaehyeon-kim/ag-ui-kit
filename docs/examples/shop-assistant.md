# Shop Assistant

An agent that lists the orders of a shop and cancels one after a person approves it. Its tools are Python functions, so nothing else must run. It is the running example of the [guides](../guides/index.md).

The user types "Which orders are late? Cancel order 1042.":

=== "Web"

    ![The Shop Assistant in a web page: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](../assets/moving/shop-assistant-web.gif)

=== "Terminal"

    ![The Shop Assistant in a terminal: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](../assets/moving/shop-assistant-terminal.gif)

## State

The agent and the chat share the orders on the screen:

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

`list_orders` puts the orders into the state and sends it to the chat with its result:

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

One function draws the table, in the browser and in the terminal:

```python title="examples/shop_assistant/cards.py:orders"
@cards.state("/orders")
def orders(rows: list[dict[str, Any]]) -> Card:
    """
    Show the orders of the agent's state as a table.

    Args:
        rows (list[dict[str, Any]]): The orders.

    Returns:
        Card: A header and the table.
    """
    late = sum(row["status"] == "late" for row in rows)
    columns = {
        "id": "Order",
        "customer": "Customer",
        "item": "Item",
        "days_late": "Days late",
        "status": "Status",
    }
    return Card(
        widgets=[
            Header(text="Orders", subtitle=f"{late} late"),
            Table.from_records(
                rows,
                columns=columns,
                badges={"late": "warning", "cancelled": "muted"},
            ),
        ]
    )
```

## Approval

`cancel_order` waits for a person. When it runs, it changes the state, so the table shows the order as cancelled:

```python title="examples/shop_assistant/agent.py:cancel-order"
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
    return ToolReturn(f"Order {order_id} is cancelled.", metadata=[_snapshot(ctx)])
```

The agent lists `DeferredToolRequests` as an output, because a run can now end with a question:

```python title="examples/shop_assistant/agent.py:agent"
agent = Agent(
    example_model(answer),
    name="shop_assistant",
    deps_type=StateDeps[ShopState],
    # DeferredToolRequests lets a run end with a question for the user
    output_type=[str, DeferredToolRequests],
    instructions=(
        "You help the staff of a shop with its orders. "
        "The interface shows the orders as a table, so do not repeat them."
    ),
)
```

The card says which order it is about. ag-ui-kit adds Approve and Deny:

```python title="examples/shop_assistant/cards.py:approval"
@cards.approval("cancel_order")
def cancel_order(arguments: dict[str, Any]) -> Card:
    """
    Ask before an order is cancelled. ag-ui-kit adds the buttons Approve and Deny.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The order that would be cancelled.
    """
    return Card(
        widgets=[
            Header(text="Cancel this order?"),
            Fields.from_mapping(arguments, labels={"order_id": "Order"}),
        ]
    )
```

## Keep the Conversations

In the browser, the chat keeps its conversations in the file `shop_assistant.db` and lists them beside the chat, as [Conversations](../guides/conversations.md) shows:

```python title="examples/shop_assistant/web.py:run" hl_lines="6"
if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        "http://127.0.0.1:8000",
        title="Shop Assistant",
        cards=cards,
        conversations=ConversationStore("shop_assistant.db"),
        suggestions=["Which orders are late? Cancel order 1042."],
    )
```

The agent keeps a copy of its own. An answer to a question comes in a new run, and `conversation_store` keeps the messages of each thread on the agent's side, so the new run continues from the call that the agent really made:

```python title="examples/shop_assistant/agent.py:endpoint"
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

`InMemoryConversationStore` forgets the conversations when the process ends.

## Runnable Example

The folder [`examples/shop_assistant`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/shop_assistant) holds the complete example. Start the agent, then open the chat in a second terminal:

```bash
uv run --all-extras python -m examples.shop_assistant.agent
```

```bash
uv run --all-extras python -m examples.shop_assistant.web
# or
uv run --all-extras python -m examples.shop_assistant.terminal
```

After Approve, the conversation ends with these lines:

```text
┃ Which orders are late? Cancel order 1042.

✓ List orders ▸

    Orders
    2 late

    Order   Customer       Item          Days late   Status
    ──────────────────────────────────────────────────────────
    1041    Oskar Lind     Rain jacket           3   late
    1042    Ana Souza      Wool scarf            5   cancelled
    1044    Lena Fischer   Denim cap             2   late

✓ Cancel order ▸

  ┃
  ┃  Cancel this order?
  ┃
  ┃  Order   1042
  ┃
  ┃  Approved
  ┃

  Order 1042 is cancelled.
```
