"""Use it for things that hold others, such as folders or the parts of a product. `Table` suits things of one level, and `Collapsible` hides a part of a card.

Keyboard: Tab goes to the tree. The arrow keys up and down go from entry to entry, and Enter or Space opens and closes one.

Terminal: The arrow key right opens an entry, and the arrow key left closes it.
"""

# --8<-- [start:example]
from ag_ui_kit import Tree, TreeNode

example = Tree(
    nodes=[
        TreeNode(label="orders", nodes=[TreeNode(label="monday.csv")]),
        TreeNode(label="README.md"),
    ]
)
# --8<-- [end:example]

# Open Entries: With `open`, the entries below are shown at first. A value stands beside a
# name.
# --8<-- [start:open]
open_entries = Tree(
    nodes=[
        TreeNode(
            label="Warehouse North",
            open=True,
            nodes=[
                TreeNode(label="Shelf A", value="14 parcels"),
                TreeNode(label="Shelf B", value="9 parcels"),
            ],
        ),
        TreeNode(label="Warehouse South", nodes=[TreeNode(label="Shelf C")]),
    ]
)
# --8<-- [end:open]

# From JSON: `from_value` takes dictionaries and lists inside each other, such as the
# result of a tool. The first level is open.
# --8<-- [start:from_value]
order = {"id": 1042, "customer": {"name": "Ana Souza"}, "items": ["mug", "plate"]}

from_json = Tree.from_value(order, label="order")
# --8<-- [end:from_value]


if __name__ == "__main__":
    from show import show

    show(globals())
