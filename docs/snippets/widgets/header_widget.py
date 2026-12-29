"""Use it once, at the top of a card. A title further down is a `Section`.

Keyboard: It takes no focus. A screen reader finds it in its list of headings.

Terminal: The title is bold, in the size of the other text.
"""

# --8<-- [start:example]
from ag_ui_kit import Header

example = Header(text="Late orders")
# --8<-- [end:example]

# Subtitle: A smaller line below the title says what the card covers.
# --8<-- [start:subtitle]
with_subtitle = Header(text="Late orders", subtitle="3 of 14 orders, read at 09:30")
# --8<-- [end:subtitle]


if __name__ == "__main__":
    from show import show

    show(globals())
