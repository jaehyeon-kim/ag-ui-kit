# Shared State

The **shared state** is a JSON value that the agent and the chat both hold and change. A card function for a path of the state draws one card, which changes in place whenever the agent changes the state. The card of a [tool result](cards-and-widgets.md) is made new for each call instead. This guide sends state from the agent, draws it, and changes it from the interface.

---

## Send State from the Agent

An agent sends its state with two events of AG-UI:

| Event | What it holds | Step of a `ScriptedAgent` |
|---|---|---|
| `STATE_SNAPSHOT` | the whole state | `set_state(state)` |
| `STATE_DELTA` | the changes, as a [JSON Patch](https://jsonpatch.com/) | `patch_state(operations)` |

In Pydantic AI, the state is a model that the agent holds as `StateDeps`:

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

A tool changes the state and returns a `ToolReturn`, whose `metadata` holds the event for the chat:

```python title="examples/shop_assistant/agent.py:list-orders" hl_lines="7 8"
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

    ![The user cancels order 1042, and its status in the table above changes from late to cancelled](../assets/moving/shared-state-web.gif)

=== "Terminal"

    ![In a terminal, the user cancels order 1042, and its status in the table above changes from late to cancelled](../assets/moving/shared-state-terminal.gif)

---

<a id="show-how-far-the-work-has-come"></a>

## Progress of a Run

An agent can change the state many times in one run, so a card can show each step of the work before the answer:

=== "Web"

    ![Three steps of the agent's work start and end one after the other, a bar above them grows, and then the answer arrives](../assets/moving/shared-state-steps-web.gif)

=== "Terminal"

    ![In a terminal, three steps of the agent's work start and end one after the other, a bar above them grows, and then the answer arrives](../assets/moving/shared-state-steps-terminal.gif)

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

[`Progress`](../widgets/data/progress.md) draws the bar, and [`Tasks`](../widgets/data/tasks.md) the steps:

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

The status of a `Task` is `waiting`, `running`, `done`, `failed` or `skipped`, and its `text` gives the reason. The [Local Services Agent](../examples/local-services-agent.md#progress-of-a-start) shows the start of real services in this way, with an activity in place of the state.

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

`await session.set_state(value)` replaces the whole state later, and draws its cards again. The agent gets the new state with the next run, because the call itself starts none. The functions in [`actions`](cards-and-widgets.md#button-clicks), commands and message actions have the session as an argument.

The state goes to the agent with each run, and the user of the chat can change it, so an agent has to check a value before it acts on it. With [`conversations`](conversations.md), the state is kept with the messages.

---

## Runnable Example

[`docs/snippets/shared-state/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/shared-state/example.py) holds the table of the orders, and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/shared-state/example.py web
uv run --all-extras python docs/snippets/shared-state/example.py terminal
```

[`progress.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/shared-state/progress.py) in the same folder holds the steps, and takes the same two words.
