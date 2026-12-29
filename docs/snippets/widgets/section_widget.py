"""Use it to divide a longer card into parts with names. `Header` is the title of the whole card, and `Collapsible` hides a part until the user opens it.

Keyboard: It takes no focus.

Terminal: The title is bold, in the size of the other text.
"""

# --8<-- [start:example]
from ag_ui_kit import Section

example = Section(title="Bottleneck", text="Orders wait longest for a packer.")
# --8<-- [end:example]

# Title Alone: Without a text, the title names the widgets that follow it.
# --8<-- [start:title]
title_alone = Section(title="Orders of today")
# --8<-- [end:title]


if __name__ == "__main__":
    from show import show

    show(globals())
