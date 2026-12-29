"""A panel with the events, the tools and the state of the agent."""

# --8<-- [start:example]
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, say

agent = ScriptedAgent(
    [
        [
            call_tool("list_orders", {"status": "late"}, result=[1041, 1042]),
            say("Orders **1041** and **1042** are late."),
        ]
    ],
    repeat=True,
)
options = {
    "title": "Shop Assistant",
    "suggestions": ["Which orders are late?"],
    "inspector": True,
}
# --8<-- [end:example]


if __name__ == "__main__":
    from open_chat import open_chat

    open_chat(agent, options)
