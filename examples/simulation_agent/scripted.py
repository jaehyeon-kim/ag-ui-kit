"""The script of the Simulation Agent, for a run without a language model."""

import re
from typing import Any

from examples.models import Call, Turn

_HELP = "Ask me how long an order waits with 2, 3 and 4 packers."
# The numbers before the word, so that "in 1 hour" is none of them
_PACKERS = re.compile(
    r"((?:\d+(?:\s*,?\s*(?:and|or)\s+|\s*,\s*|\s+))+)packers?\b", re.IGNORECASE
)


def packers_in(question: str) -> list[str]:
    """
    Find how many packers the user asks for.

    Args:
        question (str): The question, such as "2, 3 and 4 packers in 1 hour".

    Returns:
        list[str]: Each number that belongs to the word "packers".
    """
    return re.findall(r"\d+", " ".join(_PACKERS.findall(question)))


def answer(turn: Turn, file: str = "shop.yaml") -> str | list[Call]:
    """
    Check the shop, explain it, then run it once for each number of packers.

    Args:
        turn (Turn): The user's question and the results so far.
        file (str): The model of the shop.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    packers = packers_in(turn.question)
    if not packers:
        return _HELP
    if turn.result("check") is None:
        return [Call("check", {"files": [file]})]
    if turn.result("explain") is None:
        return [Call("explain", {"source": file})]
    runs: list[Any] = [part.content for part in turn.results if part.tool_name == "run"]
    if len(runs) < len(packers):
        arguments = {
            "file": file,
            "until": "3600",
            "seed": 7,
            "variables": {"PACKERS": packers[len(runs)]},
        }
        return [Call("run", arguments)]
    waits = [f"{run.mean_wait:.2f} seconds with {run.packers} packers" for run in runs]
    return f"An order waits {', '.join(waits)}."
