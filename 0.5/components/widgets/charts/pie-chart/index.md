# PieChart

The parts of a whole, each with its share. Use it for up to about five parts of a whole. [`BarChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/bar-chart/index.md) is easier to read for more parts, and for parts of nearly the same size.

```python
from ag_ui_kit import PieChart

example = PieChart(
    title="Reasons for a return",
    unit="orders",
    labels=["Damaged", "Too late", "Wrong size"],
    values=[12, 7, 21],
)
```

______________________________________________________________________

## Full Circle

Without the ring, the parts reach the middle.

```python
full_circle = PieChart(
    title="Reasons for a return",
    unit="orders",
    labels=["Damaged", "Too late", "Wrong size"],
    values=[12, 7, 21],
    ring=False,
)
```

______________________________________________________________________

## Fields

| Field    | Type                         | Default  | Description                                                                             |
| -------- | ---------------------------- | -------- | --------------------------------------------------------------------------------------- |
| `title`  | `str or None`                | `None`   | A line above the chart                                                                  |
| `unit`   | `str or None`                | `None`   | Unit of the numbers, such as min                                                        |
| `text`   | `str or None`                | `None`   | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `labels` | `list[str]`                  | required | Names of the parts, in order                                                            |
| `values` | `list[int or float or None]` | required | One number for each label. None leaves the part out                                     |
| `ring`   | `bool`                       | `True`   | Whether the middle of the pie is empty. A terminal shows bars                           |

The first example as JSON

```json
{
  "type": "pie_chart",
  "title": "Reasons for a return",
  "unit": "orders",
  "labels": [
    "Damaged",
    "Too late",
    "Wrong size"
  ],
  "values": [
    12,
    7,
    21
  ]
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader reads the numbers as a table.

______________________________________________________________________

## In the Terminal

Each part is a bar with its share and its number, so `ring` changes nothing there.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/pie_chart_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/pie_chart_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/pie_chart_widget.py web
uv run --all-extras python docs/snippets/widgets/pie_chart_widget.py terminal
```
