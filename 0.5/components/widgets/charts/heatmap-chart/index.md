# HeatmapChart

A grid whose cells are darker the higher their number is. Use it to find the high and the low places in many numbers, such as the busy hours of a week. [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md) is easier to read when the exact numbers matter.

```python
from ag_ui_kit import HeatmapChart

example = HeatmapChart(
    title="Orders by day and hour",
    columns=["09:00", "11:00", "13:00", "15:00", "17:00"],
    rows=["Mon", "Tue", "Wed"],
    values=[[4, 18, 26, 9, 3], [6, 12, 31, 14, 5], [2, 9, 17, None, 4]],
)
```

______________________________________________________________________

## Fields

| Field     | Type                               | Default  | Description                                                                             |
| --------- | ---------------------------------- | -------- | --------------------------------------------------------------------------------------- |
| `title`   | `str or None`                      | `None`   | A line above the chart                                                                  |
| `unit`    | `str or None`                      | `None`   | Unit of the numbers, such as min                                                        |
| `text`    | `str or None`                      | `None`   | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `columns` | `list[str]`                        | required | Names of the columns, from left to right                                                |
| `rows`    | `list[str]`                        | required | Names of the rows, from top to bottom                                                   |
| `values`  | `list[list[int or float or None]]` | required | One list for each row, with one number for each column. None is an empty cell           |

The first example as JSON

```json
{
  "type": "heatmap_chart",
  "title": "Orders by day and hour",
  "columns": [
    "09:00",
    "11:00",
    "13:00",
    "15:00",
    "17:00"
  ],
  "rows": [
    "Mon",
    "Tue",
    "Wed"
  ],
  "values": [
    [
      4,
      18,
      26,
      9,
      3
    ],
    [
      6,
      12,
      31,
      14,
      5
    ],
    [
      2,
      9,
      17,
      null,
      4
    ]
  ]
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader reads the numbers as a table.

______________________________________________________________________

## In the Terminal

The numbers stand in a table, each on a ground that is stronger the higher it is.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/heatmap_chart_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/heatmap_chart_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/heatmap_chart_widget.py web
uv run --all-extras python docs/snippets/widgets/heatmap_chart_widget.py terminal
```
