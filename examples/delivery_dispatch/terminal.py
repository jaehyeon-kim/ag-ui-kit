"""Opens Delivery Dispatch in the terminal.

Start the agent first, then: python terminal.py
"""

from ag_ui_kit import terminal
from cards import AGENT
from chat import options

# --8<-- [start:run]
if __name__ == "__main__":
    terminal.run(AGENT, **options)
# --8<-- [end:run]
