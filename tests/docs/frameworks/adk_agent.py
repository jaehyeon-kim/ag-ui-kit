"""The shop of the tests as an agent of Google ADK."""

from ag_ui_adk import ADKAgent, AGUIToolset, add_adk_fastapi_endpoint
from fastapi import FastAPI
from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.planners import BuiltInPlanner
from google.adk.tools import FunctionTool, ToolContext
from google.genai.types import ThinkingConfig


def list_orders(status: str) -> dict:
    """List the orders with one status."""
    return {"orders": [{"id": 1041, "status": status}]}


def cancel_order(order_id: int) -> str:
    """Cancel one order."""
    return f"Order {order_id} is cancelled."


def add_note(text: str, tool_context: ToolContext) -> str:
    """Add a note to the state."""
    notes = tool_context.state.get("notes") or []
    tool_context.state["notes"] = [*notes, text]
    return "The note is added."


shop = LlmAgent(
    name="shop",
    model="gemini-3.5-flash",
    planner=BuiltInPlanner(thinking_config=ThinkingConfig(include_thoughts=True)),
    tools=[
        list_orders,
        FunctionTool(cancel_order, require_confirmation=True),
        add_note,
        # The front-end tools of the chat
        AGUIToolset(),
    ],
)
agent = ADKAgent.from_app(
    App(
        name="shop",
        root_agent=shop,
        resumability_config=ResumabilityConfig(is_resumable=True),
    ),
    user_id="staff",
    # Without it the agent waits, but the chat gets no question to show
    emit_interrupt_outcome=True,
)
app = FastAPI()
add_adk_fastapi_endpoint(app, agent, path="/")
