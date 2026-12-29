"""Use it for things that the user compares or reads together. `Tabs` shows one part at a time, and `Actions` puts buttons and boxes side by side.

Keyboard: It takes no focus itself. Tab goes through the widgets of the first column, then through those of the next.

Terminal: In a terminal with fewer than 80 columns of text, the parts stand below each other.
"""

# --8<-- [start:example]
from ag_ui_kit import Columns, Section

example = Columns(
    columns=[
        [Section(title="From", text="Warehouse North")],
        [Section(title="To", text="Ana Souza, Bremen")],
    ]
)
# --8<-- [end:example]

# Widths: Each number is the share of a column. Here the second column has twice the width
# of the first.
# --8<-- [start:widths]
one_to_two = Columns(
    columns=[
        [Section(title="Order", text="1042")],
        [
            Section(
                title="Note",
                text="The customer is at home after 17:00 and wants no parcel at the door.",
            )
        ],
    ],
    widths=[1, 2],
)
# --8<-- [end:widths]


if __name__ == "__main__":
    from show import show

    show(globals())
