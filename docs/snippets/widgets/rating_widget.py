"""Use it for a mark that the user gives, such as for a delivery. `Slider` suits a longer scale, and `Select` marks with names. For the rating of an answer of the agent, the option `on_rating` adds buttons below the answer, see [Ratings](../../../guides/chat-features/web-channel.md#ratings).

Keyboard: Tab goes to the stars, the arrow keys go from star to star, and Enter or Space gives them.

Terminal: The arrow keys or a number give the stars, and 0 stands for ten.
"""

# --8<-- [start:example]
from ag_ui_kit import Rating

example = Rating(id="stars", label="How was the delivery?", value=4)
# --8<-- [end:example]

# Number of Stars: `max` is the number of stars, from 1 to 10. Without a `value`, no star
# is given at first.
# --8<-- [start:max]
ten_stars = Rating(id="shop", label="How do you like the shop?", max=10)
# --8<-- [end:max]


if __name__ == "__main__":
    from show import show

    show(globals())
