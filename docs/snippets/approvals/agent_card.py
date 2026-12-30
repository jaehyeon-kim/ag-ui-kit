"""An approval with a card that the agent makes.

Start the agent with `agent` first, then run this file again with `web` or `terminal`.
"""

import sys

import uvicorn
from pydantic_ai import Agent, ApprovalRequired, DeferredToolRequests, RunContext
from pydantic_ai.models.function import DeltaToolCall, FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

from ag_ui_kit import A2UI


async def answer(messages, info):
    """Call the tool, then repeat its result, in place of a real model."""
    part = messages[-1].parts[-1]
    if part.part_kind == "tool-return":
        yield part.content
    else:
        yield {0: DeltaToolCall(name="cancel_order", json_args='{"order_id": 1042}')}


# --8<-- [start:card]
def choice(name, label, answer):
    """Return a button whose context is the answer to the question."""
    event = {"name": name, "context": answer}
    return {
        "id": name,
        "component": "Button",
        "label": label,
        "action": {"event": event},
    }


def question(order_id):
    """Return the A2UI card that asks how to cancel an order."""
    surface = {"surfaceId": f"cancel-{order_id}"}
    names = ["card", "voucher", "keep"]
    components = [
        {"id": "root", "component": "Column", "children": ["title", "text", "row"]},
        {
            "id": "title",
            "component": "Text",
            "variant": "h2",
            "text": "How to pay back?",
        },
        {"id": "text", "component": "Text", "text": f"Order {order_id} cost 48 €."},
        {"id": "row", "component": "Row", "children": names},
        *[
            choice(
                refund,
                label,
                {
                    "approved": True,
                    "editedArgs": {"order_id": order_id, "refund": refund},
                },
            )
            for refund, label in [("card", "Refund"), ("voucher", "Voucher")]
        ],
        choice("keep", "Keep the order", {"approved": False}),
    ]
    return [
        {"version": "1.0", "createSurface": surface},
        {"version": "1.0", "updateComponents": {**surface, "components": components}},
    ]


# --8<-- [end:card]

# --8<-- [start:tool]
agent = Agent(
    FunctionModel(stream_function=answer),
    output_type=[str, DeferredToolRequests],
)


@agent.tool
def cancel_order(ctx: RunContext, order_id: int, refund: str = "card") -> str:
    """Cancel one order, and give the money back in the way that the user picks."""
    if not ctx.tool_call_approved:
        raise ApprovalRequired(metadata={"a2ui_operations": question(order_id)})
    return f"Order {order_id} is cancelled. The refund goes to a {refund}."


# --8<-- [end:tool]


async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

# --8<-- [start:options]
options = {
    "title": "Shop Assistant",
    "a2ui": A2UI(),
    "suggestions": ["Cancel order 1042."],
}
# --8<-- [end:options]

if __name__ == "__main__":
    if sys.argv[1] == "agent":
        uvicorn.run(app, host="127.0.0.1", port=8000)
    elif sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run("http://127.0.0.1:8000", **options)
    else:
        from ag_ui_kit import terminal

        terminal.run("http://127.0.0.1:8000", **options)
