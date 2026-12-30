"""The refund form: the card of the agent, and the Python functions that it calls.

The agent sends the card as A2UI. The functions run in the program of the chat.
"""

from typing import Any

from ag_ui_kit import (
    A2UI,
    Actions,
    Button,
    Catalog,
    Header,
    Metrics,
    NumberInput,
    Select,
    catalog_function,
)
from examples.support_desk import database

DESK = "https://desk.example.com/a2ui/v1"
_REASONS = ["Late", "Damaged", "Wrong item"]


# --8<-- [start:functions]
@catalog_function
def left_to_refund(order_id: int) -> str:
    """Return what can still be paid back for an order."""
    order = database.read_order(order_id)
    return "" if order is None else f"{order['price'] - order['refunded']:.2f} €"


@catalog_function
def may_refund(order_id: int, amount: float | None) -> dict[str, Any]:
    """Tell whether an amount can be paid back, and why not."""
    problem = database.refund_problem(database.read_order(order_id), amount or 0)
    return {"valid": not problem, "message": problem}


@catalog_function(needs_click=True)
def preview_message(order_id: int, amount: float | None, reason: str) -> str:
    """Write the message that the customer gets."""
    order = database.read_order(order_id)
    if order is None or database.refund_problem(order, amount or 0):
        return "Enter an amount that can be paid back."
    return (
        f"Dear {order['customer']}, we pay back {amount:.2f} € for your "
        f"{order['item'].lower()}. Reason: {reason.lower()}."
    )


a2ui = A2UI(
    catalog=Catalog(
        widgets=[Header, Metrics, NumberInput, Select, Actions, Button],
        functions=[left_to_refund, may_refund, preview_message],
        id=DESK,
    )
)
# --8<-- [end:functions]


# --8<-- [start:card]
def refund_card(order: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Describe the refund form of an order as A2UI.

    Args:
        order (dict[str, Any]): The order.

    Returns:
        list[dict[str, Any]]: The messages that draw the form.
    """
    number = order["id"]
    amount, reason = {"@path": "/amount"}, {"@path": "/reason"}
    answers = {"order_id": number, "amount": amount, "reason": reason}
    components = [
        {
            "id": "root",
            "component": "Card",
            "widgets": ["title", "left", "amount", "reason", "preview", "send"],
        },
        {
            "id": "title",
            "component": "Header",
            "text": f"Refund order {number}",
            "subtitle": f"{order['item']} for {order['customer']}",
        },
        {
            "id": "left",
            "component": "Metrics",
            "items": [
                {
                    "label": "Can be paid back",
                    "value": {"@call": "left_to_refund", "args": {"order_id": number}},
                }
            ],
        },
        {
            "id": "amount",
            "component": "NumberInput",
            "label": "Amount in €",
            "value": amount,
            "@checks": [
                {
                    "condition": {
                        "@call": "may_refund",
                        "args": {"order_id": number, "amount": amount},
                    }
                }
            ],
        },
        {
            "id": "reason",
            "component": "Select",
            "label": "Reason",
            "options": [{"label": reason, "value": reason} for reason in _REASONS],
            "look": "list",
            "value": reason,
        },
        {
            "id": "preview",
            "component": "Button",
            "label": "Preview the message",
            "action": {"functionCall": {"@call": "preview_message", "args": answers}},
        },
        {
            "id": "send",
            "component": "Button",
            "label": "Pay back",
            "style": "primary",
            "action": {"event": {"name": "refund", "context": answers}},
        },
    ]
    surface = {"surfaceId": f"refund-{number}"}
    first = "Late" if order["status"] == "late" else "Damaged"
    data = {"amount": order["price"] - order["refunded"], "reason": first}
    return [
        {"version": "1.0", "createSurface": {**surface, "catalogId": DESK}},
        {"version": "1.0", "updateComponents": {**surface, "components": components}},
        {"version": "1.0", "updateDataModel": {**surface, "value": data}},
    ]


# --8<-- [end:card]
