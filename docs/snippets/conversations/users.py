"""Gives each user their own conversations, by the name that the login passes on."""

from nicegui import ui

from ag_ui_kit import ConversationStore, ScriptedAgent, web
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)


# --8<-- [start:user]
def user():
    """Read the name of the user, which the login in front of the page adds."""
    return ui.context.client.request.headers.get("X-Forwarded-User")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        conversations=ConversationStore("conversations.db"),
        user=user,
        host="0.0.0.0",
        show=False,
    )
# --8<-- [end:user]
