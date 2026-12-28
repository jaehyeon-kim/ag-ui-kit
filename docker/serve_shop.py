"""Serves the Shop Assistant of `examples/` in a container, on a model server with the OpenAI API.

`LLM_MODEL` names the model, and `LLM_BASE_URL` the server. Without a model, every answer says
which variable to set, so the chat also shows something to a person who starts it for the
first time.
"""

import os
from collections.abc import Mapping

import uvicorn
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from examples.models import scripted_model
from examples.shop_assistant.agent import agent, app

DEFAULT_BASE_URL = "http://host.docker.internal:11434/v1"
"""Ollama on the computer that runs the container."""
NO_MODEL = (
    "I have no language model yet. Set `LLM_MODEL` to the name of a model, such as "
    "`qwen3:4b`, and start my container again. I ask the model server at {address}, and "
    "`LLM_BASE_URL` names another one."
)


def choose_model(settings: Mapping[str, str]) -> Model:
    """Choose the model of the agent.

    Args:
        settings (Mapping[str, str]): The environment variables.

    Returns:
        Model: The model that `LLM_MODEL` names, or a script that says to set it.
    """
    address = settings.get("LLM_BASE_URL") or DEFAULT_BASE_URL
    name = settings.get("LLM_MODEL")
    if not name:
        return scripted_model(lambda _: NO_MODEL.format(address=address))
    # A local server takes any key, and the client of OpenAI refuses to have none
    provider = OpenAIProvider(
        base_url=address, api_key=settings.get("LLM_API_KEY") or "-"
    )
    return OpenAIChatModel(name, provider=provider)


async def health(_: Request) -> JSONResponse:
    """Say that the agent runs."""
    return JSONResponse({"status": "ok"})


def main() -> None:
    """Serve the agent for other containers."""
    agent.model = choose_model(os.environ)
    app.router.routes.append(Route("/health", health))
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")


if __name__ == "__main__":
    main()
