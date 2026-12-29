"""Use it for one sentence or a short paragraph. `Markdown` takes lists, links and bold words, `Section` puts a title above the text, and `Alert` makes a message stand out.

Keyboard: It takes no focus.

Terminal: The text wraps at the width of the terminal. The colours are those of the theme of the terminal chat.
"""

# --8<-- [start:example]
from ag_ui_kit import Card, Text

example = Text(text="Order 1042 is five days late.")
# --8<-- [end:example]

# Style: The style is the meaning of the text, and the chat chooses the colour that fits
# it. `normal` is the default.
# --8<-- [start:style]
styles = Card(
    widgets=[
        Text(text="Order 1042 is for Ana Souza.", style="normal"),
        Text(text="Read from the warehouse a minute ago.", style="muted"),
        Text(text="A new carrier starts on Monday.", style="info"),
        Text(text="Order 1041 has arrived.", style="success"),
        Text(text="Order 1044 waits for a packer.", style="warning"),
        Text(text="Order 1042 is lost.", style="danger"),
    ]
)
# --8<-- [end:style]


if __name__ == "__main__":
    from show import show

    show(globals())
