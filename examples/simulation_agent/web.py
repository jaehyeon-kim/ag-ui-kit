"""Opens the Simulation Agent in the browser.

Start the agent first, then: uv run --all-extras python -m examples.simulation_agent.web
"""

from ag_ui_kit import web
from examples.simulation_agent.cards import cards, labels

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        "http://127.0.0.1:8000",
        title="Simulation Agent",
        cards=cards,
        labels=labels,
        suggestions=["How long does an order wait with 2, 3 and 4 packers?"],
    )
