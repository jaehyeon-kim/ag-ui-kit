"""Keeps the conversations of a chat in a file. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import ConversationStore, ScriptedAgent
from ag_ui_kit.client.scripted import say


def answer(run_input):
    """Answer from the last message, as an agent does."""
    if "late" in run_input.messages[-1].content:
        return say("Orders **1041**, **1042** and **1044** are late.")
    return say("The wool scarf sold best this week, 38 times.")


agent = ScriptedAgent([answer], repeat=True)

# --8<-- [start:store]
options = {
    "title": "Shop Assistant",
    "conversations": ConversationStore("conversations.db"),
    "suggestions": ["Which orders are late?", "What sold best this week?"],
}
# --8<-- [end:store]

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
