"""The language model of this example."""

import os

from pydantic_ai.models import Model, infer_model

# --8<-- [start:model]
DEFAULT = "ollama:qwen3.5:4b"


def language_model() -> Model:
    """
    Build the model that the variable `LLM_MODEL` names.

    Returns:
        Model: The model of a provider, such as `ollama:qwen3.5:4b`, `openai:gpt-5` or
            `anthropic:claude-sonnet-5-6`.
    """
    os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1")
    return infer_model(os.environ.get("LLM_MODEL") or DEFAULT)


# --8<-- [end:model]
