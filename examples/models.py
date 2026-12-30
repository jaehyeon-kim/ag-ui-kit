"""The model that the example agents run on: a script, or a local Ollama model.

An example works with no model server and no key, because its answers come from a
script. A script is a function that takes a `Turn` and returns either the tools to call
or a text. The tools run for real, so only the choice of words and tools is fixed.

With `OLLAMA_MODEL` and `OLLAMA_BASE_URL` set, the same agent runs on that model.
"""

import asyncio
import json
import os
import re
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic_ai.messages import (
    BinaryContent,
    ModelMessage,
    ModelResponse,
    RetryPromptPart,
    TextPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import Model
from pydantic_ai.models.function import (
    AgentInfo,
    DeltaToolCall,
    DeltaToolCalls,
    FunctionModel,
)
from pydantic_ai.models.ollama import OllamaModel

# Seconds between two words, so the text appears as a model's does
_WORD_DELAY = 0.02


@dataclass
class Call:
    """A tool that a script calls."""

    tool: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class Turn:
    """What a script knows: the user's question and the results of the tools since then."""

    question: str
    results: list[ToolReturnPart]
    tools: frozenset[str] = frozenset()
    """The names of the tools that the model may call, also those of the interface."""
    files: tuple[str, ...] = ()
    """The types of the files in the question, such as `image/png`."""

    def result(self, tool: str) -> Any:
        """
        Find the newest result of a tool.

        Args:
            tool (str): The name of the tool.

        Returns:
            Any: What the tool returned, or None when it has not run in this turn.
        """
        for part in reversed(self.results):
            if part.tool_name == tool:
                return part.content
        return None

    def denied(self, tool: str) -> bool:
        """
        Tell whether the user denied a tool in this turn.

        Args:
            tool (str): The name of the tool.

        Returns:
            bool: True when an approval of the tool was answered with Deny.
        """
        return any(p.tool_name == tool and p.outcome == "denied" for p in self.results)


Script = Callable[[Turn], str | list[Call]]


def _turn(messages: list[ModelMessage], info: AgentInfo) -> Turn:
    question = ""
    files: tuple[str, ...] = ()
    results: list[ToolReturnPart] = []
    for message in messages:
        for part in message.parts:
            if isinstance(part, UserPromptPart):
                question, files = _read(part)
                results = []
            elif isinstance(part, ToolReturnPart):
                results.append(part)
            elif isinstance(part, RetryPromptPart):
                # A script cannot correct a call, so a refused call ends the run
                raise RuntimeError(f"{part.tool_name}: {part.content}")  # noqa: TRY004
    tools = frozenset(tool.name for tool in info.function_tools)
    return Turn(question, results, tools, files)


def _read(part: UserPromptPart) -> tuple[str, tuple[str, ...]]:
    """Read the text of a question, and the types of the files beside it."""
    if isinstance(part.content, str):
        return part.content, ()
    texts = [found for found in part.content if isinstance(found, str)]
    files = [found for found in part.content if isinstance(found, BinaryContent)]
    return " ".join(texts), tuple(file.media_type for file in files)


def scripted_model(script: Script) -> FunctionModel:
    """
    Build a model that answers from a script.

    Args:
        script (Script): Takes the turn, and returns the tools to call or the text.

    Returns:
        FunctionModel: The model, for `Agent(model=...)`.
    """

    def whole(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        answer = script(_turn(messages, info))
        if isinstance(answer, str):
            return ModelResponse(parts=[TextPart(answer)])
        return ModelResponse(parts=[ToolCallPart(c.tool, c.args) for c in answer])

    async def streamed(
        messages: list[ModelMessage], info: AgentInfo
    ) -> AsyncIterator[str | DeltaToolCalls]:
        answer = script(_turn(messages, info))
        if isinstance(answer, str):
            for word in re.findall(r"\S+\s*", answer):
                yield word
                await asyncio.sleep(_WORD_DELAY)
        else:
            for index, call in enumerate(answer):
                yield {index: DeltaToolCall(call.tool, json.dumps(call.args))}

    return FunctionModel(whole, stream_function=streamed, model_name="scripted")


def example_model(script: Script) -> Model:
    """
    Choose the model of an example.

    Args:
        script (Script): The script to use when no Ollama model is set.

    Returns:
        Model: The model named by `OLLAMA_MODEL`, at the address `OLLAMA_BASE_URL`, or
            the script when `OLLAMA_MODEL` is not set.
    """
    name = os.environ.get("OLLAMA_MODEL")
    return OllamaModel(name) if name else scripted_model(script)
