"""Use it for a free text. `Select` offers the answers, and `NumberInput`, `DateInput`, `TimeInput` and `PasswordInput` check or hide what is typed.

Keyboard: Tab goes to the box. In a box with several lines, Enter starts a new line.

Terminal: The box works as in the browser.
"""

# --8<-- [start:example]
from ag_ui_kit import Input

example = Input(id="name", label="Name on the parcel", value="Ana Souza")
# --8<-- [end:example]

# Placeholder: A grey text shows an example while the box is empty. It is no answer.
# --8<-- [start:placeholder]
with_placeholder = Input(id="shelf", label="Shelf", placeholder="A4")
# --8<-- [end:placeholder]

# Several Lines: With `multiline`, the box takes line ends and grows with the text.
# --8<-- [start:multiline]
several_lines = Input(
    id="note",
    label="Note to the customer",
    value="We are sorry for the delay.\nThe parcel leaves today.",
    multiline=True,
)
# --8<-- [end:multiline]


if __name__ == "__main__":
    from show import show

    show(globals())
