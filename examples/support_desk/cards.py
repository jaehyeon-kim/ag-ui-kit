"""The cards of the Support Desk, which the web page and the terminal both use."""

import base64
from pathlib import Path
from typing import Any, Literal

import database
from ag_ui_kit import (
    Actions,
    BarChart,
    Button,
    Card,
    Carousel,
    ComponentRegistry,
    Divider,
    Gallery,
    Header,
    Image,
    Markdown,
    Metric,
    Metrics,
    PasswordInput,
    Picture,
    Rating,
    Section,
    Table,
    TagsInput,
    Text,
    Timeline,
    TimelineEvent,
)

BadgeLook = Literal["muted", "info", "success", "warning", "danger"]
cards = ComponentRegistry()
_BADGES: dict[str, BadgeLook] = {
    "being packed": "info",
    "on its way": "info",
    "late": "warning",
    "delivered": "success",
    "cancelled": "muted",
}


# --8<-- [start:orders]
@cards.tool("my_orders")
def my_orders(orders: list[dict[str, Any]]) -> Card:
    """
    Show the orders that have not arrived.

    Args:
        orders (list[dict[str, Any]]): The result of `my_orders`.

    Returns:
        Card: The table, or a line that says that everything has arrived.
    """
    if not orders:
        return Card(widgets=[Text(text="All your orders have arrived.")])
    rows = [order | {"status": status_of(order)} for order in orders]
    columns = {"item": "Item", "ordered": "Ordered", "status": "Status"}
    return Card(
        widgets=[
            Header(text="On the way to you"),
            Table.from_records(rows, columns=columns, badges=_BADGES),
        ]
    )


def status_of(order: dict[str, Any]) -> str:
    """
    Say how far an order is, in one word where the customer has to wait.

    Args:
        order (dict[str, Any]): The order.

    Returns:
        str: The status, or `late`.
    """
    return "late" if order["is_late"] else str(order["status"])


# --8<-- [end:orders]


# --8<-- [start:order]
@cards.tool("get_order")
@cards.tool("add_photos")
@cards.tool("cancel_order")
@cards.tool("refund_order")
@cards.tool("swap_order")
def order(details: dict[str, Any] | str) -> Card | None:
    """
    Show the way of an order, with the customer's photos and what can still be done.

    Args:
        details (dict[str, Any] | str): The order, or why there is none.

    Returns:
        Card | None: The order.
    """
    if not isinstance(details, dict):
        return None
    number = details["id"]
    steps = [("ordered", "Ordered"), ("packed", "Sent"), ("delivered", "Delivered")]
    events = [
        TimelineEvent(time=details[step], title=title, style="success")
        for step, title in steps
        if details[step]
    ]
    if details["status"] == "cancelled":
        events.append(TimelineEvent(time="Now", title="Cancelled", style="muted"))
    if details["swapped_for"]:
        text = f"A {details['swapped_for'].lower()} is on its way to you"
        events.append(TimelineEvent(time="Now", title=text, style="info"))
    if more := details["swap_costs"]:
        text = f"You {'pay' if more > 0 else 'get back'} ${abs(more):.2f}"
        events.append(TimelineEvent(time="Now", title=text, style="info"))
    if details["refunded"]:
        paid = f"${details['refunded']:.2f} is on its way to you"
        events.append(TimelineEvent(time="Now", title=paid, style="info"))
    parts: list[Any] = [
        Header(text=details["item"], subtitle=f"Order {number}"),
        Timeline(events=events),
    ]
    if photos := _photos(number):
        parts.append(photos)
    if not database.cancel_problem(details):
        value = f"Please cancel order {number}."
        parts.append(
            Actions(items=[Button(id="cancel", label="Cancel the order", value=value)])
        )
    return Card(widgets=parts)


def _photos(number: int) -> Image | Gallery | None:
    """Put the photos of the database into the card itself."""
    pictures = [
        Picture(
            url=f"data:{type_};base64,{base64.b64encode(data).decode()}",
            alt=f"Your photo {place} of order {number}",
        )
        for place, (type_, data) in enumerate(database.read_photos(number), start=1)
    ]
    if len(pictures) > 1:
        return Gallery(images=pictures)
    return Image(url=pictures[0].url, alt=pictures[0].alt) if pictures else None


# --8<-- [end:order]


# --8<-- [start:approval]
@cards.approval("cancel_order")
def approve(arguments: dict[str, Any]) -> Card:
    """
    Ask the customer before an order is cancelled.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The question, above the two buttons that ag-ui-kit adds.
    """
    number = arguments["order_id"]
    # The agent has checked that the order belongs to the customer
    title = f"Cancel the {database.item_of(number).lower()}?"
    return Card(
        widgets=[
            Header(text=title, subtitle=f"Order {number}"),
            Text(text="You get the whole price back."),
        ]
    )


@cards.approval("swap_order")
def approve_swap(arguments: dict[str, Any]) -> Card:
    """
    Ask the customer before an item is swapped, with the difference in the price.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The question.
    """
    prices = {p["item"].casefold(): p["price"] for p in database.products()}
    number, new = arguments["order_id"], str(arguments["item"]).strip()
    old = database.item_of(number)
    # The agent has checked that the shop has the new item
    more = prices[new.casefold()] - prices[old.casefold()]
    text = f"You {'pay' if more > 0 else 'get back'} ${abs(more):.2f}."
    return Card(
        widgets=[
            Header(
                text=f"Swap the {old.lower()} for a {new.lower()}?",
                subtitle=f"Order {number}",
            ),
            Text(text=text if more else "The price is the same."),
        ]
    )


# --8<-- [end:approval]


# --8<-- [start:products]
PHOTOS = Path(__file__).parent / "photos"


@cards.tool("show_products")
def products(result: dict[str, Any] | str) -> Card | None:
    """
    Show the items of the shop in a carousel, each with a button that chooses it.

    Args:
        result (dict[str, Any] | str): The order and the items, or why there are none.

    Returns:
        Card | None: The carousel.
    """
    if not isinstance(result, dict):
        return None
    number = result["order"]["id"]
    slides: list[list[Any]] = []
    for product in result["products"]:
        name = product["item"]
        file = PHOTOS / f"{name.lower().replace(' ', '-')}.png"
        picture = base64.b64encode(file.read_bytes()).decode()
        value = f"Please swap order {number} for the {name.lower()}."
        slides.append(
            [
                Image(url=f"data:image/png;base64,{picture}", alt=name),
                Section(title=name, text=f"${product['price']:.2f}"),
                Button(id=file.stem, label="Choose", value=value),
            ]
        )
    title = f"Instead of the {result['order']['item'].lower()}"
    return Card(widgets=[Header(text=title), Carousel(slides=slides)])


# --8<-- [end:products]


# --8<-- [start:rules]
@cards.tool("return_rules")
def rules(result: dict[str, Any]) -> Card:
    """
    Show the rules for returns, and the orders of the customer that they still cover.

    Args:
        result (dict[str, Any]): The result of `return_rules`.

    Returns:
        Card: The rules, a line, and a button for each order.
    """
    parts: list[Any] = [
        Header(text="Returns"),
        Markdown(text=result["rules"]),
        Divider(),
    ]
    if not result["orders"]:
        parts.append(Text(text="You have no order that can go back."))
    for order in result["orders"]:
        text = f"Order {order['id']}, delivered {order['delivered']}"
        value = f"I want to send back order {order['id']}."
        button = Button(id=f"return-{order['id']}", label="Send back", value=value)
        parts += [Section(title=order["item"], text=text), button]
    return Card(widgets=parts)


# --8<-- [end:rules]


# --8<-- [start:forms]
@cards.tool("voucher_form")
def voucher(_: str) -> Card:
    """
    Ask for the code of a voucher, which goes to the shop and not to the model.

    Args:
        _ (str): The result of `voucher_form`, which holds nothing to show.

    Returns:
        Card: The box and its button.
    """
    return Card(
        widgets=[
            Header(text="Add a voucher"),
            PasswordInput(id="code", label="Code of the voucher", required=True),
            Button(id="add-voucher", label="Add", style="primary"),
        ]
    )


@cards.tool("review_form")
def review(details: dict[str, Any] | str) -> Card | None:
    """
    Ask how a delivery was.

    Args:
        details (dict[str, Any] | str): The order, or why there is none.

    Returns:
        Card | None: The stars, a box for a few words, and the button.
    """
    if not isinstance(details, dict):
        return None
    return Card(
        widgets=[
            Header(text="How was the delivery?", subtitle=details["item"]),
            Rating(id="stars", label="Your stars", required=True),
            TagsInput(id="words", label="What stood out?", placeholder="fast, careful"),
            Button(
                id="send-review", label="Send", style="primary", value=details["id"]
            ),
        ]
    )


# --8<-- [end:forms]


# --8<-- [start:spending]
@cards.tool("my_spending")
def spending(result: dict[str, Any]) -> Card:
    """
    Show what the customer has spent.

    Args:
        result (dict[str, Any]): The result of `my_spending`.

    Returns:
        Card: The sum, and a bar for each item.
    """
    figures = [
        Metric(label="Spent", value=f"${result['spent']:.2f}"),
        Metric(label="Orders", value=result["orders"]),
    ]
    if result["refunded"]:
        figures.append(Metric(label="Paid back", value=f"${result['refunded']:.2f}"))
    parts: list[Any] = [Header(text="Your orders so far"), Metrics(items=figures)]
    if result["items"]:
        parts.append(
            BarChart.from_records(
                result["items"], labels="item", series={"spent": "Spent"}, unit="$"
            )
        )
    return Card(widgets=parts)


# --8<-- [end:spending]
