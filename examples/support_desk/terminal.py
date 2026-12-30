"""Opens the Support Desk in the terminal.

Start the agent first, then: python terminal.py
"""

import database
from ag_ui_kit import terminal
from chat import AGENT, USER, options_for

# --8<-- [start:run]
if __name__ == "__main__":
    database.prepare()
    terminal.run(AGENT, **options_for(USER))
# --8<-- [end:run]
