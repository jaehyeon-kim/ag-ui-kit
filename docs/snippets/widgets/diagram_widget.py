"""Use it for up to about ten boxes, such as the steps of a process. `Tasks` shows steps in a row with their status, and `Tree` things that hold others.

Keyboard: It takes no focus. A screen reader reads the arrows one by one.

Terminal: Each arrow is a line of text, such as "Pick → Pack", so `direction` changes nothing there. A sign before a name shows its style.
"""

# --8<-- [start:example]
from ag_ui_kit import Diagram, DiagramEdge, DiagramNode

example = Diagram(
    nodes=[
        DiagramNode(id="pick", label="Pick"),
        DiagramNode(id="pack", label="Pack"),
        DiagramNode(id="ship", label="Ship"),
    ],
    edges=[
        DiagramEdge(source="pick", target="pack"),
        DiagramEdge(source="pack", target="ship", label="95 %"),
    ],
)
# --8<-- [end:example]

# Direction: The arrows lead to the `right` or `down`. `right` is the default, and `down`
# leaves room for long names.
# --8<-- [start:direction]
downwards = Diagram(
    nodes=[
        DiagramNode(id="order", label="Order received"),
        DiagramNode(id="stock", label="Stock checked"),
        DiagramNode(id="pack", label="Packed"),
        DiagramNode(id="buy", label="Bought from the maker"),
    ],
    edges=[
        DiagramEdge(source="order", target="stock"),
        DiagramEdge(source="stock", target="pack", label="in stock"),
        DiagramEdge(source="stock", target="buy", label="not in stock"),
    ],
    direction="down",
)
# --8<-- [end:direction]

# Style: The style is the meaning of a box, which gives it a colour and a sign. `normal` is
# the default.
# --8<-- [start:style]
styles = Diagram(
    nodes=[
        DiagramNode(id="a", label="Ordered", style="normal"),
        DiagramNode(id="b", label="Noted", style="muted"),
        DiagramNode(id="c", label="Paid", style="info"),
        DiagramNode(id="d", label="Packed", style="success"),
        DiagramNode(id="e", label="Late", style="warning"),
        DiagramNode(id="f", label="Lost", style="danger"),
    ],
    edges=[
        DiagramEdge(source="a", target="b"),
        DiagramEdge(source="a", target="c"),
        DiagramEdge(source="c", target="d"),
        DiagramEdge(source="c", target="e"),
        DiagramEdge(source="e", target="f"),
    ],
)
# --8<-- [end:style]


if __name__ == "__main__":
    from show import show

    show(globals())
