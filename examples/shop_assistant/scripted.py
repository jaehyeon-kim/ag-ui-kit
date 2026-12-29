"""The script of the Shop Assistant, for a run without a language model."""

import re

from examples.models import Call, Turn

_HELP = "Ask me which orders are late, or to cancel an order, such as 1042."


def answer(turn: Turn) -> str | list[Call]:
    """
    List the orders the user asks for, then cancel the order the user names.

    Args:
        turn (Turn): The user's question and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    question = turn.question.lower()
    order = re.search(r"\b\d{4}\b", question)
    wants_list = "late" in question or "orders" in question

    listed = turn.result("list_orders")
    if wants_list and listed is None:
        return [Call("list_orders", {"status": "late"} if "late" in question else {})]
    if order and "cancel" in question:
        if turn.denied("cancel_order"):
            return f"I left order {order[0]} as it is."
        cancelled = turn.result("cancel_order")
        if cancelled is None:
            return [Call("cancel_order", {"order_id": int(order[0])})]
        return str(cancelled)
    if order:
        found = turn.result("get_order")
        if found is None:
            return [Call("get_order", {"order_id": int(order[0])})]
        if isinstance(found, str):  # why the tool has no order
            return found
        return f"Order {found.id} is for {found.customer} and is {found.status}."
    if listed is not None:
        return f"I found {len(listed)} orders."
    return _HELP
