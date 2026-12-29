"""Opens the Shop Assistant in the terminal.

Start the agent first, then: uv run --all-extras python -m examples.shop_assistant.terminal
"""

from ag_ui_kit import ConversationStore, terminal
from examples.shop_assistant.cards import actions, cards, tools

if __name__ == "__main__":
    terminal.run(
        "http://127.0.0.1:8000",
        title="Shop Assistant",
        cards=cards,
        tools=tools,
        actions=actions,
        conversations=ConversationStore("shop_assistant.db"),
        suggestions=["Which orders are late? Cancel order 1042.", "Show order 1039."],
    )
