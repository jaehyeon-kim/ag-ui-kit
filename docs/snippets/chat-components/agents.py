"""A list from which the user chooses the agent."""

# --8<-- [start:example]
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import say

agent = {
    "Shop Assistant": ScriptedAgent([say("Order 1042 is late.")], repeat=True),
    "Warehouse": ScriptedAgent([say("Shelf 4 is empty.")], repeat=True),
}
options = {"suggestions": ["What needs my attention?"]}
# --8<-- [end:example]


if __name__ == "__main__":
    from open_chat import open_chat

    open_chat(agent, options)
