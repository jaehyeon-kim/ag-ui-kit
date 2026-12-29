"""Opens the Shop Assistant in the browser.

Start the agent first, then: uv run --all-extras python -m examples.shop_assistant.web
"""

from ag_ui_kit import ConversationStore, web
from examples.shop_assistant.cards import actions, cards, tools

# --8<-- [start:run]
if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        "http://127.0.0.1:8000",
        title="Shop Assistant",
        cards=cards,
        tools=tools,
        actions=actions,
        conversations=ConversationStore("shop_assistant.db"),
        suggestions=["Which orders are late? Cancel order 1042.", "Show order 1039."],
    )
# --8<-- [end:run]
