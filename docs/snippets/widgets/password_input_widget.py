"""Use it for a text that nobody else should see, such as the code of a voucher. The box is empty again after a click. `Input` shows what is typed.

Keyboard: Tab goes to the box.

Terminal: Each letter is shown as a dot.
"""

# --8<-- [start:example]
from ag_ui_kit import PasswordInput

example = PasswordInput(id="code", label="Code of the voucher")
# --8<-- [end:example]

# Placeholder: A grey text shows an example while the box is empty.
# --8<-- [start:placeholder]
with_placeholder = PasswordInput(
    id="code", label="Code of the voucher", placeholder="8 letters"
)
# --8<-- [end:placeholder]

# What the user types, for the answer on the page of the widget
typed = "SPRINGXY"


if __name__ == "__main__":
    from show import show

    show(globals())
