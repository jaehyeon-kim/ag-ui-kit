"""The agent of a shop, at http://127.0.0.1:8000/."""

import asyncio

import uvicorn
from pydantic_ai import Agent
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route


async def answer(messages, info):
    """Name the late orders."""
    for word in ["Orders", "1041", "and", "1042", "are", "late."]:
        yield f"{word} "
        await asyncio.sleep(0)


agent = Agent(FunctionModel(stream_function=answer), name="shop")


async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
