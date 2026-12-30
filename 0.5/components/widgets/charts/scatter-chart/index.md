# ScatterChart

Points with two numbers each, to show whether one depends on the other. Use it to see whether one number depends on another, such as the price of a parcel on its weight. [`LineChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/line-chart/index.md) suits points at even distances, such as hours.

```python
from ag_ui_kit import Point, PointSeries, ScatterChart

example = ScatterChart(
    series=[
        PointSeries(
            name="Parcels",
            points=[
                Point(x=1, y=4),
                Point(x=2.5, y=6),
                Point(x=4, y=6.5),
                Point(x=8, y=11),
            ],
        )
    ],
)
```

______________________________________________________________________

## Names of the Axes

`x_label` and `y_label` say what the numbers are. `unit` belongs to the numbers from bottom to top.

```python
named_axes = ScatterChart(
    title="Weight and price",
    x_label="Weight in kg",
    y_label="Price",
    unit="USD",
    series=[
        PointSeries(
            name="Parcels",
            points=[
                Point(x=1, y=4),
                Point(x=2.5, y=6),
                Point(x=4, y=6.5),
                Point(x=8, y=11),
            ],
        )
    ],
)
```

______________________________________________________________________

## Several Series

Each kind of point has a colour, and a legend names the kinds.

```python
weights = [1, 2, 3, 5, 7, 9]

two_carriers = ScatterChart(
    title="Weight and price of two carriers",
    x_label="Weight in kg",
    y_label="Price",
    unit="USD",
    series=[
        PointSeries(name="North Post", points=[Point(x=w, y=3 + w) for w in weights]),
        PointSeries(
            name="Quick Van", points=[Point(x=w, y=6 + w * 0.4) for w in weights]
        ),
    ],
)
```

______________________________________________________________________

## Fields

| Field     | Type                | Default  | Description                                                                             |
| --------- | ------------------- | -------- | --------------------------------------------------------------------------------------- |
| `title`   | `str or None`       | `None`   | A line above the chart                                                                  |
| `unit`    | `str or None`       | `None`   | Unit of the numbers, such as min                                                        |
| `text`    | `str or None`       | `None`   | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `series`  | `list[PointSeries]` | required | The points, one list for each kind                                                      |
| `x_label` | `str or None`       | `None`   | What the numbers from left to right are                                                 |
| `y_label` | `str or None`       | `None`   | What the numbers from bottom to top are, which `unit` belongs to                        |

**`PointSeries`:** Points of one kind in a `ScatterChart`.

| Field    | Type          | Default  | Description                        |
| -------- | ------------- | -------- | ---------------------------------- |
| `name`   | `str`         | required | Name of the series, for the legend |
| `points` | `list[Point]` | required | The points, in any order           |

**`Point`:** One point of a `ScatterChart`.

| Field | Type           | Default  | Description              |
| ----- | -------------- | -------- | ------------------------ |
| `x`   | `int or float` | required | Place from left to right |
| `y`   | `int or float` | required | Place from bottom to top |

The first example as JSON

```json
{
  "type": "scatter_chart",
  "series": [
    {
      "name": "Parcels",
      "points": [
        {
          "x": 1,
          "y": 4
        },
        {
          "x": 2.5,
          "y": 6
        },
        {
          "x": 4,
          "y": 6.5
        },
        {
          "x": 8,
          "y": 11
        }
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

The points stand between two axes. With several series, each has a sign of its own.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/scatter_chart_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/scatter_chart_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/scatter_chart_widget.py web
uv run --all-extras python docs/snippets/widgets/scatter_chart_widget.py terminal
```
