"""The cards of the Support Desk, which the web page and the terminal both use."""

import base64
from typing import Any, Literal

from ag_ui_kit import (
    Actions,
    BarChart,
    Button,
    Card,
    Columns,
    ComponentRegistry,
    Fields,
    Header,
    Image,
    Metric,
    Metrics,
    Series,
    Table,
)
from examples.support_desk import database

BadgeLook = Literal["muted", "info", "success", "warning", "danger"]
cards = ComponentRegistry()
_BADGES: dict[str, BadgeLook] = {
    "late": "warning",
    "cancelled": "muted",
    "delivered": "success",
}


# --8<-- [start:late]
@cards.tool("late_orders")
def late_orders(orders: list[dict[str, Any]]) -> Card:
    """
    Show the late orders as figures, a chart and a table.

    Args:
        orders (list[dict[str, Any]]): The result of `late_orders`.

    Returns:
        Card: The figures, the chart and the table.
    """
    if not orders:
        return Card(widgets=[Header(text="No order is late")])
    worth = sum(order["price"] for order in orders)
    return Card(
        widgets=[
            Header(text="Late orders"),
            Metrics(
                items=[
                    Metric(label="Orders", value=len(orders)),
                    Metric(label="Worth", value=f"{worth:.2f} €"),
                ]
            ),
            BarChart(
                title="Days since the order",
                labels=[str(order["id"]) for order in orders],
                series=[
                    Series(name="Days", values=[o["days_since_order"] for o in orders])
                ],
                horizontal=True,
            ),
            _table(orders),
        ]
    )


def _table(orders: list[dict[str, Any]]) -> Table:
    """Show orders as rows."""
    rows = [order | {"price": f"{order['price']:.2f} €"} for order in orders]
    columns = {
        "id": "Order",
        "customer": "Customer",
        "item": "Item",
        "price": "Price",
        "status": "Status",
    }
    return Table.from_records(rows, columns=columns, badges=_BADGES)


# --8<-- [end:late]


@cards.tool("find_orders")
def found_orders(orders: list[dict[str, Any]]) -> Card:
    """
    Show the orders of a customer.

    Args:
        orders (list[dict[str, Any]]): The result of `find_orders`.

    Returns:
        Card: The table, or a line that says that there is none.
    """
    if not orders:
        return Card(widgets=[Header(text="No customer with this name")])
    names = dict.fromkeys(order["customer"] for order in orders)
    return Card(widgets=[Header(text=", ".join(names)), _table(orders)])


# --8<-- [start:order]
@cards.tool("get_order")
@cards.tool("add_photo")
@cards.tool("cancel_order")
@cards.tool("refund_order")
def order(details: dict[str, Any] | str) -> Card | None:
    """
    Show an order with its photo, and buttons for what can be done with it.

    Args:
        details (dict[str, Any] | str): The order, or why there is none.

    Returns:
        Card | None: The order.
    """
    if isinstance(details, str):
        return None
    number, status = details["id"], details["status"]
    fields = Fields.from_mapping(
        {
            "Customer": details["customer"],
            "Email": details["email"],
            "Price": f"{details['price']:.2f} €",
            "Refunded": f"{details['refunded']:.2f} €",
            "Status": status,
        }
    )
    photo = _photo(number)
    parts: list[Any] = (
        [fields] if photo is None else [Columns(columns=[[fields], [photo]])]
    )
    buttons: list[Any] = []
    if details["refunded"] < details["price"]:
        value = f"Refund order {number}."
        buttons.append(Button(id="refund", label="Refund", value=value))
    if status not in ("delivered", "cancelled"):
        value = f"Cancel order {number}."
        buttons.append(Button(id="cancel", label="Cancel the order", value=value))
    if buttons:
        parts.append(Actions(items=buttons))
    title = Header(text=f"Order {number}", subtitle=details["item"])
    return Card(widgets=[title, *parts])


def _photo(number: int) -> Image | None:
    """Put the photo of the database into the card itself."""
    if (found := database.read_photo(number)) is None:
        return None
    type_, data = found
    return Image(
        url=f"data:{type_};base64,{base64.b64encode(data).decode()}",
        alt=f"What the customer of order {number} sent",
        caption="Photo of the customer",
    )


# --8<-- [end:order]


# --8<-- [start:approval]
@cards.approval("refund_order")
@cards.approval("cancel_order")
def approve(arguments: dict[str, Any]) -> Card:
    """
    Show what the database says of the order that a call would change.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The order, and the amount of a refund.
    """
    number = arguments["order_id"]
    details = database.read_order(number)
    shown = {"Order": number}
    if details is not None:
        shown |= {"Customer": details["customer"], "Item": details["item"]}
    if "amount" not in arguments:
        return Card(
            widgets=[Header(text="Cancel this order?"), Fields.from_mapping(shown)]
        )
    shown |= {"Amount": f"{arguments['amount']:.2f} €", "Reason": arguments["reason"]}
    return Card(widgets=[Header(text="Pay this back?"), Fields.from_mapping(shown)])


# --8<-- [end:approval]
