"""Use it for one piece of work whose end is known. `Tasks` shows the steps of the work, and `GaugeChart` a number that is no progress. In a card of the shared state, the bar moves as the agent works, as [Shared State](../../../guides/agents/shared-state.md) shows.

Keyboard: It takes no focus. A screen reader reads the label and the text beside it.

Terminal: The bar is a line. A sign before the label shows the style.
"""

# --8<-- [start:example]
from ag_ui_kit import Card, Progress

example = Progress(label="Import of the orders", value=68)
# --8<-- [end:example]

# Custom Text: `max` is how much there is to do, and `text` stands beside the label in
# place of the share.
# --8<-- [start:text]
own_text = Progress(
    label="Import of the orders", value=340, max=500, text="340 of 500 orders"
)
# --8<-- [end:text]

# Style: The style is the meaning of the bar. `normal` is the default.
# --8<-- [start:style]
styles = Card(
    widgets=[
        Progress(label="Import of the orders", value=68, style="normal"),
        Progress(label="Import of last year", value=20, style="muted"),
        Progress(label="Labels printed", value=45, style="info"),
        Progress(label="Parcels packed", value=100, style="success"),
        Progress(label="Space on the shelves", value=85, style="warning"),
        Progress(label="Space in the van", value=97, style="danger"),
    ]
)
# --8<-- [end:style]


if __name__ == "__main__":
    from show import show

    show(globals())
