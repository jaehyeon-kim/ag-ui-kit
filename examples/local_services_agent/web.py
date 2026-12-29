"""Opens the Local Services Agent in the browser.

Start the agent first, then: uv run --all-extras python -m examples.local_services_agent.web
"""

from ag_ui_kit import web
from examples.local_services_agent.cards import cards, labels

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        "http://127.0.0.1:8000",
        title="Local Services Agent",
        cards=cards,
        labels=labels,
        suggestions=["Is Kafka running? Start it if not."],
    )
