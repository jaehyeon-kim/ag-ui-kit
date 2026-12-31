"""An agent that knows the unpaid invoices of a shop."""

import os

import uvicorn
from pydantic_ai import Agent
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

agent = Agent(
    os.environ["LLM_MODEL"],
    instructions="You help the staff of a shop with its unpaid invoices. "
    f"The amounts are in {os.environ['CURRENCY']}.",
)


@agent.tool_plain
def unpaid_invoices() -> list[dict[str, str | int]]:
    """List the unpaid invoices, with the amount and the days they are late."""
    return [
        {"invoice": 2041, "customer": "North Cafe", "amount": 180, "days_late": 12},
        {"invoice": 2044, "customer": "Hill Hotel", "amount": 640, "days_late": 3},
    ]


async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("AGENT_PORT", "8000")))
