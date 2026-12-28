"""A Strands agent that ag-ui-kit can open."""

# --8<-- [start:agent]
import json

from ag_ui_strands import StrandsAgent, create_strands_app
from strands import Agent, tool
from strands.models.openai import OpenAIModel


@tool
def list_orders(status: str) -> str:
    """List the orders with one status, such as late."""
    return json.dumps([{"id": 1041, "status": status}])


agent = Agent(model=OpenAIModel(model_id="gpt-5"), tools=[list_orders])
app = create_strands_app(StrandsAgent(agent, name="shop"), "/")
# --8<-- [end:agent]

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
