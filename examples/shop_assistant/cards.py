"""The cards of the Shop Assistant, which the web page and the terminal both use."""

from typing import Any

from ag_ui_kit import Card, ComponentRegistry, Fields, Header, Table

cards = ComponentRegistry()


# --8<-- [start:orders]
@cards.state("/orders")
def orders(rows: list[dict[str, Any]]) -> Card:
    """
    Show the orders of the agent's state as a table.

    Args:
        rows (list[dict[str, Any]]): The orders.

    Returns:
        Card: A header and the table.
    """
    late = sum(row["status"] == "late" for row in rows)
    columns = {
        "id": "Order",
        "customer": "Customer",
        "item": "Item",
        "days_late": "Days late",
        "status": "Status",
    }
    return Card(
        widgets=[
            Header(text="Orders", subtitle=f"{late} late"),
            Table.from_records(
                rows,
                columns=columns,
                badges={"late": "warning", "cancelled": "muted"},
            ),
        ]
    )


# --8<-- [end:orders]


# --8<-- [start:approval]
@cards.approval("cancel_order")
def cancel_order(arguments: dict[str, Any]) -> Card:
    """
    Ask before an order is cancelled. ag-ui-kit adds the buttons Approve and Deny.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The order that would be cancelled.
    """
    return Card(
        widgets=[
            Header(text="Cancel this order?"),
            Fields.from_mapping(arguments, labels={"order_id": "Order"}),
        ]
    )


# --8<-- [end:approval]
