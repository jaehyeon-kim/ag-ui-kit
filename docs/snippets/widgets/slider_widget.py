"""Use it for a number between two ends when a rough choice is enough. `NumberInput` suits an exact number.

Keyboard: Tab goes to the handle, and the arrow keys move it by a step.

Terminal: The slider is a box for a number with its two ends below. The arrow keys up and down change the number by a step.
"""

# --8<-- [start:example]
from ag_ui_kit import Slider

example = Slider(id="packers", label="Packers at work", min=1, max=12, value=3)
# --8<-- [end:example]

# Range: With `range`, the user sets a start and an end, and the answer is a list of both.
# --8<-- [start:range]
hours = Slider(
    id="hours",
    label="Hours of the delivery",
    min=6,
    max=22,
    value=[9, 12],
    range=True,
)
# --8<-- [end:range]

# Unit and Step: The unit stands behind the number, and `step` is the distance between two
# numbers.
# --8<-- [start:unit]
weight = Slider(id="weight", label="Weight", max=30, step=0.5, value=2.5, unit="kg")
# --8<-- [end:unit]


if __name__ == "__main__":
    from show import show

    show(globals())
