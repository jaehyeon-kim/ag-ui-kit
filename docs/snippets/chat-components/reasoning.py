"""What the agent thought before its answer."""

# --8<-- [start:example]
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import say, think

agent = ScriptedAgent(
    [
        [
            think("Order 1042 left on Monday. The carrier needs two days."),
            say("Order **1042** should have arrived on Wednesday."),
        ]
    ],
    repeat=True,
)
options = {"title": "Shop Assistant", "suggestions": ["Is order 1042 late?"]}
# --8<-- [end:example]


if __name__ == "__main__":
    from open_chat import open_chat

    open_chat(agent, options)
