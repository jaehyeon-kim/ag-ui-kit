"""Keeps the conversations of a chat in a file, and lists them beside it."""

from ag_ui_kit import ConversationStore, ScriptedAgent, web
from ag_ui_kit.client.scripted import say


def answer(run_input):
    """Answer from the last message, as an agent does."""
    if "late" in run_input.messages[-1].content:
        return say("Orders **1041**, **1042** and **1044** are late.")
    return say("The wool scarf sold best this week, 38 times.")


agent = ScriptedAgent([answer], repeat=True)

# --8<-- [start:store]
store = ConversationStore("conversations.db")

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        conversations=store,
        suggestions=["Which orders are late?", "What sold best this week?"],
    )
# --8<-- [end:store]
