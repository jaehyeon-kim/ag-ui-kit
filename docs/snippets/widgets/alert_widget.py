"""Use it for a warning, an error or a notice that has to stand out. `Text` with a style is enough for a remark, and `Badges` for a state in one word.

Keyboard: It takes no focus. A screen reader says the meaning before the title, such as "Warning".

Terminal: The colour of the frame and a sign before the title show the meaning.
"""

# --8<-- [start:example]
from ag_ui_kit import Alert, Card

example = Alert(title="The van leaves at 15:00", text="Later orders go out tomorrow.")
# --8<-- [end:example]

# Style: Each style has a colour and a sign of its own. `info` is the default.
# --8<-- [start:style]
styles = Card(
    widgets=[
        Alert(title="A new carrier starts on Monday", style="info"),
        Alert(title="Order 1041 has arrived", style="success"),
        Alert(title="Order 1044 waits for a packer", style="warning"),
        Alert(
            title="Order 1042 is lost",
            text="The carrier has not seen the parcel for five days.",
            style="danger",
        ),
    ]
)
# --8<-- [end:style]


if __name__ == "__main__":
    from show import show

    show(globals())
