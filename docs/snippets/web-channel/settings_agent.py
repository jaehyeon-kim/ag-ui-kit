"""An agent at http://127.0.0.1:8000 that reads its model from the settings of the chat."""

import uvicorn
from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

agent = Agent(instructions="You help the staff of a shop with its orders.")

# --8<-- [start:agent]
# Scripted models for the example. Use the models of a provider in their place
MODELS = {
    "small-model": TestModel(custom_output_text="Orders 1041 and 1042."),
    "large-model": TestModel(custom_output_text="Orders 1041 and 1042 are late."),
}


async def run(request):
    """Answer one run with the model that the user chose."""
    adapter = await AGUIAdapter.from_request(request, agent=agent, include_usage=True)
    model = MODELS[adapter.run_input.forwarded_props["model"]]
    return adapter.streaming_response(adapter.run_stream(model=model))


# --8<-- [end:agent]

app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
