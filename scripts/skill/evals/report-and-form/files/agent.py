"""The agent of a warehouse."""

import asyncio
from typing import Any

from pydantic_ai import Agent
from pydantic_ai.messages import ModelRequest, ToolReturnPart
from pydantic_ai.models.function import DeltaToolCall, FunctionModel


async def answer(messages, info):
    """Call shift_report, then say what the user can do."""
    last = messages[-1]
    done = isinstance(last, ModelRequest) and any(
        isinstance(part, ToolReturnPart) for part in last.parts
    )
    if not done:
        yield {0: DeltaToolCall("shift_report", "{}")}
        return
    for word in ["Plan", "the", "next", "shift", "below."]:
        yield f"{word} "
        await asyncio.sleep(0)


agent = Agent(FunctionModel(stream_function=answer), name="warehouse")


@agent.tool_plain
def shift_report() -> dict[str, Any]:
    """Report the last shift."""
    return {
        "orders": {"count": 1284, "change": 140},
        "mean_wait": {"minutes": 9.5, "change": -2.5},
        "wait_by_hour": [
            {"hour": "09:00", "minutes": 12},
            {"hour": "10:00", "minutes": 18},
            {"hour": "11:00", "minutes": None},
            {"hour": "12:00", "minutes": 7},
        ],
    }
