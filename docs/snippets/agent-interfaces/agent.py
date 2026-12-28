"""A Pydantic AI agent that answers with a form, at http://127.0.0.1:8000."""

import sys
from pathlib import Path

import uvicorn
from pydantic_ai import Agent
from pydantic_ai.models.function import DeltaToolCall, FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).parent))
from form import FORM


async def answer(messages, info):
    """Call the tool once, in place of a real model."""
    if messages[-1].parts[-1].part_kind == "tool-return":
        yield "Please fill in the form."
    elif "A2UI user action" in str(messages[-1].parts[-1].content):
        yield "Thank you. Your return is booked."
    else:
        yield {0: DeltaToolCall(name="return_form", json_args="{}")}


# --8<-- [start:tool]
agent = Agent(
    FunctionModel(stream_function=answer),
    instructions="You help customers. Show the return form when one asks for it.",
)


@agent.tool_plain
def return_form():
    """Show the form for the return of an order."""
    return FORM


# --8<-- [end:tool]
async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
