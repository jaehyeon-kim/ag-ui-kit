"""The shop of the tests as an agent of the OpenAI Agents SDK."""

import json

from ag_ui_openai_agents import (
    OpenAIAgentsAgent,
    add_openai_agents_fastapi_endpoint,
    shared_state,
)
from agents import Agent, ModelSettings, function_tool
from fastapi import FastAPI
from openai.types.shared import Reasoning


@function_tool
def list_orders(status: str) -> str:
    """List the orders with one status."""
    return json.dumps({"orders": [{"id": 1041, "status": status}]})


@function_tool(needs_approval=True)
def cancel_order(order_id: int) -> str:
    """Cancel one order."""
    return f"Order {order_id} is cancelled."


@function_tool
def add_note(text: str) -> str:
    """Add a note to the state."""
    state = shared_state()
    state.update(notes=[*(state.value or {}).get("notes", []), text])
    return "The note is added."


agent = Agent(
    name="shop",
    model="gpt-5",
    model_settings=ModelSettings(reasoning=Reasoning(effort="low", summary="auto")),
    tools=[list_orders, cancel_order, add_note],
)
app = FastAPI()
add_openai_agents_fastapi_endpoint(app, OpenAIAgentsAgent(agent), "/")
