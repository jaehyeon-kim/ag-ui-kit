# LineChart

Numbers as lines, to show how they change. Use it for numbers that change, such as orders over the hours of a day. [`BarChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/bar-chart/index.md) compares things that have no order, and [`Metrics`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/metrics/index.md) shows a trend beside one figure.

```python
from ag_ui_kit import LineChart, Series

example = LineChart(
    labels=["09:00", "10:00", "11:00", "12:00", "13:00", "14:00"],
    series=[Series(name="Orders", values=[14, 22, 31, 27, 35, 30])],
)
```

______________________________________________________________________

## Several Series

Each series is a line of its own, and a legend names them.

```python
two_days = LineChart(
    title="Orders by hour",
    labels=["09:00", "10:00", "11:00", "12:00", "13:00", "14:00"],
    series=[
        Series(name="Yesterday", values=[11, 16, 20, 26, 24, 18]),
        Series(name="Today", values=[14, 22, 31, 27, 35, 30]),
    ],
)
```

______________________________________________________________________

## Area

The area below each line is filled, which shows an amount and not only its change.

```python
area = LineChart(
    title="Parcels in the warehouse",
    labels=["09:00", "10:00", "11:00", "12:00", "13:00", "14:00"],
    series=[Series(name="Parcels", values=[120, 168, 214, 190, 151, 96])],
    area=True,
)
```

______________________________________________________________________

## Stacked

Each line starts from the one below it, so that the top line is the sum.

```python
stacked = LineChart(
    title="Orders by carrier",
    labels=["09:00", "10:00", "11:00", "12:00", "13:00", "14:00"],
    series=[
        Series(name="North Post", values=[9, 13, 18, 15, 21, 17]),
        Series(name="Quick Van", values=[5, 9, 13, 12, 14, 13]),
    ],
    area=True,
    stacked=True,
)
```

______________________________________________________________________

## Fields

[Chart Data](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/chart-data/index.md) shows the shared fields.

| Field     | Type           | Default  | Description                                                                             |
| --------- | -------------- | -------- | --------------------------------------------------------------------------------------- |
| `title`   | `str or None`  | `None`   | A line above the chart                                                                  |
| `unit`    | `str or None`  | `None`   | Unit of the numbers, such as min                                                        |
| `text`    | `str or None`  | `None`   | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `labels`  | `list[str]`    | required | Names of the points, from left to right                                                 |
| `series`  | `list[Series]` | required | The rows of numbers, each with one value for each label                                 |
| `stacked` | `bool`         | `False`  | Whether the series stand on top of each other, for the sum of them                      |
| `area`    | `bool`         | `False`  | Whether the area below each line is filled                                              |

**`Series`:** One row of numbers in a chart, such as the waits of one day.

| Field    | Type                         | Default  | Description                                            |
| -------- | ---------------------------- | -------- | ------------------------------------------------------ |
| `name`   | `str`                        | required | Name of the series, for the legend                     |
| `values` | `list[int or float or None]` | required | One number for each label. None is a gap, never a zero |

The first example as JSON

```json
{
  "type": "line_chart",
  "labels": [
    "09:00",
    "10:00",
    "11:00",
    "12:00",
    "13:00",
    "14:00"
  ],
  "series": [
    {
      "name": "Orders",
      "values": [
        14,
        22,
        31,
        27,
        35,
        30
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

The lines consist of dots between two axes. Labels are left out where they have no room, and each series has a sign of its own.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/line_chart_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/line_chart_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/line_chart_widget.py web
uv run --all-extras python docs/snippets/widgets/line_chart_widget.py terminal
```
