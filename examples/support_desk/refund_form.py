"""The form for a damaged or wrong item: the card of the agent, and the functions that it calls.

The agent sends the card as A2UI. The functions run in the program of the chat.
"""

from typing import Any

import database
from ag_ui_kit import (
    A2UI,
    Button,
    Catalog,
    Checkbox,
    Header,
    Select,
    catalog_function,
)

SHOP = "https://shop.example.com/a2ui/v1"
_REASONS = ["Damaged", "Wrong item", "Does not fit"]


# --8<-- [start:functions]
@catalog_function
def money_back(price: float, choice: str) -> str:
    """Write a choice with what the customer gets back for it."""
    return (
        f"{choice.capitalize()} it and get ${price * database.SHARES[choice]:.2f} back"
    )


@catalog_function
def is_chosen(answer: str | bool | None) -> dict[str, Any]:
    """Tell whether the customer has chosen an answer, or ticked a box."""
    return {"valid": bool(answer), "message": "We need this answer."}


a2ui = A2UI(
    catalog=Catalog(
        widgets=[Header, Select, Checkbox, Button],
        functions=[money_back, is_chosen],
        id=SHOP,
    )
)
# --8<-- [end:functions]


# --8<-- [start:card]
def refund_card(order: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Describe the form for an order as A2UI.

    Args:
        order (dict[str, Any]): The order.

    Returns:
        list[dict[str, Any]]: The messages that draw the form.
    """
    reason, choice = {"@path": "/reason"}, {"@path": "/choice"}
    agreed = {"@path": "/agreed"}
    components = [
        {
            "id": "root",
            "component": "Card",
            "widgets": ["title", "reason", "choice", "rules", "send"],
        },
        {
            "id": "title",
            "component": "Header",
            "text": order["item"],
            "subtitle": f"Order {order['id']}, delivered {order['delivered']}",
        },
        {
            "id": "reason",
            "component": "Select",
            "label": "What is wrong?",
            "options": [{"label": reason, "value": reason} for reason in _REASONS],
            "look": "list",
            "value": reason,
            "@checks": [
                {"condition": {"@call": "is_chosen", "args": {"answer": reason}}}
            ],
        },
        {
            "id": "choice",
            "component": "Select",
            "label": "What would you like?",
            "options": [
                {
                    "label": {
                        "@call": "money_back",
                        "args": {"price": order["price"], "choice": key},
                    },
                    "value": key,
                }
                for key in database.SHARES
            ],
            "look": "list",
            "value": choice,
        },
        {
            "id": "rules",
            "component": "Checkbox",
            "label": "I agree to the rules for returns",
            "value": agreed,
            "@checks": [
                {"condition": {"@call": "is_chosen", "args": {"answer": agreed}}}
            ],
        },
        {
            "id": "send",
            "component": "Button",
            "label": "Send",
            "style": "primary",
            "action": {
                "event": {
                    "name": "refund",
                    "context": {
                        "order_id": order["id"],
                        "choice": choice,
                        "reason": reason,
                    },
                }
            },
        },
    ]
    surface = {"surfaceId": f"refund-{order['id']}"}
    data = {"reason": None, "choice": "return", "agreed": False}
    return [
        {"version": "1.0", "createSurface": {**surface, "catalogId": SHOP}},
        {"version": "1.0", "updateComponents": {**surface, "components": components}},
        {"version": "1.0", "updateDataModel": {**surface, "value": data}},
    ]


# --8<-- [end:card]
