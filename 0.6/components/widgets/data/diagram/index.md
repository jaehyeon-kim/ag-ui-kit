# Diagram

Boxes with arrows between them, such as the steps of a process. Use it for up to about ten boxes, such as the steps of a process. [`Tasks`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/tasks/index.md) shows steps in a row with their status, and [`Tree`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/tree/index.md) things that hold others.

```python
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
```

______________________________________________________________________

## Direction

The arrows lead to the `right` or `down`. `right` is the default, and `down` leaves room for long names.

```python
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
```

______________________________________________________________________

## Style

The style is the meaning of a box, which gives it a colour and a sign. `normal` is the default.

```python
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
```

______________________________________________________________________

## Fields

| Field       | Type                | Default   | Description                            |
| ----------- | ------------------- | --------- | -------------------------------------- |
| `nodes`     | `list[DiagramNode]` | required  | The boxes                              |
| `edges`     | `list[DiagramEdge]` | `[]`      | The arrows between the boxes           |
| `direction` | `str`               | `"right"` | Where the arrows lead: `right`, `down` |

**`DiagramNode`:** One box of a `Diagram`.

| Field   | Type          | Default    | Description                                                                                 |
| ------- | ------------- | ---------- | ------------------------------------------------------------------------------------------- |
| `id`    | `str`         | required   | Name that the edges use, unique in the diagram                                              |
| `label` | `str or None` | `None`     | Text in the box. Without it, the id                                                         |
| `style` | `str`         | `"normal"` | Colour of the box by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

**`DiagramEdge`:** One arrow of a `Diagram`.

| Field    | Type          | Default  | Description                              |
| -------- | ------------- | -------- | ---------------------------------------- |
| `source` | `str`         | required | The id of the box where the arrow starts |
| `target` | `str`         | required | The id of the box where it ends          |
| `label`  | `str or None` | `None`   | Text on the arrow                        |

The first example as JSON

```json
{
  "type": "diagram",
  "nodes": [
    {
      "id": "pick",
      "label": "Pick"
    },
    {
      "id": "pack",
      "label": "Pack"
    },
    {
      "id": "ship",
      "label": "Ship"
    }
  ],
  "edges": [
    {
      "source": "pick",
      "target": "pack"
    },
    {
      "source": "pack",
      "target": "ship",
      "label": "95 %"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader reads the arrows one by one.

______________________________________________________________________

## In the Terminal

Each arrow is a line of text, such as "Pick → Pack", so `direction` changes nothing there. A sign before a name shows its style.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/diagram_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/diagram_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/diagram_widget.py web
uv run --all-extras python docs/snippets/widgets/diagram_widget.py terminal
```
