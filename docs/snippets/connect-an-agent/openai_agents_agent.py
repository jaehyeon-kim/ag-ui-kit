"""An agent of the OpenAI Agents SDK that ag-ui-kit can open."""

# --8<-- [start:agent]
import json

from ag_ui_openai_agents import OpenAIAgentsAgent, add_openai_agents_fastapi_endpoint
from agents import Agent, function_tool
from fastapi import FastAPI


@function_tool
def list_orders(status: str) -> str:
    """List the orders with one status, such as late."""
    return json.dumps([{"id": 1041, "status": status}])


agent = Agent(name="shop", model="gpt-5", tools=[list_orders])
app = FastAPI()
add_openai_agents_fastapi_endpoint(app, OpenAIAgentsAgent(agent), "/")
# --8<-- [end:agent]

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
