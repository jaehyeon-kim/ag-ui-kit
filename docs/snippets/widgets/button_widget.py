"""Use it for what the user can do next. A click sends `value` as the next message of the user, or the label when there is no value. With `actions`, it calls a function of yours, as [What a Button Does](../../guides/cards-and-widgets.md#what-a-button-does) shows. `Actions` puts several buttons side by side.

Keyboard: Tab goes to the button, and Enter or Space presses it.

Terminal: The label stands on a coloured ground, and Enter presses the button.
"""

# --8<-- [start:example]
from ag_ui_kit import Actions, Button

example = Button(id="refund", label="Refund the order", value="Refund order 1042")
# --8<-- [end:example]

# Style: The style is the weight of the button. `primary` is for the main step, `danger`
# for one that cannot be undone, and `default` for the others.
# --8<-- [start:style]
styles = Actions(
    items=[
        Button(id="refund", label="Refund", style="primary"),
        Button(id="keep", label="Keep the order", style="default"),
        Button(id="cancel", label="Cancel the order", style="danger"),
    ]
)
# --8<-- [end:style]


if __name__ == "__main__":
    from show import show

    show(globals())
