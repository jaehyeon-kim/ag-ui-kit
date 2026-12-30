"""Fixed answers of the agent in the Docker image, for its tests and its picture."""

import re

from scripted_model import Call, Turn


def answer(turn: Turn) -> str | list[Call]:
    """
    List the late orders, then cancel the one that the user names.

    Args:
        turn (Turn): The user's question and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    listed = turn.result("list_orders")
    if listed is None:
        return [Call("list_orders", {"status": "late"})]
    order = re.search(r"\b\d{4}\b", turn.question)
    if order is None:
        return f"I found {len(listed)} orders."
    if turn.denied("cancel_order"):
        return f"I left order {order[0]} as it is."
    cancelled = turn.result("cancel_order")
    if cancelled is None:
        return [Call("cancel_order", {"order_id": int(order[0])})]
    return str(cancelled)
