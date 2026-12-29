"""The agent of a shop."""

import asyncio

from pydantic_ai import Agent
from pydantic_ai.messages import ModelRequest, ToolReturnPart
from pydantic_ai.models.function import DeltaToolCall, FunctionModel


async def answer(messages, info):
    """Call list_orders, then say how many orders there are."""
    last = messages[-1]
    done = isinstance(last, ModelRequest) and any(
        isinstance(part, ToolReturnPart) for part in last.parts
    )
    if not done:
        yield {0: DeltaToolCall("list_orders", "{}")}
        return
    for word in ["There", "are", "two", "late", "orders."]:
        yield f"{word} "
        await asyncio.sleep(0)


agent = Agent(FunctionModel(stream_function=answer), name="shop")


@agent.tool_plain
def list_orders() -> list[dict[str, str | int]]:
    """List the late orders."""
    return [
        {"id": 1041, "customer": "Oskar Lind", "days_late": 3},
        {"id": 1042, "customer": "Ana Souza", "days_late": 5},
    ]
