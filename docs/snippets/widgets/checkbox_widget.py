"""Use it for a yes or no, such as a consent. `Select` with `multiple` shows several boxes under one label.

Keyboard: Tab goes to the box, and Space ticks it.

Terminal: Enter ticks the box too.
"""

# --8<-- [start:example]
from ag_ui_kit import Card, Checkbox

example = Checkbox(id="notify", label="Tell the customer", value=True)
# --8<-- [end:example]

# Look: A `switch` suits a setting that is on or off, and a `box` a consent. `box` is the
# default.
# --8<-- [start:look]
looks = Card(
    widgets=[
        Checkbox(id="box", label="Tell the customer", look="box", value=True),
        Checkbox(id="switch", label="Send at night", look="switch", value=True),
    ]
)
# --8<-- [end:look]

# Text: A text below the label says what the user agrees to.
# --8<-- [start:text]
with_text = Checkbox(
    id="refund",
    label="Refund without a return",
    text="Ana Souza gets the money back and keeps the parcel.",
)
# --8<-- [end:text]


if __name__ == "__main__":
    from show import show

    show(globals())
