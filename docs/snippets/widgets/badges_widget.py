"""Use them for states and tags of one or two words. A cell of a `Table` can be a badge too, with its field `badges`. `Alert` takes a whole sentence.

Keyboard: They take no focus.

Terminal: Each word stands on a coloured ground. A new line starts where the width ends.
"""

# --8<-- [start:example]
from ag_ui_kit import Badge, Badges

example = Badges(items=[Badge(text="Gift"), Badge(text="Fragile")])
# --8<-- [end:example]

# Style: Each badge has a style of its own. `muted` is the default.
# --8<-- [start:style]
styles = Badges(
    items=[
        Badge(text="Standard", style="muted"),
        Badge(text="New customer", style="info"),
        Badge(text="Paid", style="success"),
        Badge(text="Waiting", style="warning"),
        Badge(text="Late", style="danger"),
    ]
)
# --8<-- [end:style]


if __name__ == "__main__":
    from show import show

    show(globals())
