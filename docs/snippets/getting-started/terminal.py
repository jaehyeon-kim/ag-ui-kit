"""A chat with the agent of agent.py in the terminal."""

from ag_ui_kit import terminal

terminal.run(
    "http://127.0.0.1:8000",
    title="Shop Assistant",
    suggestions=["Which orders are late?"],
)
