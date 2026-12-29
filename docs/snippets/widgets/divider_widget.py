"""Use it between two parts of a card that have no title. `Section` gives a part a title, and `Tabs` shows one part at a time.

Keyboard: It takes no focus.

Terminal: The line has the width of the card.
"""

# --8<-- [start:example]
from ag_ui_kit import Card, Divider, Text

example = Card(
    widgets=[
        Text(text="Order 1042 is for Ana Souza."),
        Divider(),
        Text(text="Order 1044 is for Lena Fischer."),
    ]
)
# --8<-- [end:example]


if __name__ == "__main__":
    from show import show

    show(globals())
