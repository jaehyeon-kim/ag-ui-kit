"""Opens the Shop Operations in the browser.

Start the agent first, then: uv run --all-extras python -m examples.shop_operations.web
"""

from ag_ui_kit import web
from examples.shop_operations.cards import cards

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        "http://127.0.0.1:8000",
        title="Shop Operations",
        cards=cards,
        suggestions=[
            "Send an hour of orders with 3 packers to Kafka, and start Kafka if it is not running."
        ],
    )
