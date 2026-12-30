"""Fixed answers of Delivery Dispatch, for its tests."""

import re
from typing import Any

from scripted_model import Call, Turn

_TOMORROW = "2026-12-04"


def answer(turn: Turn) -> str | list[Call]:
    """
    Choose the next tool, or answer the dispatcher.

    Args:
        turn (Turn): The dispatcher's message and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    question = turn.question
    number = re.search(r"van (\d)", question.lower())
    van = int(number[1]) if number else 0
    if question.startswith("Book "):
        return _book(turn)
    if question.startswith("Move the stops"):
        return _move(turn, van)
    if question.startswith("Show me the delivery of "):
        name = question.partition(" of ")[2]
        return _once(turn, "show_delivery", {"customer": name}, "Here it is.")
    if "take" in question:
        return _once(turn, "find_vans", {"broken_van": van}, "Four vans can help.")
    if "Where is" in question:
        return _once(turn, "show_van", {"van": van}, "It waits for the workshop.")
    if "Miller" in question:
        form = {"customer": "Miller", "day": _TOMORROW, "time": "14:00"}
        return _once(turn, "move_form", form, "Please check the day and the time.")
    if "drivers" in question:
        return _once(
            turn, "compare_drivers", {}, "Chloe Bennett is on time most often."
        )
    if "behind" in question:
        return _once(turn, "show_delays", {}, "Yes, the delays grow since 09:30.")
    if "late" in question:
        late = turn.result("late_deliveries")
        return [Call("late_deliveries")] if late is None else str(late["say"])
    for name in ("bakery", "clinic"):
        if name in question:
            return _once(turn, "show_delivery", {"customer": name}, "Here it is.")
    return "You are welcome."


def _once(turn: Turn, tool: str, given: dict[str, Any], text: str) -> str | list[Call]:
    """Call a tool, and then say the answer."""
    return [Call(tool, given)] if turn.result(tool) is None else text


def _move(turn: Turn, van: int) -> str | list[Call]:
    if turn.denied("move_stops"):
        return "All right, nothing has changed."
    to_van = re.search(r"to van (\d)", turn.question)
    given = {"from_van": van, "to_van": int(to_van[1]) if to_van else "plan"}
    return _once(turn, "move_stops", given, "Done. The drivers have the new stops.")


def _book(turn: Turn) -> str | list[Call]:
    if turn.denied("move_delivery"):
        return "All right, nothing has changed."
    found = re.match(
        r"Book (.+) for (\S+) at (\d\d:\d\d)\.(?: Note: (.*))?", turn.question
    )
    assert found is not None, turn.question
    names = ("customer", "day", "time", "note")
    given = dict(zip(names, found.groups(default=""), strict=True))
    return _once(turn, "move_delivery", given, "Done. The delivery has its new time.")


SCRIPTS = {"agent": answer}
"""The script of each agent, by its name in `agent.py`."""
