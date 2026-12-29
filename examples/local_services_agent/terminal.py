"""Opens the Local Services Agent in the terminal.

Start the agent first, then: uv run --all-extras python -m examples.local_services_agent.terminal
"""

from ag_ui_kit import terminal
from examples.local_services_agent.cards import cards, labels

if __name__ == "__main__":
    terminal.run(
        "http://127.0.0.1:8000",
        title="Local Services Agent",
        cards=cards,
        labels=labels,
        suggestions=["Is Kafka running? Start it if not."],
    )
