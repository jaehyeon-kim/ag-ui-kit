"""The language models of the Support Desk. Change this file to use others."""

import os

from pydantic_ai.models import Model, infer_model

from examples.models import scripted_model
from examples.support_desk.scripted import answer

# --8<-- [start:models]
# The setting "Model" of the chat, and the model behind each choice
NAMES = {
    "fast": os.environ.get("SUPPORT_DESK_FAST", "ollama:qwen3.5:4b"),
    "thorough": os.environ.get("SUPPORT_DESK_THOROUGH", "ollama:qwen3.5:9b"),
}


def build(name: str) -> Model:
    """
    Build a model from its name. This is the only place that knows the providers.

    Args:
        name (str): A provider and a model, such as `ollama:qwen3.5:4b` or
            `anthropic:claude-sonnet-5-6`, or `scripted` for fixed answers.

    Returns:
        Model: Any model of Pydantic AI.
    """
    if name == "scripted":
        return scripted_model(answer)
    os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1")
    return infer_model(name)


# --8<-- [end:models]

MODELS = {choice: build(name) for choice, name in NAMES.items()}
