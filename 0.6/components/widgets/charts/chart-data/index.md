# Chart Data

[`BarChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/bar-chart/index.md), [`LineChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/line-chart/index.md) and [`RadarChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/radar-chart/index.md) take the same data: `labels` and one or more `series`. Changing the name of the class is enough to change the chart. [`PieChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/pie-chart/index.md) has one row of `values` for its labels, [`ScatterChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/scatter-chart/index.md) has points of two numbers, [`GaugeChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/gauge-chart/index.md) has one number, and [`HeatmapChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/heatmap-chart/index.md) has a grid.

```python
from ag_ui_kit import BarChart, LineChart, Series

example = LineChart(
    labels=["Mon", "Tue", "Wed", "Thu", "Fri"],
    series=[
        Series(name="Main Street", values=[31, 42, 28, 39, 50]),
        Series(name="Harbour", values=[18, 21, 25, 19, 30]),
    ],
)
```

______________________________________________________________________

## Missing Values

None is a gap, never a zero. A series whose number of values differs from the number of labels is refused, and the error names the series.

```python
with_gap = LineChart(
    labels=["Mon", "Tue", "Wed", "Thu", "Fri"],
    series=[Series(name="Main Street", values=[31, 42, None, 39, 50])],
)
```

______________________________________________________________________

## Title, Unit and Text

Every chart has these three fields. The `text` says what the chart shows. A screen reader reads it, and the terminal shows it below the chart.

```python
described = BarChart(
    title="Wait for a packer",
    unit="min",
    labels=["Mon", "Tue", "Wed"],
    series=[Series(name="Wait", values=[12, 18, 9])],
    text="The wait was longest on Tuesday, with 18 minutes.",
)
```

______________________________________________________________________

## From Records

`from_records` takes a list of dictionaries, as a tool returns it. `labels` is the key that names the points, and `series` names the keys with numbers. The other settings of the chart follow.

```python
days = [
    {"day": "Mon", "post": 18, "van": 9},
    {"day": "Tue", "post": 25, "van": 12},
    {"day": "Wed", "post": 14, "van": 10},
]

from_records = BarChart.from_records(
    days,
    labels="day",
    series={"post": "North Post", "van": "Quick Van"},
    title="Orders by carrier",
    stacked=True,
)
```

______________________________________________________________________

## Fields

| Field    | Type           | Default  | Description                                                                             |
| -------- | -------------- | -------- | --------------------------------------------------------------------------------------- |
| `title`  | `str or None`  | `None`   | A line above the chart                                                                  |
| `unit`   | `str or None`  | `None`   | Unit of the numbers, such as min                                                        |
| `text`   | `str or None`  | `None`   | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `labels` | `list[str]`    | required | Names of the points, from left to right                                                 |
| `series` | `list[Series]` | required | The rows of numbers, each with one value for each label                                 |

**`Series`:** One row of numbers in a chart, such as the waits of one day.

| Field    | Type                         | Default  | Description                                            |
| -------- | ---------------------------- | -------- | ------------------------------------------------------ |
| `name`   | `str`                        | required | Name of the series, for the legend                     |
| `values` | `list[int or float or None]` | required | One number for each label. None is a gap, never a zero |

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/chart_data.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/chart_data.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/chart_data.py web
uv run --all-extras python docs/snippets/widgets/chart_data.py terminal
```
