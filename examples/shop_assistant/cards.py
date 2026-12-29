"""The cards and the form of the Shop Assistant, which the web page and the terminal both use."""

import base64
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from ag_ui_kit import (
    Actions,
    Button,
    Card,
    ChatSession,
    Columns,
    ComponentRegistry,
    DateInput,
    Fields,
    Header,
    Image,
    Input,
    Interaction,
    Option,
    Select,
    Table,
    Timeline,
    TimelineEvent,
    frontend_tool,
)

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


# --8<-- [start:order]
PHOTOS = Path(__file__).parent / "photos"


@cards.tool("return_order")
@cards.tool("get_order")
def order(details: dict[str, Any] | str) -> Card | None:
    """
    Show what happened to an order, with the photo of the customer if there is one.

    Args:
        details (dict[str, Any] | str): The order with its history, or why there is none.

    Returns:
        Card | None: A timeline, a photo, and a button to return a delivered order.
    """
    if isinstance(details, str):
        return None
    number, status = details["id"], details["status"]
    events = [
        TimelineEvent(
            time=event["time"],
            title=event["title"],
            text=event["text"],
            style="warning" if event["is_problem"] else "normal",
        )
        for event in details["history"]
    ]
    columns: list[list[Any]] = [[Timeline(events=events)]]
    photo = PHOTOS / f"{number}.png"
    if photo.exists():
        columns.append([_photo(photo)])
    widgets: list[Any] = [
        Header(
            text=f"Order {number}",
            subtitle=f"{details['item']} for {details['customer']}, {status}",
        ),
        Columns(columns=columns),
    ]
    if status == "delivered":
        value = f"Return order {number}."
        widgets.append(Button(id="return", label="Return this order", value=value))
    return Card(widgets=widgets)


def _photo(file: Path) -> Image:
    """Put a picture of this computer into the card itself."""
    data = base64.b64encode(file.read_bytes()).decode()
    return Image(
        url=f"data:image/png;base64,{data}",
        alt="A parcel with a hole in one corner",
        caption="Photo of the customer",
    )


# --8<-- [end:order]


# --8<-- [start:form]
@frontend_tool
def return_form(order_id: int) -> dict[str, int]:
    """Show the user a form for the return of an order. The next message has the answers."""
    return {"order_id": order_id}


@cards.tool("return_form")
def form(result: dict[str, int]) -> Card:
    """
    Ask for what the carrier needs. Send checks the boxes, and Cancel does not.

    Args:
        result (dict[str, int]): The result of `return_form`.

    Returns:
        Card: The boxes and the two buttons.
    """
    number = result["order_id"]
    tomorrow = str(date.today() + timedelta(days=1))
    reasons = ["Damaged", "Wrong item", "Not needed"]
    return Card(
        widgets=[
            Header(text=f"Return order {number}"),
            Select(
                id="reason",
                label="Reason",
                options=[Option(label=reason, value=reason) for reason in reasons],
                look="list",
                required=True,
            ),
            DateInput(
                id="day",
                label="Day of the pick-up",
                value=tomorrow,
                min=tomorrow,
                required=True,
            ),
            Input(id="note", label="What happened?", placeholder="The lid is broken"),
            Actions(
                items=[
                    Button(
                        id="send-return",
                        label="Book the return",
                        style="primary",
                        value=number,
                    ),
                    Button(
                        id="cancel-return",
                        label="Cancel",
                        value=f"Do not return order {number}.",
                        checks=False,
                    ),
                ]
            ),
        ]
    )


# --8<-- [end:form]


# --8<-- [start:send]
async def send_return(interaction: Interaction, session: ChatSession) -> None:
    """
    Send the answers of the form as a message of the user.

    Args:
        interaction (Interaction): The click, with the answers by the ids of the boxes.
        session (ChatSession): The chat.
    """
    answers = interaction.values
    text = (
        f"Return order {interaction.value}. Reason: {answers['reason']}. "
        f"Pick-up: {answers['day']}."
    )
    note = f" Note: {answers['note']}" if answers["note"] else ""
    await session.send(text + note)


tools = [return_form]
actions = {"send-return": send_return}
# --8<-- [end:send]
