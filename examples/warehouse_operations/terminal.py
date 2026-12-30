"""Opens Warehouse Operations in the terminal.

Start the agent first, then: python terminal.py
"""

from ag_ui_kit import terminal
from cards import actions, cards, labels, show_answers

# The web page shows the days beside the chat, and the terminal inside it
show_answers()

if __name__ == "__main__":
    terminal.run(
        "http://127.0.0.1:8000",
        title="Warehouse Operations",
        cards=cards,
        actions=actions,
        labels=labels,
        suggestions=["Orders wait too long. Would a third packer help?"],
    )
