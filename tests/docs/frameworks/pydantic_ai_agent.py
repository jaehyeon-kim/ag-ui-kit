"""The shop of the tests as a Pydantic AI agent."""

from ag_ui.core import StateSnapshotEvent
from pydantic import BaseModel
from pydantic_ai import Agent, DeferredToolRequests, RunContext, ToolReturn
from pydantic_ai.conversation_store import InMemoryConversationStore
from pydantic_ai.ui import StateDeps
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route


class ShopState(BaseModel):
    """The notes."""

    notes: list[str] = []


agent = Agent(
    "openai-responses:gpt-5",
    deps_type=StateDeps[ShopState],
    output_type=[str, DeferredToolRequests],
    model_settings={
        "openai_reasoning_effort": "low",
        "openai_reasoning_summary": "auto",
    },
)


@agent.tool_plain
def list_orders(status: str) -> dict:
    """List the orders with one status."""
    return {"orders": [{"id": 1041, "status": status}]}


@agent.tool_plain(requires_approval=True)
def cancel_order(order_id: int) -> str:
    """Cancel one order."""
    return f"Order {order_id} is cancelled."


@agent.tool
def add_note(ctx: RunContext[StateDeps[ShopState]], text: str) -> ToolReturn:
    """Add a note to the state."""
    ctx.deps.state.notes.append(text)
    snapshot = StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())
    return ToolReturn("The note is added.", metadata=[snapshot])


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
