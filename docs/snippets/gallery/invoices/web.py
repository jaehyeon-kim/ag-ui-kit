"""The chat with the agent of agent.py."""

import os
from urllib.parse import unquote

from nicegui import ui

from ag_ui_kit import ConversationStore, web


def user():
    """Return the name of the user who has logged in to the gallery."""
    headers = ui.context.client.request.headers
    return unquote(headers.get("X-Forwarded-User", "local"))


web.run(
    os.environ.get("AGENT_URL", "http://127.0.0.1:8000"),
    title="Invoices",
    suggestions=["Which invoices are late?"],
    conversations=ConversationStore("conversations.db"),
    user=user,
    port=int(os.environ.get("WEB_PORT", "8080")),
    show=False,
)
