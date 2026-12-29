"""Every widget that the user fills in has an `id`, a `label`, a `help` and `required`: `Select`, `Input`, `NumberInput`, `DateInput`, `TimeInput`, `PasswordInput`, `TagsInput`, `Checkbox`, `Slider` and `Rating`. The `id` is unique in the card and names the answer."""

# --8<-- [start:example]
from ag_ui_kit import Actions, Button, Card, Checkbox, Input, NumberInput, Rating

example = Card(
    widgets=[
        NumberInput(id="parcels", label="Number of parcels", value=2),
        Input(id="note", label="Note", value="The lid is cracked"),
        Button(id="send", label="Send the return", style="primary"),
    ]
)
# --8<-- [end:example]

# Help: A smaller line below the box explains it.
# --8<-- [start:help]
with_help = NumberInput(
    id="weight", label="Weight", unit="kg", help="With the box. Up to 30 kg."
)
# --8<-- [end:help]

# Required: The label says that the box needs an answer. A `Checkbox` with `required` needs
# its tick.
# --8<-- [start:required]
required = Card(
    widgets=[
        Input(id="name", label="Name on the parcel", required=True),
        Checkbox(id="rules", label="I have read the rules", required=True),
    ]
)
# --8<-- [end:required]

# Wrong Answers: A click checks `required`, `min`, `max` and `step` of every box. A box
# with a wrong answer says why, and nothing is sent. With `checks=False`, a button sends
# without the check, which suits a button such as Cancel.
# --8<-- [start:checks]
checked = Card(
    widgets=[
        NumberInput(id="parcels", label="Number of parcels", value=9, max=5),
        Input(id="note", label="Note", required=True),
        Actions(
            items=[
                Button(id="send", label="Send the return", style="primary"),
                Button(id="cancel", label="Cancel", checks=False),
            ]
        ),
    ]
)
# --8<-- [end:checks]

# Without a Button: A `Select`, a `Checkbox`, a `Rating` and a `Slider` send their answer
# at once in a card that has no button. A box to type in does not.
# --8<-- [start:rating]
at_once = Rating(id="stars", label="How was the delivery?")
# --8<-- [end:rating]


if __name__ == "__main__":
    from show import show

    show(globals())
