"""Runs an example on both channels, and returns what each one shows.

A `Chat` posts the user's question to the example's endpoint through the client of
ag-ui-kit, without a network: httpx calls the Starlette app in the same process.
"""

from types import ModuleType
from typing import Any

import httpx

from ag_ui_kit import Button, ChatSession, HttpAgent, Interaction, Table
from ag_ui_kit.client.items import ApprovalItem, Item, ToolItem


def session_of(agent: ModuleType, cards: ModuleType) -> ChatSession:
    """
    Open a chat with an example.

    Args:
        agent (ModuleType): The example's `agent.py`, which holds the Starlette app.
        cards (ModuleType): The example's `cards.py`.

    Returns:
        ChatSession: The chat, with the cards of the example.
    """
    transport = httpx.ASGITransport(agent.app)
    return ChatSession(
        HttpAgent("http://agent/", transport=transport), cards=cards.cards
    )


async def answer(session: ChatSession, approve: bool) -> None:
    """
    Press Approve or Deny on the open approval.

    Args:
        session (ChatSession): The chat, which waits for the user.
        approve (bool): True to press Approve.
    """
    item = next(
        i for i in session.items if isinstance(i, ApprovalItem) and i.status == "open"
    )
    label = "Approve" if approve else "Deny"
    assert item.card is not None
    button = next(
        b for b in item.card.actions() if isinstance(b, Button) and b.label == label
    )
    await session.interact(
        Interaction(item_id=item.id, widget_id=button.id, value=button.value, values={})
    )


def tools(session: ChatSession, subagent: str = "") -> list[tuple[str, str]]:
    """
    List the tool calls of the agent, or of one of its sub-agents.

    Args:
        session (ChatSession): The chat.
        subagent (str): The id of the sub-agent.

    Returns:
        list[tuple[str, str]]: The name and the status of each call.
    """
    calls = [item for item in session.items if isinstance(item, ToolItem)]
    return [(call.name, call.status) for call in calls if call.subagent == subagent]


def rows(item: Item) -> list[list[Any]]:
    """
    Read the table of an item's card.

    Args:
        item (Item): An item whose card holds one table.

    Returns:
        list[list[Any]]: The rows of the table.
    """
    assert item.card is not None
    return next(w.rows for w in item.card.widgets if isinstance(w, Table))
