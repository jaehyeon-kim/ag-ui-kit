"""Serves the Shop Assistant of `shop_agent.py` in a container.

`LLM_MODEL` names the model. Without it, every answer says which variable to set, so the chat
also shows something to a person who starts it for the first time.
"""

import os
from collections.abc import AsyncIterator, MutableMapping

import uvicorn
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.providers import infer_provider_class
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

DEFAULT_BASE_URL = "http://host.docker.internal:11434/v1"
"""Ollama on the computer that runs the container."""
NO_MODEL = (
    "I have no language model yet. Set `LLM_MODEL` to a provider and a model, such as "
    "`ollama:qwen3.5:4b`, and start my container again."
)


def prepare(settings: MutableMapping[str, str]) -> None:
    """Set the variables that the agent reads.

    Args:
        settings (MutableMapping[str, str]): The environment variables. `LLM_BASE_URL` and
            `LLM_API_KEY` belong to a server on this network with the API of Ollama. A name
            without a provider, such as `qwen3:4b`, is a model of that server.
    """
    settings["OLLAMA_BASE_URL"] = settings.get("LLM_BASE_URL") or DEFAULT_BASE_URL
    if key := settings.get("LLM_API_KEY"):
        settings["OLLAMA_API_KEY"] = key
    if name := settings.get("LLM_MODEL"):
        try:
            infer_provider_class(name.partition(":")[0])
        except ValueError:
            settings["LLM_MODEL"] = f"ollama:{name}"


async def _no_model(_: list[ModelMessage], __: AgentInfo) -> AsyncIterator[str]:
    yield NO_MODEL


async def health(_: Request) -> JSONResponse:
    """Say that the agent runs."""
    return JSONResponse({"status": "ok"})


def main() -> None:
    """Serve the agent for other containers."""
    prepare(os.environ)
    # The agent reads the variables when it is imported
    from shop_agent import agent, app

    if not os.environ.get("LLM_MODEL"):
        agent.model = FunctionModel(stream_function=_no_model)
    app.router.routes.append(Route("/health", health))
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")


if __name__ == "__main__":
    main()
