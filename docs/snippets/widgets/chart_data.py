"""`BarChart`, `LineChart` and `RadarChart` take the same data: `labels` and one or more `series`. Changing the name of the class is enough to change the chart. `PieChart` has one row of `values` for its labels, `ScatterChart` has points of two numbers, `GaugeChart` has one number, and `HeatmapChart` has a grid."""

# --8<-- [start:example]
from ag_ui_kit import BarChart, LineChart, Series

example = LineChart(
    labels=["Mon", "Tue", "Wed", "Thu", "Fri"],
    series=[
        Series(name="Main Street", values=[31, 42, 28, 39, 50]),
        Series(name="Harbour", values=[18, 21, 25, 19, 30]),
    ],
)
# --8<-- [end:example]

# Missing Values: None is a gap, never a zero. A series whose number of values differs from
# the number of labels is refused, and the error names the series.
# --8<-- [start:values]
with_gap = LineChart(
    labels=["Mon", "Tue", "Wed", "Thu", "Fri"],
    series=[Series(name="Main Street", values=[31, 42, None, 39, 50])],
)
# --8<-- [end:values]

# Title, Unit and Text: Every chart has these three fields. The `text` says what the chart
# shows. A screen reader reads it, and the terminal shows it below the chart.
# --8<-- [start:text]
described = BarChart(
    title="Wait for a packer",
    unit="min",
    labels=["Mon", "Tue", "Wed"],
    series=[Series(name="Wait", values=[12, 18, 9])],
    text="The wait was longest on Tuesday, with 18 minutes.",
)
# --8<-- [end:text]

# From Records: `from_records` takes a list of dictionaries, as a tool returns it. `labels`
# is the key that names the points, and `series` names the keys with numbers. The other
# settings of the chart follow.
# --8<-- [start:from_records]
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
# --8<-- [end:from_records]


if __name__ == "__main__":
    from show import show

    show(globals())
