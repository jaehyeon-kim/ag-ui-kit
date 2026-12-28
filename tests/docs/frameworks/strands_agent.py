"""The shop of the tests as a Strands agent."""

import json

from ag_ui_strands import (
    StrandsAgent,
    StrandsAgentConfig,
    ToolBehavior,
    create_strands_app,
)
from strands import Agent, ToolContext, tool
from strands.models.openai import OpenAIModel


@tool
def list_orders(status: str) -> str:
    """List the orders with one status."""
    return json.dumps({"orders": [{"id": 1041, "status": status}]})


@tool
def cancel_order(order_id: int) -> str:
    """Cancel one order."""
    return f"Order {order_id} is cancelled."


@tool(context=True)
def add_note(text: str, tool_context: ToolContext) -> str:
    """Add a note to the state."""
    notes = [*(tool_context.agent.state.get("notes") or []), text]
    tool_context.agent.state.set("notes", notes)
    return json.dumps({"notes": notes})


config = StrandsAgentConfig(
    tool_behaviors={
        # A person approves each call before it runs
        "cancel_order": ToolBehavior(interrupt_on_call=True),
        "add_note": ToolBehavior(state_from_result=lambda call: call.result_data),
    }
)
agent = Agent(
    model=OpenAIModel(model_id="gpt-5"),
    tools=[list_orders, cancel_order, add_note],
    callback_handler=None,
)
app = create_strands_app(StrandsAgent(agent, name="shop", config=config), "/")
