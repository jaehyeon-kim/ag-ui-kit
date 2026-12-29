"""The script of the Shop Assistant, for a run without a language model."""

import re

from examples.models import Call, Turn

_HELP = "Ask me which orders are late, or to cancel an order, such as 1042."
_FORM = (
    "Tell me why and when, such as: Return order {order}. Reason: Damaged. "
    "Pick-up: 2030-01-31."
)
_ANSWERS = re.compile(r"Reason: (.+?)\. Pick-up: ([\d-]+)\.(?: Note: (.*))?", re.DOTALL)


def answer(turn: Turn) -> str | list[Call]:
    """
    List the orders the user asks for, then cancel, return or show the one they name.

    Args:
        turn (Turn): The user's question and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    question = turn.question.lower()
    order = re.search(r"\b\d{4}\b", question)
    wants_list = "late" in question or "orders" in question
    if order and _ANSWERS.search(turn.question):
        # The note of the form may hold any word, such as "cancel"
        return _return(turn, int(order[0]))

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
    if order and "return" in question:
        return _return(turn, int(order[0]))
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


def _return(turn: Turn, order: int) -> str | list[Call]:
    """Show the form for a return, or book the return with the answers of the form."""
    answers = _ANSWERS.search(turn.question)
    if answers is None:
        if "not return" in turn.question:
            return f"I booked no return for order {order}."
        if turn.result("return_form") is not None:
            return "Please fill in the form."
        if "return_form" not in turn.tools:  # a chat without the cards of this example
            return _FORM.format(order=order)
        return [Call("return_form", {"order_id": order})]
    booked = turn.result("return_order")
    if booked is None:
        reason, pick_up, note = answers.groups(default="")
        arguments = {"reason": reason, "pick_up": pick_up, "note": note}
        return [Call("return_order", {"order_id": order, **arguments})]
    if isinstance(booked, str):  # why the tool booked nothing
        return booked
    return f"The carrier collects order {order} on {answers[2]}."
