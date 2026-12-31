# Tree

Entries with others below them, such as folders, that open and close. Use it for things that hold others, such as folders or the parts of a product. [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md) suits things of one level, and [`Collapsible`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/collapsible/index.md) hides a part of a card.

```python
from ag_ui_kit import Tree, TreeNode

example = Tree(
    nodes=[
        TreeNode(label="orders", nodes=[TreeNode(label="monday.csv")]),
        TreeNode(label="README.md"),
    ]
)
```

______________________________________________________________________

## Open Entries

With `open`, the entries below are shown at first. A value stands beside a name.

```python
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
```

______________________________________________________________________

## From JSON

`from_value` takes dictionaries and lists inside each other, such as the result of a tool. The first level is open.

```python
order = {"id": 1042, "customer": {"name": "Ana Souza"}, "items": ["mug", "plate"]}

from_json = Tree.from_value(order, label="order")
```

______________________________________________________________________

## Fields

| Field   | Type             | Default  | Description                      |
| ------- | ---------------- | -------- | -------------------------------- |
| `nodes` | `list[TreeNode]` | required | The entries at the top, in order |

**`TreeNode`:** One entry of a `Tree`, with the entries below it.

| Field   | Type                                  | Default  | Description                                     |
| ------- | ------------------------------------- | -------- | ----------------------------------------------- |
| `label` | `str`                                 | required | Name of the entry                               |
| `value` | `str or int or float or bool or None` | `None`   | What stands beside the name, such as a size     |
| `open`  | `bool`                                | `False`  | Whether the entries below it are shown at first |
| `nodes` | `list[TreeNode]`                      | `[]`     | The entries below it, in order                  |

The first example as JSON

```json
{
  "type": "tree",
  "nodes": [
    {
      "label": "orders",
      "nodes": [
        {
          "label": "monday.csv"
        }
      ]
    },
    {
      "label": "README.md"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

Tab goes to the tree. The arrow keys up and down go from entry to entry, and Enter or Space opens and closes one.

______________________________________________________________________

## In the Terminal

The arrow key right opens an entry, and the arrow key left closes it.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/tree_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/tree_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/tree_widget.py web
uv run --all-extras python docs/snippets/widgets/tree_widget.py terminal
```
