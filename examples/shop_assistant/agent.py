"""The Shop Assistant: lists the orders of a shop and cancels one after approval.

Run it with: uv run --all-extras python -m examples.shop_assistant.agent
"""

import uvicorn
from ag_ui.core import StateSnapshotEvent
from pydantic import BaseModel
from pydantic_ai import Agent, DeferredToolRequests, RunContext, ToolReturn
from pydantic_ai.conversation_store import InMemoryConversationStore
from pydantic_ai.exceptions import ModelRetry
from pydantic_ai.ui import StateDeps
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from examples.models import example_model
from examples.shop_assistant.scripted import answer


# --8<-- [start:state]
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


# --8<-- [end:state]


def _orders() -> dict[int, Order]:
    """The orders of the shop at the start."""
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


# A real shop would read a database here
ORDERS = _orders()

# --8<-- [start:agent]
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
# --8<-- [end:agent]


# --8<-- [start:list-orders]
@agent.tool
def list_orders(
    ctx: RunContext[StateDeps[ShopState]], status: str | None = None
) -> ToolReturn[list[Order]]:
    """List the orders, all of them or those with one status: late, packed or cancelled."""
    orders = [o for o in ORDERS.values() if status in (None, o.status)]
    ctx.deps.state.orders = orders
    return ToolReturn(orders, metadata=[_snapshot(ctx)])


# --8<-- [end:list-orders]


# --8<-- [start:snapshot]
def _snapshot(ctx: RunContext[StateDeps[ShopState]]) -> StateSnapshotEvent:
    """The event that sends the whole state to the interface."""
    return StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())


# --8<-- [end:snapshot]


@agent.tool_plain
def get_order(order_id: int) -> Order:
    """Read one order."""
    if order_id not in ORDERS:
        raise ModelRetry(f"There is no order {order_id}.")
    return ORDERS[order_id]


# --8<-- [start:cancel-order]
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


# --8<-- [end:cancel-order]

# --8<-- [start:endpoint]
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
# --8<-- [end:endpoint]
