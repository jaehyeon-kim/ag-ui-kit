"""Fixed answers of the Support Desk, for its tests and for a run without a model."""

import json
import re
from typing import Any

from examples.models import Call, Turn

_HELP = (
    "Ask me which orders are late, for the orders of a customer, or to refund or cancel "
    "an order, such as 1020. A photo with the number of an order is kept with it."
)
_EVENT = "A2UI user action:\n"


def answer(turn: Turn) -> str | list[Call]:
    """
    Choose the next tool, or answer in one sentence.

    Args:
        turn (Turn): The user's question and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    if _EVENT in turn.question:
        return _refund(turn)
    question = turn.question.lower()
    order = re.search(r"\b\d{4}\b", question)
    if order:
        return _order(turn, int(order[0]), question)
    if name := re.search(r"orders of ([\w ]+)", question):
        found = turn.result("find_orders")
        if found is None:
            return [Call("find_orders", {"customer": name[1].strip()})]
        return f"I found {len(found)} orders."
    if "late" in question:
        late = turn.result("late_orders")
        if late is None:
            return [Call("late_orders")]
        return f"{len(late)} orders are late."
    return _HELP


def _order(turn: Turn, order: int, question: str) -> str | list[Call]:
    """Do what the question asks of one order."""
    if "cancel" in question:
        if turn.denied("cancel_order"):
            return f"I left order {order} as it is."
        return _once(turn, "cancel_order", order, f"Order {order} is cancelled.")
    if "refund" in question:
        return _once(turn, "refund_form", order, "Fill in the form.")
    if turn.files:
        return _once(turn, "add_photo", order, f"The photo is with order {order}.")
    return _once(turn, "get_order", order, f"This is order {order}.")


def _once(turn: Turn, tool: str, order: int, answer: str) -> str | list[Call]:
    """Call a tool, and then say the answer, or why the tool refused."""
    result = turn.result(tool)
    if result is None:
        return [Call(tool, {"order_id": order})]
    return result if isinstance(result, str) else answer


def _refund(turn: Turn) -> str | list[Call]:
    """Ask for the refund that the form holds."""
    event: dict[str, Any] = json.loads(turn.question.partition(_EVENT)[2])
    values = event["context"]
    if turn.denied("refund_order"):
        return "I paid nothing back."
    result = turn.result("refund_order")
    if result is None:
        return [Call("refund_order", values)]
    if isinstance(result, str):
        return result
    return f"{result['customer']} gets {values['amount']:.2f} € back."
