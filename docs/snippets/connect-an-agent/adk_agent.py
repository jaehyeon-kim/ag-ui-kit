"""An agent of Google ADK that ag-ui-kit can open."""

# --8<-- [start:agent]
from ag_ui_adk import ADKAgent, AGUIToolset, add_adk_fastapi_endpoint
from fastapi import FastAPI
from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig


def list_orders(status: str) -> dict:
    """List the orders with one status, such as late."""
    return {"orders": [{"id": 1041, "status": status}]}


shop = LlmAgent(
    name="shop",
    model="gemini-3.5-flash",
    tools=[list_orders, AGUIToolset()],  # AGUIToolset adds the front-end tools
)
resumable = ResumabilityConfig(is_resumable=True)
agent = ADKAgent.from_app(
    App(name="shop", root_agent=shop, resumability_config=resumable),
    user_id="staff",
    emit_interrupt_outcome=True,
)
app = FastAPI()
add_adk_fastapi_endpoint(app, agent, path="/")
# --8<-- [end:agent]

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
