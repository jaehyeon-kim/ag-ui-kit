"""A LangGraph agent that ag-ui-kit can open."""

# --8<-- [start:agent]
import json

from ag_ui_langgraph import LangGraphAgent, add_langgraph_fastapi_endpoint
from fastapi import FastAPI
from langchain.agents import create_agent
from langgraph.checkpoint.memory import MemorySaver


def list_orders(status: str) -> str:
    """List the orders with one status, such as late."""
    return json.dumps([{"id": 1041, "status": status}])


graph = create_agent("openai:gpt-5", tools=[list_orders], checkpointer=MemorySaver())
agent = LangGraphAgent(name="shop", graph=graph, emit_interrupt_outcome=True)
app = FastAPI()
add_langgraph_fastapi_endpoint(app, agent, "/")
# --8<-- [end:agent]

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
