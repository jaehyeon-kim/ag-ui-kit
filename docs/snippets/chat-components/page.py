"""A chat that fills the page or the terminal."""

# --8<-- [start:example]
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent(
    [say("Orders **1041** and **1042** are late. The carrier has both parcels.")],
    repeat=True,
)
options = {"title": "Shop Assistant", "suggestions": ["Which orders are late?"]}
# --8<-- [end:example]


if __name__ == "__main__":
    from open_chat import open_chat

    open_chat(agent, options)
