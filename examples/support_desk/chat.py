"""What the web page and the terminal of the Support Desk have in common."""

import os
from typing import Any

from ag_ui_kit import (
    Attachments,
    Card,
    ChatSession,
    ConversationStore,
    Option,
    Select,
    Usage,
)
from ag_ui_kit.client.items import MessageItem
from examples.support_desk import database
from examples.support_desk.cards import cards
from examples.support_desk.refund_form import a2ui

AGENT = "http://127.0.0.1:8000"
USER = os.environ.get("SUPPORT_DESK_USER", "user")

# --8<-- [start:settings]
settings = Card(
    widgets=[
        Select(
            id="model",
            label="Model",
            options=[
                Option(label="Fast", value="fast"),
                Option(label="Thorough", value="thorough"),
            ],
            value="fast",
            look="list",
        )
    ]
)
# --8<-- [end:settings]


# --8<-- [start:handlers]
def rated(message: MessageItem, session: ChatSession) -> None:
    """
    Keep a rating and its comment, with the run that wrote the answer.

    Args:
        message (MessageItem): The answer.
        session (ChatSession): The chat.
    """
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
    database.count_tokens(session.user, usage.total_tokens or 0)


# --8<-- [end:handlers]

# --8<-- [start:options]
options: dict[str, Any] = {
    "title": "Support Desk",
    "cards": cards,
    "a2ui": a2ui,
    "settings": settings,
    "attachments": Attachments(types=["image/*"], max_size=1_000_000, max_count=1),
    "conversations": ConversationStore("support_desk.db", keep_days=90),
    "on_rating": rated,
    "on_usage": used,
    "show_usage": True,
    "suggestions": ["Which orders are late?", "Show the orders of Ana Souza."],
}
# --8<-- [end:options]
