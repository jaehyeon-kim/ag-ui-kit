"""What the web page and the terminal of the Support Desk have in common."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg

import database
from ag_ui_kit import (
    AgUiKitError,
    Attachments,
    ChatSession,
    Interaction,
    Labels,
    Usage,
)
from ag_ui_kit.client.items import MessageItem
from cards import cards
from refund_form import a2ui

AGENT = os.environ.get("AGENT_URL", "http://127.0.0.1:8000")
USER = os.environ.get("SUPPORT_DESK_USER", "user")
# The customer behind each login. A shop reads this from its database
CUSTOMERS = {USER: os.environ.get("SUPPORT_DESK_CUSTOMER", "ana@example.com")}

# What both a model and a card can read. A photo of another type is refused
PHOTOS = ["image/png", "image/jpeg", "image/gif", "image/webp"]


@contextmanager
def _for_customers() -> Iterator[None]:
    """Show a sentence in place of the text of an error of the database."""
    try:
        yield
    except psycopg.Error as error:
        print(f"The database failed: {error}")
        text = "Something went wrong on our side. Please try again."
        # The chat shows the text of this error as it is
        raise AgUiKitError(text) from error


# --8<-- [start:handlers]
def rated(message: MessageItem, session: ChatSession) -> None:
    """
    Keep a rating and its comment, with the run that wrote the answer.

    Args:
        message (MessageItem): The answer.
        session (ChatSession): The chat.
    """
    with _for_customers():
        database.rate(
            message.id, message.run_id, session.user, message.rating, message.comment
        )


def used(usage: Usage, session: ChatSession) -> None:
    """
    Add the tokens of a run to those of its user.

    Args:
        usage (Usage): The tokens of the run.
        session (ChatSession): The chat.
    """
    with _for_customers():
        database.count_tokens(session.user, usage.total_tokens or 0)


# --8<-- [end:handlers]


# --8<-- [start:actions]
async def add_voucher(interaction: Interaction, session: ChatSession) -> None:
    """
    Add a voucher to the credit of the customer. The model never sees the code.

    Args:
        interaction (Interaction): The click, with the code.
        session (ChatSession): The chat.
    """
    code = interaction.values["code"]
    try:
        with _for_customers():
            dollars = database.redeem(CUSTOMERS[session.user], code)
    except ValueError as error:
        await session.send(f"The shop refused my voucher: {error}")
        return
    await session.send(f"I added a voucher for ${dollars:.2f}.")


async def send_review(interaction: Interaction, session: ChatSession) -> None:
    """
    Keep the stars and the words for a delivery, then tell the agent.

    Args:
        interaction (Interaction): The click, with the answers.
        session (ChatSession): The chat.
    """
    stars, words = interaction.values["stars"], interaction.values["words"]
    with _for_customers():
        database.review(CUSTOMERS[session.user], interaction.value, stars, words)
    text = f": {', '.join(words)}" if words else ""
    await session.send(f"I gave the delivery {stars} of 5 stars{text}.")


# --8<-- [end:actions]


# --8<-- [start:options]
def suggest(session: ChatSession) -> list[str]:
    """
    Offer the most frequent questions until the customer has written.

    Args:
        session (ChatSession): The chat.

    Returns:
        list[str]: The messages to offer.
    """
    if session.messages:
        return []
    return [
        "Where is my order?",
        "Something is wrong with my order.",
        "How much have I spent?",
    ]


def options_for(user: str) -> dict[str, Any]:
    """
    Return the options of the chat of one customer.

    Args:
        user (str): The name that the customer has logged in with.

    Returns:
        dict[str, Any]: The options, for `web.chat` and `terminal.run`.
    """
    return {
        "title": "Support",
        "user": user,
        # The agent serves this customer only
        "headers": {"X-Customer": CUSTOMERS[user]},
        "cards": cards,
        "a2ui": a2ui,
        "actions": {"add-voucher": add_voucher, "send-review": send_review},
        "labels": Labels(
            welcome="Hi, how can we help?",
            approve="Yes, please",
            deny="No, thank you",
            approved="You confirmed this",
            tools={
                "my_orders": "Look up your orders",
                "refund_form": "Open the form",
                "refund_order": "Pay you back",
                "show_products": "Look for other items",
                "my_spending": "Add up your orders",
                "add_photos": "Keep your photos",
                "return_rules": "Read the rules for returns",
                "voucher_form": "Open the box for the code",
                "review_form": "Ask about the delivery",
                "cancel_order": "Cancel the order",
                "swap_order": "Swap the item",
                "get_order": "Look up the order",
            },
        ),
        "attachments": Attachments(types=PHOTOS, max_size=1_000_000, max_count=3),
        "on_rating": rated,
        "on_usage": used,
        "suggestions": suggest,
    }


# --8<-- [end:options]
