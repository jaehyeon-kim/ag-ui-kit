# RadarChart

A few things compared by several numbers, each on an axis of its own. Use it to compare two or three things by several numbers of the same scale, such as marks from 1 to 5. [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md) shows the same numbers exactly, and [`BarChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/bar-chart/index.md) compares things by one number.

```python
from ag_ui_kit import RadarChart, Series

example = RadarChart(
    title="Two carriers",
    labels=["Price", "Speed", "Care", "Reach"],
    series=[
        Series(name="North Post", values=[4, 3, 5, 2]),
        Series(name="Quick Van", values=[2, 5, 3, 4]),
    ],
)
```

______________________________________________________________________

## End of the Axes

`max` is the number at the end of every axis. Without it, the largest value stands there, so that a chart of low marks looks like one of high marks.

```python
up_to_ten = RadarChart(
    title="Two carriers, marks up to 10",
    labels=["Price", "Speed", "Care", "Reach"],
    series=[
        Series(name="North Post", values=[4, 3, 5, 2]),
        Series(name="Quick Van", values=[2, 5, 3, 4]),
    ],
    max=10,
)
```

______________________________________________________________________

## Fields

[Chart Data](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/chart-data/index.md) shows the shared fields.

| Field    | Type                   | Default  | Description                                                                             |
| -------- | ---------------------- | -------- | --------------------------------------------------------------------------------------- |
| `title`  | `str or None`          | `None`   | A line above the chart                                                                  |
| `unit`   | `str or None`          | `None`   | Unit of the numbers, such as min                                                        |
| `text`   | `str or None`          | `None`   | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `labels` | `list[str]`            | required | Names of the points, from left to right                                                 |
| `series` | `list[Series]`         | required | The rows of numbers, each with one value for each label                                 |
| `max`    | `int or float or None` | `None`   | Number at the end of every axis. Without it, the largest value                          |

**`Series`:** One row of numbers in a chart, such as the waits of one day.

| Field    | Type                         | Default  | Description                                            |
| -------- | ---------------------------- | -------- | ------------------------------------------------------ |
| `name`   | `str`                        | required | Name of the series, for the legend                     |
| `values` | `list[int or float or None]` | required | One number for each label. None is a gap, never a zero |

The first example as JSON

```json
{
  "type": "radar_chart",
  "title": "Two carriers",
  "labels": [
    "Price",
    "Speed",
    "Care",
    "Reach"
  ],
  "series": [
    {
      "name": "North Post",
      "values": [
        4,
        3,
        5,
        2
      ]
    },
    {
      "name": "Quick Van",
      "values": [
        2,
        5,
        3,
        4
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

The numbers stand in a table, because a shape needs a finer drawing than a terminal has.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/radar_chart_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/radar_chart_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/radar_chart_widget.py web
uv run --all-extras python docs/snippets/widgets/radar_chart_widget.py terminal
```
