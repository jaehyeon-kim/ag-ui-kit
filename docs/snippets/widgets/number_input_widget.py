"""Use it for a number that the user knows. `Slider` suits a number between two ends that need not be exact, and `Rating` a mark.

Keyboard: Tab goes to the box, and the arrow keys up and down change the number by a step.

Terminal: The box takes only the signs of a number. The unit stands in the label, and the arrow keys do not change the number.
"""

# --8<-- [start:example]
from ag_ui_kit import NumberInput

example = NumberInput(id="parcels", label="Number of parcels", value=2)
# --8<-- [end:example]

# Unit and Limits: The unit stands in the box. A button sends only a number between `min`
# and `max` that `step` leads to.
# --8<-- [start:unit]
weight = NumberInput(
    id="weight",
    label="Weight",
    value=2.5,
    unit="kg",
    min=0.5,
    max=30,
    step=0.5,
)
# --8<-- [end:unit]


if __name__ == "__main__":
    from show import show

    show(globals())
