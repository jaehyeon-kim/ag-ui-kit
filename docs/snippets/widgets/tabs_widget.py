"""Use it for parts of which the user needs one at a time. `Collapsible` hides one part, and `Columns` shows all of them. A button sends the answers of the boxes in every tab, also in the closed ones.

Keyboard: Tab goes to the row of tabs, the arrow keys left and right go from tab to tab, and Enter opens one.

Terminal: The arrow keys left and right open the tab at once.
"""

# --8<-- [start:example]
from ag_ui_kit import Field, Fields, Tab, Tabs, Text

example = Tabs(
    tabs=[
        Tab(
            label="Order",
            widgets=[
                Fields(
                    fields=[
                        Field(label="Order", value="1042"),
                        Field(label="Parcels", value="2"),
                    ]
                )
            ],
        ),
        Tab(label="Customer", widgets=[Text(text="Ana Souza, Bremen")]),
        Tab(label="Way", widgets=[Text(text="Handed to the carrier on Tuesday")]),
    ]
)
# --8<-- [end:example]


if __name__ == "__main__":
    from show import show

    show(globals())
