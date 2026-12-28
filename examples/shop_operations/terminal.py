"""Opens the Shop Operations in the terminal.

Start the agent first, then: uv run --all-extras python -m examples.shop_operations.terminal
"""

from ag_ui_kit import terminal
from examples.shop_operations.cards import cards

if __name__ == "__main__":
    terminal.run(
        "http://127.0.0.1:8000",
        title="Shop Operations",
        cards=cards,
        suggestions=[
            "Send an hour of orders with 3 packers to Kafka, and start Kafka if it is not running."
        ],
    )
