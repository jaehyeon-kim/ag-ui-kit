"""Opens the Simulation Agent in the terminal.

Start the agent first, then: uv run --all-extras python -m examples.simulation_agent.terminal
"""

from ag_ui_kit import terminal
from examples.simulation_agent.cards import cards, labels

if __name__ == "__main__":
    terminal.run(
        "http://127.0.0.1:8000",
        title="Simulation Agent",
        cards=cards,
        labels=labels,
        suggestions=["How long does an order wait with 2, 3 and 4 packers?"],
    )
