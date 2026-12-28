"""An agent that asks for a token, and a chat that sends it.

Run it with `agent` in one terminal, then with `web` or `terminal` in another.
"""

import sys

from pydantic_ai import Agent
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route

TOKEN = "shop-token"  # A real application reads it from its settings


async def answer(messages, info):
    """Give the same answer to every question."""
    yield "Orders 1041, 1042 and 1044 are late."


# --8<-- [start:endpoint]
agent = Agent(FunctionModel(stream_function=answer))


async def run(request):
    """Answer one AG-UI run, for a caller that has the token."""
    if request.headers.get("Authorization") != f"Bearer {TOKEN}":
        return PlainTextResponse("the token is missing or wrong", status_code=401)
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])
# --8<-- [end:endpoint]

# --8<-- [start:options]
options = {
    "title": "Shop Assistant",
    "headers": {"Authorization": f"Bearer {TOKEN}"},
    "context": {"The shop": "Main Street, open from 9 to 5"},
}
# --8<-- [end:options]

if __name__ == "__main__":
    if sys.argv[1] == "agent":
        import uvicorn

        uvicorn.run(app, host="127.0.0.1", port=8000)
    elif sys.argv[1] == "web":
        # --8<-- [start:web]
        from ag_ui_kit import web

        web.run("http://127.0.0.1:8000", **options)
        # --8<-- [end:web]
    else:
        # --8<-- [start:terminal]
        from ag_ui_kit import terminal

        terminal.run("http://127.0.0.1:8000", **options)
        # --8<-- [end:terminal]
