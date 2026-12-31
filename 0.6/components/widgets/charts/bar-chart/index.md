# BarChart

Numbers as bars, to compare a few things with each other. Use it to compare a few things. [`LineChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/line-chart/index.md) suits a change over many points in time, and [`PieChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/pie-chart/index.md) the parts of a whole.

```python
from ag_ui_kit import BarChart, Series

example = BarChart(
    labels=["Mon", "Tue", "Wed", "Thu"],
    series=[Series(name="Orders", values=[31, 42, 28, 39])],
)
```

______________________________________________________________________

## Several Series

The bars of each label stand side by side, and a legend names the series.

```python
two_weeks = BarChart(
    title="Wait for a packer",
    unit="min",
    labels=["Mon", "Tue", "Wed", "Thu"],
    series=[
        Series(name="Last week", values=[10, 11, 14, 12]),
        Series(name="This week", values=[12, 18, 16, 9]),
    ],
)
```

______________________________________________________________________

## Stacked

The series stand on top of each other, so that the height of a bar is their sum.

```python
stacked = BarChart(
    title="Orders by carrier",
    labels=["Mon", "Tue", "Wed", "Thu"],
    series=[
        Series(name="North Post", values=[18, 25, 14, 20]),
        Series(name="Quick Van", values=[9, 12, 10, 13]),
        Series(name="Collected", values=[4, 5, 4, 6]),
    ],
    stacked=True,
)
```

______________________________________________________________________

## Horizontal

The bars go from left to right, which leaves room for long labels.

```python
horizontal = BarChart(
    title="Reasons for a return",
    unit="orders",
    labels=["Damaged on the way", "Arrived too late", "Wrong size", "Not as shown"],
    series=[Series(name="Returns", values=[12, 7, 21, 4])],
    horizontal=True,
)
```

______________________________________________________________________

## Fields

[Chart Data](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/chart-data/index.md) shows the shared fields.

| Field        | Type           | Default  | Description                                                                                                 |
| ------------ | -------------- | -------- | ----------------------------------------------------------------------------------------------------------- |
| `title`      | `str or None`  | `None`   | A line above the chart                                                                                      |
| `unit`       | `str or None`  | `None`   | Unit of the numbers, such as min                                                                            |
| `text`       | `str or None`  | `None`   | What the chart shows, for a screen reader and as a line below the chart in the terminal                     |
| `labels`     | `list[str]`    | required | Names of the points, from left to right                                                                     |
| `series`     | `list[Series]` | required | The rows of numbers, each with one value for each label                                                     |
| `stacked`    | `bool`         | `False`  | Whether the series stand on top of each other, for the sum of them                                          |
| `horizontal` | `bool`         | `False`  | Whether the bars go from left to right, which leaves room for long labels. The bars of a terminal always do |

**`Series`:** One row of numbers in a chart, such as the waits of one day.

| Field    | Type                         | Default  | Description                                            |
| -------- | ---------------------------- | -------- | ------------------------------------------------------ |
| `name`   | `str`                        | required | Name of the series, for the legend                     |
| `values` | `list[int or float or None]` | required | One number for each label. None is a gap, never a zero |

The first example as JSON

```json
{
  "type": "bar_chart",
  "labels": [
    "Mon",
    "Tue",
    "Wed",
    "Thu"
  ],
  "series": [
    {
      "name": "Orders",
      "values": [
        31,
        42,
        28,
        39
      ]
    }
  ]
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader reads the numbers as a table.

______________________________________________________________________

## In the Terminal

The bars always go from left to right, each with its number, so `horizontal` changes nothing there. Series differ by a name, and the parts of a stacked bar by a sign.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/bar_chart_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/bar_chart_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/bar_chart_widget.py web
uv run --all-extras python docs/snippets/widgets/bar_chart_widget.py terminal
```
