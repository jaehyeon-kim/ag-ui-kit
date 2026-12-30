# Shop Assistant

The Shop Assistant is an agent that lists the orders of a shop, cancels one after an approval, and books a return with a form. Its tools are Python functions, so it needs no other program. It shows:

- [shared state](#state) that a table follows
- [an approval](#approval) with a card
- [a timeline with a photo](#order-with-a-photo)
- [a form](#form-for-a-return) that a front-end tool opens
- [conversations](#keep-the-conversations) that the chat and the agent keep

=== "Web"

    ![The Shop Assistant in a web page: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](../assets/moving/shop-assistant-web.gif)

=== "Terminal"

    ![The Shop Assistant in a terminal: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](../assets/moving/shop-assistant-terminal.gif)

---

## State

The [shared state](../guides/shared-state.md) of the agent and the chat holds the orders on the screen:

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

`list_orders` puts the orders into the state, and sends the state to the chat with its result:

```python title="examples/shop_assistant/agent.py:list-orders"
@agent.tool
def list_orders(
    ctx: RunContext[StateDeps[ShopState]], status: str | None = None
) -> ToolReturn[list[Order]]:
    """List the orders, all of them or those with one status: late, packed, delivered or cancelled."""
    orders = [o for o in ORDERS.values() if status in (None, o.status)]
    ctx.deps.state.orders = orders
    return ToolReturn(orders, metadata=[_snapshot(ctx)])
```

```python title="examples/shop_assistant/agent.py:snapshot"
def _snapshot(ctx: RunContext[StateDeps[ShopState]]) -> StateSnapshotEvent:
    """The event that sends the whole state to the interface."""
    return StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())
```

A card function for `/orders` draws the table, in the browser and in the terminal:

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

---

## Approval

`cancel_order` has `requires_approval=True`, so it runs only after an [approval](../guides/approvals.md). It changes the state, and the table then shows the order as cancelled:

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
    HISTORY[order_id].append(Event(time="Today", title="Cancelled"))
    state = ctx.deps.state
    state.orders = [cancelled if o.id == order_id else o for o in state.orders]
    return ToolReturn(f"Order {order_id} is cancelled.", metadata=[_snapshot(ctx)])
```

The agent lists `DeferredToolRequests` as an output, because a run can end with a question:

```python title="examples/shop_assistant/agent.py:agent"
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

The card function of the approval names the order. ag-ui-kit adds the buttons Approve and Deny:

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

---

## Order with a Photo

"Return order 1039." opens a form. After it is sent, a card shows the history of the order with a photo:

=== "Web"

    ![The Shop Assistant in a web page: the user fills in a form for the return of order 1039, and a card shows the photo of the damaged parcel beside a timeline that ends with the booked return](../assets/moving/shop-return-web.gif)

=== "Terminal"

    ![The Shop Assistant in a terminal: the user fills in a form for the return of order 1039, and a card shows a timeline that ends with the booked return](../assets/moving/shop-return-terminal.gif)

`get_order` returns an order with its history:

```python title="examples/shop_assistant/agent.py:details"
class Event(BaseModel):
    """One thing that happened to an order."""

    time: str
    title: str
    text: str | None = None
    is_problem: bool = False


class OrderDetails(Order):
    """An order with everything that happened to it."""

    history: list[Event]
```

```python title="examples/shop_assistant/agent.py:get-order"
@agent.tool_plain
def get_order(order_id: int) -> OrderDetails:
    """Read one order, with what happened to it."""
    if order_id not in ORDERS:
        raise ModelRetry(f"There is no order {order_id}.")
    return _details(order_id)


def _details(order_id: int) -> OrderDetails:
    """Join an order with its history."""
    order = ORDERS[order_id]
    return OrderDetails(**order.model_dump(), history=HISTORY[order_id])
```

The card draws the history as a [`Timeline`](../widgets/data/timeline.md), and the photo as an [`Image`](../widgets/media/image.md). "Show order 1039." opens the same card, with a button that starts the return:

```python title="examples/shop_assistant/cards.py:order"
PHOTOS = Path(__file__).parent / "photos"


@cards.tool("return_order")
@cards.tool("get_order")
def order(details: dict[str, Any] | str) -> Card | None:
    """
    Show what happened to an order, with the photo of the customer if there is one.

    Args:
        details (dict[str, Any] | str): The order with its history, or why there is none.

    Returns:
        Card | None: A timeline, a photo, and a button to return a delivered order.
    """
    if isinstance(details, str):
        return None
    number, status = details["id"], details["status"]
    events = [
        TimelineEvent(
            time=event["time"],
            title=event["title"],
            text=event["text"],
            style="warning" if event["is_problem"] else "normal",
        )
        for event in details["history"]
    ]
    columns: list[list[Any]] = [[Timeline(events=events)]]
    photo = PHOTOS / f"{number}.png"
    if photo.exists():
        columns.append([_photo(photo)])
    widgets: list[Any] = [
        Header(
            text=f"Order {number}",
            subtitle=f"{details['item']} for {details['customer']}, {status}",
        ),
        Columns(columns=columns),
    ]
    if status == "delivered":
        value = f"Return order {number}."
        widgets.append(Button(id="return", label="Return this order", value=value))
    return Card(widgets=widgets)


def _photo(file: Path) -> Image:
    """Put a picture of this computer into the card itself."""
    data = base64.b64encode(file.read_bytes()).decode()
    return Image(
        url=f"data:image/png;base64,{data}",
        alt="A parcel with a hole in one corner",
        caption="Photo of the customer",
    )
```

The photo is a file beside `cards.py`, so its bytes go into the address of the picture. A photo on a web server needs only its `https` address.

---

## Form for a Return

`return_form` is a [front-end tool](../guides/front-end-tools.md) that the agent calls. The card of its result is the form:

```python title="examples/shop_assistant/cards.py:form"
@frontend_tool
def return_form(order_id: int) -> dict[str, int]:
    """Show the user a form for the return of an order. The next message has the answers."""
    return {"order_id": order_id}


@cards.tool("return_form")
def form(result: dict[str, int]) -> Card:
    """
    Ask for what the carrier needs. Send checks the boxes, and Cancel does not.

    Args:
        result (dict[str, int]): The result of `return_form`.

    Returns:
        Card: The boxes and the two buttons.
    """
    number = result["order_id"]
    tomorrow = str(date.today() + timedelta(days=1))
    reasons = ["Damaged", "Wrong item", "Not needed"]
    return Card(
        widgets=[
            Header(text=f"Return order {number}"),
            Select(
                id="reason",
                label="Reason",
                options=[Option(label=reason, value=reason) for reason in reasons],
                look="list",
                required=True,
            ),
            DateInput(
                id="day",
                label="Day of the pick-up",
                value=tomorrow,
                min=tomorrow,
                required=True,
            ),
            Input(id="note", label="What happened?", placeholder="The lid is broken"),
            Actions(
                items=[
                    Button(
                        id="send-return",
                        label="Book the return",
                        style="primary",
                        value=number,
                    ),
                    Button(
                        id="cancel-return",
                        label="Cancel",
                        value=f"Do not return order {number}.",
                        checks=False,
                    ),
                ]
            ),
        ]
    )
```

"Book the return" sends nothing while a box with `required=True` is empty. Cancel has `checks=False`, so it works with empty boxes.

A button whose id is in `actions` runs that function. This one writes the answers as a message of the user:

```python title="examples/shop_assistant/cards.py:send"
async def send_return(interaction: Interaction, session: ChatSession) -> None:
    """
    Send the answers of the form as a message of the user.

    Args:
        interaction (Interaction): The click, with the answers by the ids of the boxes.
        session (ChatSession): The chat.
    """
    answers = interaction.values
    text = (
        f"Return order {interaction.value}. Reason: {answers['reason']}. "
        f"Pick-up: {answers['day']}."
    )
    note = f" Note: {answers['note']}" if answers["note"] else ""
    await session.send(text + note)


tools = [return_form]
actions = {"send-return": send_return}
```

The agent then calls `return_order`, which checks the answers again, because a message can hold anything:

```python title="examples/shop_assistant/agent.py:return-order"
@agent.tool
def return_order(
    ctx: RunContext[StateDeps[ShopState]],
    order_id: int,
    reason: str,
    pick_up: date,
    note: str = "",
) -> ToolReturn[OrderDetails]:
    """Book the return of a delivered order. The carrier collects it on the day `pick_up`."""
    if order_id not in ORDERS:
        raise ModelRetry(f"There is no order {order_id}.")
    if ORDERS[order_id].status != "delivered":
        raise ModelRetry(f"Order {order_id} is not delivered, so nothing can return.")
    if pick_up <= date.today():
        raise ModelRetry("The carrier needs a day. Choose a later one than today.")
    returned = ORDERS[order_id].model_copy(update={"status": "return booked"})
    ORDERS[order_id] = returned
    why = f"{reason}: {note}" if note else reason
    booked = Event(time="Today", title=f"Return booked for {pick_up}", text=why)
    HISTORY[order_id].append(booked)
    state = ctx.deps.state
    state.orders = [returned if o.id == order_id else o for o in state.orders]
    # Without a list on the screen there is no table to change
    changes = [_snapshot(ctx)] if state.orders else []
    return ToolReturn(_details(order_id), metadata=changes)
```

---

## Keep the Conversations

Both channels keep the [conversations](../guides/conversations.md) in the file `shop_assistant.db`. This is the web page:

```python title="examples/shop_assistant/web.py:run" hl_lines="8"
if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        "http://127.0.0.1:8000",
        title="Shop Assistant",
        cards=cards,
        tools=tools,
        actions=actions,
        conversations=ConversationStore("shop_assistant.db"),
        suggestions=["Which orders are late? Cancel order 1042.", "Show order 1039."],
    )
```

The agent keeps a separate copy. The answer to an approval comes in a new run, and `conversation_store` holds the messages of each thread on the side of the agent. The new run then continues from the call that the agent made, and not from what a client sends back:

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

---

## Runnable Example

The folder [`examples/shop_assistant`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/shop_assistant) holds the example. Start the agent:

```bash
uv run --all-extras python -m examples.shop_assistant.agent
```

Then open one of the chats in a second terminal:

```bash
uv run --all-extras python -m examples.shop_assistant.web
uv run --all-extras python -m examples.shop_assistant.terminal
```

Send "Which orders are late? Cancel order 1042.". After Approve, the conversation in the terminal reads:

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
