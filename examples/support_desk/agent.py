"""The Support Desk: finds orders in a database, and refunds or cancels them after approval.

Run it with: uv run --all-extras python -m examples.support_desk.agent
"""

from typing import Any

import uvicorn
from pydantic_ai import Agent, BinaryContent, DeferredToolRequests, RunContext
from pydantic_ai.conversation_store import InMemoryConversationStore
from pydantic_ai.exceptions import ModelRetry
from pydantic_ai.messages import ModelRequest, UserPromptPart
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from examples.support_desk import database
from examples.support_desk.model import MODELS
from examples.support_desk.refund_form import refund_card

agent = Agent(
    MODELS["fast"],
    name="support_desk",
    # DeferredToolRequests lets a run end with a question for the user
    output_type=[str, DeferredToolRequests],
    instructions=(
        "You help the staff of a support desk with the orders of customers. "
        "The interface shows the result of each tool as a card. Never repeat its "
        "values: answer in one short sentence, without a list. "
        "For a refund, call refund_form and let the user fill it in. The next message "
        "then has an event `refund` with order_id, amount and reason: call refund_order "
        "with these values. When a message has a photo and names an order, call "
        "add_photo. Never ask for permission in your answer: call the tool, and the "
        "interface asks the user."
    ),
)


# --8<-- [start:read]
@agent.tool_plain
def late_orders() -> list[dict[str, Any]]:
    """List the late orders, the one that waits longest first."""
    return database.late_orders()


@agent.tool_plain
def find_orders(customer: str) -> list[dict[str, Any]]:
    """List the orders of a customer, by the name or a part of it."""
    return database.orders_of(customer)


@agent.tool_plain
def get_order(order_id: int) -> dict[str, Any]:
    """Read one order, with its price and what was refunded."""
    order = database.read_order(order_id)
    if order is None:
        raise ModelRetry(f"There is no order {order_id}.")
    return order


# --8<-- [end:read]


# --8<-- [start:change]
@agent.tool_plain(requires_approval=True)
def cancel_order(order_id: int) -> dict[str, Any]:
    """Cancel one order that is not delivered. A person approves each call."""
    try:
        return database.cancel(order_id)
    except ValueError as error:
        raise ModelRetry(str(error)) from error


@agent.tool_plain(requires_approval=True)
def refund_order(order_id: int, amount: float, reason: str) -> dict[str, Any]:
    """Pay back an amount in euros. A person approves each call."""
    try:
        return database.refund(order_id, amount, reason)
    except ValueError as error:
        raise ModelRetry(str(error)) from error


# --8<-- [end:change]


# --8<-- [start:form]
@agent.tool_plain
def refund_form(order_id: int) -> dict[str, Any]:
    """Show the user a form for the refund of an order. The next message has the answers."""
    order = get_order(order_id)
    return {"a2ui_operations": refund_card(order)}


# --8<-- [end:form]


# --8<-- [start:photo]
@agent.tool
def add_photo(ctx: RunContext, order_id: int) -> dict[str, Any]:
    """Keep the photo of the user's last message with an order."""
    prompts = [
        part.content
        for message in ctx.messages
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, UserPromptPart)
    ]
    parts = [] if not prompts or isinstance(prompts[-1], str) else prompts[-1]
    for part in parts:
        if isinstance(part, BinaryContent) and part.is_image:
            try:
                return database.keep_photo(order_id, part.media_type, part.data)
            except ValueError as error:
                raise ModelRetry(str(error)) from error
    raise ModelRetry("The last message of the user has no photo.")


# --8<-- [end:photo]

# --8<-- [start:endpoint]
# Keeps the messages of each thread on this side. An approval then continues from the
# call that the agent really made, and not from what a client sends back.
conversations = InMemoryConversationStore()


async def run(request: Request) -> Response:
    """Answer one AG-UI run, with the model that the user chose."""
    adapter = await AGUIAdapter.from_request(
        request, agent=agent, conversation_store=conversations, include_usage=True
    )
    chosen = adapter.run_input.forwarded_props or {}
    # Another client than the chat of this example sends no settings, or any text
    model = MODELS.get(chosen.get("model", ""), MODELS["fast"])
    return adapter.streaming_response(adapter.run_stream(model=model))


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    database.prepare()
    uvicorn.run(app, host="127.0.0.1", port=8000)
# --8<-- [end:endpoint]
