"""An agent at http://127.0.0.1:8000 whose runs become traces in Langfuse."""

import uvicorn
from langfuse import get_client
from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

model = TestModel(custom_output_text="Orders 1041 and 1042 are late.")

# --8<-- [start:agent]
langfuse = get_client()
Agent.instrument_all()
agent = Agent(model, instructions="You help the staff of a shop with its orders.")


async def run(request):
    """Answer one run, in a trace whose id comes from the id of the run."""
    adapter = await AGUIAdapter.from_request(request, agent=agent)
    trace_id = langfuse.create_trace_id(seed=adapter.run_input.run_id)

    async def answer():
        with langfuse.start_as_current_observation(
            name="chat", trace_context={"trace_id": trace_id}
        ):
            async for event in adapter.run_stream():
                yield event

    return adapter.streaming_response(answer())


# --8<-- [end:agent]

app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
