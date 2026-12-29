"""The greeting of an empty chat, and messages that the user can send with one click."""

# --8<-- [start:example]
from ag_ui_kit import Labels, ScriptedAgent
from ag_ui_kit.client.scripted import say


def suggest(session):
    """Offer two questions at the start, and another one after an answer."""
    if session.messages:
        return ["Where are the parcels?"]
    return ["Which orders are late?", "What sold best this week?"]


agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)
options = {
    "title": "Shop Assistant",
    "labels": Labels(
        welcome="Welcome to the shop",
        hint="Ask about orders, parcels and returns.",
    ),
    "suggestions": suggest,
}
# --8<-- [end:example]


if __name__ == "__main__":
    from open_chat import open_chat

    open_chat(agent, options)
