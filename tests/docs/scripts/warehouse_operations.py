"""The scripts of the two agents of Warehouse Operations, for a run without a model."""

import re
from typing import Any

from scripted_model import Call, Turn

_WORDS = {"third": 3, "fourth": 4, "is ill": 1}
_TODAY = {"day_name": "today"}


def _numbers(question: str) -> dict[str, int]:
    """Find the packers and the orders that a question names."""
    found = {}
    if match := re.search(r"(\d+) packers?", question):
        found["packers"] = int(match.group(1))
    for word, number in _WORDS.items():
        if word in question:
            found["packers"] = number
    if match := re.search(r"(\d+) orders", question):
        found["orders_per_hour"] = int(match.group(1))
    return found


def _topic(question: str) -> str:
    """Name what the question asks about today, or nothing for other numbers."""
    if "busiest" in question:
        return "busy_hours"
    if "time go" in question:
        return "order_time"
    if "simulation work" in question:
        return "show_model"
    return ""


def coordinator(turn: Turn) -> str | list[Call]:
    """
    Choose the topic and the numbers, and pass the answer on.

    Args:
        turn (Turn): The user's question and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    if "choose the numbers" in turn.question:
        if turn.result("experiment_form") is None:
            return [Call("experiment_form")]
        return "The form is ready."
    topic = _topic(turn.question)
    tool = "look_at_today" if topic else "try_numbers"
    answer = turn.result(tool)
    if answer is not None:
        return str(answer)
    arguments: dict[str, Any] = {"topic": topic} if topic else _numbers(turn.question)
    return [Call(tool, arguments)]


def simulation(turn: Turn) -> list[Call]:
    """
    Call the tool of the topic every time, as a small model may do.

    Args:
        turn (Turn): The coordinator's question.

    Returns:
        list[Call]: The tool to call.
    """
    tool = turn.question.partition(":")[0]
    return [Call(tool, _numbers(turn.question) if tool == "try_packers" else _TODAY)]


SCRIPTS = {"agent": coordinator, "simulation_agent": simulation}
"""The script of each agent, by its name in `agent.py`."""
