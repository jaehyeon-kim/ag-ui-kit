"""Use it for buttons that belong together, and for a box with its button. A `Button` or a box that stands alone needs none. Only buttons and boxes can stand in it.

Keyboard: Tab goes from one button or box to the next.

Terminal: What has no room starts a new line.
"""

# --8<-- [start:example]
from ag_ui_kit import Actions, Button, Input, Option, Select

example = Actions(
    items=[
        Button(id="refund", label="Refund", style="primary"),
        Button(id="keep", label="Keep the order"),
    ]
)
# --8<-- [end:example]

# Boxes and a Button: A list, a box and the button that sends both stand on one line.
# --8<-- [start:items]
with_boxes = Actions(
    items=[
        Select(
            id="reason",
            label="Reason",
            options=[
                Option(label="Damaged", value="damaged"),
                Option(label="Too late", value="late"),
            ],
            value="damaged",
        ),
        Input(id="note", label="Note", value="The lid is cracked"),
        Button(id="refund", label="Refund", style="primary"),
    ]
)
# --8<-- [end:items]


if __name__ == "__main__":
    from show import show

    show(globals())
