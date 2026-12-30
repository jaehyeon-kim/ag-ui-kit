"""Use it to see whether one number depends on another, such as the price of a parcel on its weight. `LineChart` suits points at even distances, such as hours.

Keyboard: It takes no focus. A screen reader reads the numbers as a table.

Terminal: The points stand between two axes. With several series, each has a sign of its own.
"""

# --8<-- [start:example]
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
# --8<-- [end:example]

# Names of the Axes: `x_label` and `y_label` say what the numbers are. `unit` belongs to
# the numbers from bottom to top.
# --8<-- [start:x_label]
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
# --8<-- [end:x_label]

# Several Series: Each kind of point has a colour, and a legend names the kinds.
# --8<-- [start:series]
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
# --8<-- [end:series]


if __name__ == "__main__":
    from show import show

    show(globals())
