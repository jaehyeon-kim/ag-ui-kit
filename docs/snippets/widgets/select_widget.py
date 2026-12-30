"""Use it for an answer from a fixed list of options. `Input` takes any text, `Checkbox` a yes or no, and `Rating` a number of stars.

Keyboard: Tab goes to the menu, Enter or Space opens it, and the arrow keys go through the options. In a list, Tab goes to each option, and Space ticks it.

Terminal: Enter opens the menu. In a list, the arrow keys go through the options, and Enter or Space ticks one.
"""

# --8<-- [start:example]
from ag_ui_kit import Card, Option, Select

example = Select(
    id="reason",
    label="Reason",
    options=[
        Option(label="Damaged", value="damaged"),
        Option(label="Too late", value="late"),
        Option(label="Wrong size", value="size"),
    ],
    value="damaged",
)
# --8<-- [end:example]

# Look: A `menu` opens, and a `list` shows every option. Without `look`, one option is
# picked from a menu, and several from a list.
# --8<-- [start:look]
reasons = [
    Option(label="Damaged", value="damaged", text="The parcel or what is in it"),
    Option(label="Too late", value="late"),
]

looks = Card(
    widgets=[
        Select(id="menu", label="Menu", options=reasons, value="late", look="menu"),
        Select(id="list", label="List", options=reasons, value="late", look="list"),
    ]
)
# --8<-- [end:look]

# Several Options: With `multiple`, the user picks any number of options, and the answer is
# a list.
# --8<-- [start:multiple]
several = Select(
    id="reasons",
    label="Reasons",
    options=[
        Option(label="Damaged", value="damaged"),
        Option(label="Too late", value="late"),
        Option(label="Wrong size", value="size"),
    ],
    multiple=True,
    value=["damaged", "late"],
)
# --8<-- [end:multiple]

# Search: With `search`, the user types to find an option of a long list.
# --8<-- [start:search]
searched = Select(
    id="shops",
    label="Shops",
    options=[
        Option(label="Main Street", value="main"),
        Option(label="Market Square", value="market"),
        Option(label="Station", value="station"),
        Option(label="Harbour", value="harbour"),
    ],
    multiple=True,
    search=True,
    value=["station"],
)
# --8<-- [end:search]


if __name__ == "__main__":
    from show import show

    show(globals())
