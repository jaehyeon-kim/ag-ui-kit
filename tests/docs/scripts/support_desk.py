"""Fixed answers of the Support Desk, for its tests."""

import json
import re
from typing import Any

from scripted_model import Call, Turn

import database  # type: ignore[import-not-found]  # Of the example

CUSTOMER = "ana@example.com"
_HELP = (
    "I can look up your orders, cancel one that is still being packed, or help when "
    "something arrived damaged. What happened?"
)
_EVENT = "A2UI user action:\n"
_WRONG = ("hole", "crushed", "damaged", "broken", "wrong item", "refund")


def answer(turn: Turn) -> str | list[Call]:
    """
    Choose the next tool, or answer the customer.

    Args:
        turn (Turn): The customer's message and the results so far.

    Returns:
        str | list[Call]: The next tool to call, or the text that ends the turn.
    """
    if _EVENT in turn.question:
        return _refund(turn)
    question = turn.question.lower()
    if "spent" in question:
        spent = turn.result("my_spending")
        if spent is None:
            return [Call("my_spending")]
        return f"You have spent ${spent['spent']:.2f} with us. Thank you!"
    if "swap" in question:
        return _swap(turn, question)
    if "returns work" in question:
        return _plain(turn, "return_rules", "You can send both scarves back.")
    if question.startswith("i have a voucher"):
        return _plain(turn, "voucher_form", "Please type the code into the box above.")
    if "voucher" in question or "stars" in question:
        return "Thank you!" if "refused" not in question else "I am sorry about that."
    if "thank you" in question:
        order = _find(question, "delivered")
        return _once(turn, "review_form", order or 0, "I am glad to hear that.")
    if "cancel" in question:
        return _cancel(turn, _find(question, "being packed"))
    if turn.files or any(word in question for word in _WRONG):
        return _put_right(turn, _find(question, "delivered"))
    if number := re.search(r"\b\d{4}\b", question):
        return _once(turn, "get_order", int(number[0]), "Here is your order.")
    if "where" in question or "arrive" in question:
        found = turn.result("my_orders")
        if found is None:
            return [Call("my_orders")]
        if late := [order["item"].lower() for order in found if order["is_late"]]:
            return f"Your {late[0]} has left the shop, but it is late. I am sorry about the wait."
        return "Everything is on time."
    return _HELP


def _find(question: str, status: str) -> int | None:
    """Find the order that the customer means: by its number, its item, or the newest."""
    if number := re.search(r"\b\d{4}\b", question):
        return int(number[0])
    orders = [o for o in database.orders_of(CUSTOMER) if o["status"] == status]
    named = [o for o in orders if o["item"].lower().split()[-1] in question]
    return next((order["id"] for order in named or orders), None)


def _cancel(turn: Turn, order: int | None) -> str | list[Call]:
    if order is None and not turn.results:
        return (
            "I am sorry, your orders have all left the shop, so none can be cancelled."
        )
    if turn.denied("cancel_order"):
        return "All right, nothing changes."
    result = turn.result("cancel_order")
    if result is None:
        return [Call("cancel_order", {"order_id": order})]
    if isinstance(result, str):
        return result
    return f"Done. You get ${result['refunded']:.2f} back in the next days."


def _swap(turn: Turn, question: str) -> str | list[Call]:
    chosen = re.search(r"for the ([a-z ]+)\.", question)
    if chosen is None:
        order = _find(question, "delivered")
        return _once(turn, "show_products", order or 0, "Of course. Which one is it?")
    if turn.denied("swap_order"):
        return "All right, nothing changes."
    result = turn.result("swap_order")
    if result is None:
        item = chosen[1].capitalize()
        return [Call("swap_order", {"order_id": _find(question, ""), "item": item})]
    if isinstance(result, str):
        return result
    return f"Done. Your {result['swapped_for'].lower()} leaves the shop tomorrow."


def _put_right(turn: Turn, order: int | None) -> str | list[Call]:
    if order is None:
        return _HELP
    if turn.files and turn.result("add_photos") is None:
        return [Call("add_photos", {"order_id": order})]
    text = (
        "I am sorry about that. Tell me what you would like, and I will put it right."
    )
    return _once(turn, "refund_form", order, text)


def _plain(turn: Turn, tool: str, answer: str) -> str | list[Call]:
    """Call a tool that takes nothing, and then say the answer."""
    return [Call(tool)] if turn.result(tool) is None else answer


def _once(turn: Turn, tool: str, order: int, answer: str) -> str | list[Call]:
    """Call a tool, and then say the answer, or why the tool refused."""
    result = turn.result(tool)
    if result is None:
        return [Call(tool, {"order_id": order})]
    return result if isinstance(result, str) else answer


def _refund(turn: Turn) -> str | list[Call]:
    """Pay back what the form says."""
    event: dict[str, Any] = json.loads(turn.question.partition(_EVENT)[2])
    result = turn.result("refund_order")
    if result is None:
        return [Call("refund_order")]
    if isinstance(result, str):
        return result
    if event["context"]["choice"] == "keep":
        return "Thank you. The money is on its way, and the item is yours."
    return "Thank you. The money is on its way, and a label for the parcel is in your email."


SCRIPTS = {"agent": answer}
"""The script of each agent, by its name in `agent.py`."""
