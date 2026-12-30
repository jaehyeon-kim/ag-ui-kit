"""Opens the Support Desk in the terminal.

Start the agent first, then: uv run --all-extras python -m examples.support_desk.terminal
"""

from ag_ui_kit import terminal
from examples.support_desk.chat import AGENT, USER, options

# --8<-- [start:run]
if __name__ == "__main__":
    terminal.run(AGENT, user=USER, **options)
# --8<-- [end:run]
