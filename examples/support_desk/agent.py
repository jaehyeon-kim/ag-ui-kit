"""The Support Desk: helps a customer of a shop with their own orders.

Run it with: python agent.py
"""

import json
import os
import re
from collections.abc import AsyncIterator, Sequence
from typing import Any

import uvicorn
from ag_ui.core import BaseEvent, RunErrorEvent
from pydantic_ai import (
    Agent,
    ApprovalRequired,
    BinaryContent,
    DeferredToolRequests,
    RunContext,
    UsageLimits,
)
from pydantic_ai.capabilities import PrepareTools
from pydantic_ai.conversation_store import InMemoryConversationStore
from pydantic_ai.exceptions import ModelRetry
from pydantic_ai.messages import ModelRequest, UserContent, UserPromptPart
from pydantic_ai.tools import ToolDefinition
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route

import database
from model import language_model
from refund_form import refund_card

# What the forms of the shop send, which `chat.py` writes. The shop has done the work
REPORTS = ("I added a voucher", "The shop refused my voucher", "I gave the delivery")


def tools_for(
    ctx: RunContext[str], tools: list[ToolDefinition]
) -> list[ToolDefinition]:
    """Offer no tool after a form of the shop, so that no second form opens."""
    return [] if str(_last_message(ctx)).startswith(REPORTS) else tools


# --8<-- [start:agent]
agent = Agent(
    language_model(),
    name="support_desk",
    # The email address of the customer, which every tool reads and no message can change
    deps_type=str,
    # DeferredToolRequests lets a run end with a question for the customer
    output_type=[str, DeferredToolRequests],
    capabilities=[PrepareTools(tools_for)],
    instructions=(
        "You are the support of an online shop and talk to a customer. Be friendly and "
        "brief: one or two sentences, without a list. The interface shows the result of "
        "each tool as a card, so never repeat its values. Call the tool at once, and "
        "never ask for a confirmation, because the interface does that. An order that is "
        "on its way has not arrived, also when it is late.\n"
        "Which tool:\n"
        "- Where is my order: my_orders\n"
        "- One order: get_order\n"
        "- Cancel an order: cancel_order\n"
        "- Damaged or wrong item: add_photos if the message has a photo, then "
        "refund_form at once\n"
        "- The event `refund`: refund_order\n"
        "- Another item in its place: show_products, and after the choice swap_order\n"
        "- What they have spent: my_spending\n"
        "- The rules for returns: return_rules\n"
        '- "I have a voucher": voucher_form at once. Never ask for the code\n'
        '- "I added a voucher" or "I gave the delivery stars": only thank them\n'
        '- "My order arrived, thank you": review_form at once, for an order that has '
        "arrived"
    ),
)


@agent.instructions
def who_is_here(ctx: RunContext[str]) -> str:
    """Tell the model about the customer, so that nobody has to give a name or a number."""
    orders = database.orders_of(ctx.deps)
    lines = [
        f"{o['id']}: {o['item']}, ordered {o['ordered']}, "
        f"{'late, ' * o['is_late']}{o['status']}"
        for o in reversed(orders)
    ]
    name = orders[0]["customer"] if orders else "a new customer"
    credit = database.credit(ctx.deps)
    rest = f", with ${credit:.2f} of credit for the next order" if credit else ""
    return (
        f"The customer is {name}{rest}. Their orders, from the first to the last: "
        f"{'; '.join(lines)}"
    )


# --8<-- [end:agent]


# --8<-- [start:read]
@agent.tool
def my_orders(ctx: RunContext[str]) -> list[dict[str, Any]]:
    """Show the customer the orders that have not arrived yet."""
    arrived = ("delivered", "cancelled")
    return [o for o in database.orders_of(ctx.deps) if o["status"] not in arrived]


@agent.tool
def get_order(ctx: RunContext[str], order_id: int) -> dict[str, Any]:
    """Show the customer one of their orders, with its way so far."""
    return _own_order(ctx, order_id)


def _own_order(ctx: RunContext[str], order_id: int) -> dict[str, Any]:
    """Read an order of the customer. The order of somebody else does not exist here."""
    try:
        return database.read_order(ctx.deps, order_id)
    except ValueError as error:
        raise ModelRetry(str(error)) from error


def _refusal(problem: str | ValueError) -> str:
    """Say why the shop does not allow something. Another call would not change it."""
    return f"The shop does not allow it: {problem} Explain it to the customer."


def _another(ctx: RunContext[str], order: dict[str, Any]) -> str:
    """Name an order of the same item, when the customer can mean that one too."""
    for other in database.orders_of(ctx.deps):
        if other["item"] == order["item"] and not database.refund_problem(other):
            return f" Unless they mean order {other['id']}, the same item: call the tool with it."
    return ""


# --8<-- [end:read]


# --8<-- [start:cancel]
@agent.tool
def cancel_order(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
    """
    Cancel an order that is still being packed, and pay the price back.

    Call it as soon as the customer asks for it. The interface asks "Are you sure?".
    """
    order = _own_order(ctx, order_id)
    if problem := database.cancel_problem(order):
        return _refusal(problem)
    if not ctx.tool_call_approved:
        # The customer is asked only for an own order that can still be cancelled
        raise ApprovalRequired
    return database.cancel(ctx.deps, order_id)


# --8<-- [end:cancel]


# --8<-- [start:refund]
@agent.tool
def refund_form(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
    """Show the customer a form for a damaged or wrong item. The next message has the answers."""
    order = _own_order(ctx, order_id)
    if problem := database.refund_problem(order):
        return _refusal(problem) + _another(ctx, order)
    return {"a2ui_operations": refund_card(order)}


@agent.tool
def refund_order(ctx: RunContext[str]) -> dict[str, Any] | str:
    """Pay back what the customer chose in the form. Only after the event `refund`."""
    _, sent, text = str(_last_message(ctx)).partition("A2UI user action:\n")
    if not sent:
        # The model decides neither that money is paid back, nor how much
        raise ModelRetry("The customer has not sent the form. Call refund_form.")
    form = json.loads(text)["context"]
    try:
        return database.refund(
            ctx.deps, form["order_id"], form["choice"], form["reason"]
        )
    except ValueError as error:
        return _refusal(error)


def _last_message(ctx: RunContext[str]) -> str | Sequence[UserContent]:
    """Read what the customer has sent last: a text, or a text with photos."""
    return next(
        part.content
        for message in reversed(ctx.messages)
        if isinstance(message, ModelRequest)
        for part in reversed(message.parts)
        if isinstance(part, UserPromptPart)
    )


# --8<-- [end:refund]


# --8<-- [start:swap]
@agent.tool
def show_products(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
    """Show the customer the items that a delivered order can be swapped for."""
    order = _own_order(ctx, order_id)
    if problem := database.refund_problem(order):
        return _refusal(problem) + _another(ctx, order)
    others = [p for p in database.products() if p["item"] != order["item"]]
    return {"order": order, "products": others}


@agent.tool
def swap_order(ctx: RunContext[str], order_id: int, item: str) -> dict[str, Any] | str:
    """Send the item that the customer chose, in place of a delivered order."""
    order = _own_order(ctx, order_id)
    if problem := database.swap_problem(order, item):
        return _refusal(problem)
    words = re.findall(r"\w+", str(_last_message(ctx)).casefold())
    if not set(words) & set(item.casefold().split()):
        # The model may not choose in the place of the customer
        return "The customer has not chosen an item yet. Ask which one they would like."
    if not ctx.tool_call_approved:
        raise ApprovalRequired
    try:
        return database.swap(ctx.deps, order_id, item)
    except ValueError as error:
        return _refusal(error)


# --8<-- [end:swap]


# --8<-- [start:spending]
@agent.tool
def my_spending(ctx: RunContext[str]) -> dict[str, Any]:
    """Show the customer what they have spent, for each item."""
    orders = [o for o in database.orders_of(ctx.deps) if o["status"] != "cancelled"]
    items: dict[str, float] = {}
    for order in orders:
        item = order["swapped_for"] or order["item"]
        items[item] = items.get(item, 0) + order["price"]
    return {
        "items": [{"item": item, "spent": spent} for item, spent in items.items()],
        "spent": sum(items.values()),
        "orders": len(orders),
        "refunded": sum(order["refunded"] for order in orders),
    }


# --8<-- [end:spending]


# --8<-- [start:forms]
@agent.tool_plain
def voucher_form() -> str:
    """Show the customer the box for the code of a voucher."""
    return "The box for the code is open, above your next message."


@agent.tool
def review_form(ctx: RunContext[str], order_id: int) -> dict[str, Any] | str:
    """Ask the customer how the delivery of an order was."""
    order = _own_order(ctx, order_id)
    if order["status"] != "delivered":
        orders = database.orders_of(ctx.deps)
        arrived = [str(o["id"]) for o in orders if o["status"] == "delivered"]
        raise ModelRetry(
            f"Order {order_id} is {order['status']}. These orders have arrived: "
            f"{', '.join(arrived) or 'none'}."
        )
    return order | {"form": "It is open. Thank the customer, and call no other tool."}


# --8<-- [end:forms]


# --8<-- [start:rules]
RULES = f"""
- You have **{database.RETURN_DAYS} days** after the order to send an item back.
- A **damaged or wrong item** can stay with you, and you get half the price back.
- We send the **label** for the parcel by email. The return costs you nothing.
"""


@agent.tool
def return_rules(ctx: RunContext[str]) -> dict[str, Any]:
    """Show the customer the rules for returns, and which orders they can send back."""
    orders = database.orders_of(ctx.deps)
    allowed = [order for order in orders if not database.refund_problem(order)]
    return {"rules": RULES.strip(), "orders": allowed}


# --8<-- [end:rules]


# --8<-- [start:photo]
@agent.tool
def add_photos(ctx: RunContext[str], order_id: int) -> dict[str, Any]:
    """Keep the photos of the customer's last message with an order."""
    _own_order(ctx, order_id)
    message = _last_message(ctx)
    parts = [] if isinstance(message, str) else message
    photos = [
        (part.media_type, part.data)
        for part in parts
        if isinstance(part, BinaryContent) and part.is_image
    ]
    if not photos:
        raise ModelRetry("The last message of the customer has no photo.")
    return database.keep_photos(ctx.deps, order_id, photos)


# --8<-- [end:photo]

# --8<-- [start:endpoint]
# Keeps the messages of each thread on this side. An approval then continues from the
# call that the agent really made, and not from what a client sends back.
conversations = InMemoryConversationStore()


# A run is stopped after this many requests to the model, which could call tools forever
MOST_REQUESTS = 10


async def for_customers(events: AsyncIterator[BaseEvent]) -> AsyncIterator[BaseEvent]:
    """Leave out what the model thinks, and the text of an error."""
    async for event in events:
        if isinstance(event, RunErrorEvent):
            print(f"The run failed: {event.message}")
            text = "Something went wrong on our side. Please try again."
            yield event.model_copy(update={"message": text})
        elif not event.type.value.startswith("REASONING"):
            yield event


async def run(request: Request) -> Response:
    """Answer one AG-UI run for the customer that the web page has logged in."""
    # Only the shop's own server reaches this port. Elsewhere, take a signed token
    customer = request.headers.get("x-customer")
    if not customer:
        return PlainTextResponse("x-customer is missing", 401)
    adapter = await AGUIAdapter.from_request(
        request,
        agent=agent,
        conversation_store=conversations,
        conversation_scope=customer,
        include_usage=True,
    )
    # The store counts the requests of the whole conversation
    thread = await conversations.load(adapter.run_input.thread_id, scope=customer)
    before = thread.usage.requests if thread else 0
    limits = UsageLimits(request_limit=before + MOST_REQUESTS)
    events = adapter.run_stream(deps=customer, usage_limits=limits)
    return adapter.streaming_response(for_customers(events))


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    database.prepare()
    port = int(os.environ.get("AGENT_PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port)
# --8<-- [end:endpoint]
