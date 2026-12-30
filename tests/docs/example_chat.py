"""Runs an example on both channels, and returns what each one shows.

A `Chat` posts the user's question to the example's endpoint through the client of
ag-ui-kit, without a network: httpx calls the Starlette app in the same process.
"""

from types import ModuleType
from typing import Any

import httpx

from ag_ui_kit import Button, ChatSession, HttpAgent, Interaction, Table
from ag_ui_kit.client.items import ApprovalItem, Item, ToolItem
from ag_ui_kit.models.card import walk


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
        HttpAgent("http://agent/", transport=transport),
        cards=cards.cards,
        tools=getattr(cards, "tools", []),
        actions=getattr(cards, "actions", None),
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
    labels = session.labels
    await click(session, item, labels.approve if approve else labels.deny)


async def click(
    session: ChatSession,
    item: Item,
    label: str,
    values: dict[str, Any] | None = None,
) -> None:
    """
    Press a button of a card.

    Args:
        session (ChatSession): The chat.
        item (Item): The item with the card.
        label (str): The text of the button.
        values (dict[str, Any] | None): The answers of the boxes, by their ids.
    """
    button = next(b for b in widgets(item, Button) if b.label == label)
    await session.interact(
        Interaction(
            item_id=item.id,
            widget_id=button.id,
            value=button.value,
            values=values or {},
        )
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


def widgets(item: Item, kind: type[Any]) -> list[Any]:
    """
    Find the widgets of one kind in an item's card.

    Args:
        item (Item): An item with a card.
        kind (type[Any]): The class of the widgets.

    Returns:
        list[Any]: The widgets, also those inside others.
    """
    assert item.card is not None
    found = [place.widget for place in walk(item.card.widgets)]
    return [widget for widget in found if isinstance(widget, kind)]


def rows(item: Item) -> list[list[Any]]:
    """
    Read the table of an item's card.

    Args:
        item (Item): An item whose card holds one table.

    Returns:
        list[list[Any]]: The rows of the table.
    """
    (table,) = widgets(item, Table)
    return list(table.rows)
