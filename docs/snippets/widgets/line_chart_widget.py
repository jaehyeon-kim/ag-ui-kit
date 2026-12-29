"""Use it for numbers that change, such as orders over the hours of a day. `BarChart` compares things that have no order, and `Metrics` shows a trend beside one figure.

Keyboard: It takes no focus. A screen reader reads the numbers as a table.

Terminal: The lines consist of dots between two axes. Labels are left out where they have no room, and each series has a sign of its own.
"""

# --8<-- [start:example]
from ag_ui_kit import LineChart, Series

example = LineChart(
    labels=["09:00", "10:00", "11:00", "12:00", "13:00", "14:00"],
    series=[Series(name="Orders", values=[14, 22, 31, 27, 35, 30])],
)
# --8<-- [end:example]

# Several Series: Each series is a line of its own, and a legend names them.
# --8<-- [start:series]
two_days = LineChart(
    title="Orders by hour",
    labels=["09:00", "10:00", "11:00", "12:00", "13:00", "14:00"],
    series=[
        Series(name="Yesterday", values=[11, 16, 20, 26, 24, 18]),
        Series(name="Today", values=[14, 22, 31, 27, 35, 30]),
    ],
)
# --8<-- [end:series]

# Area: The area below each line is filled, which shows an amount and not only its change.
# --8<-- [start:area]
area = LineChart(
    title="Parcels in the warehouse",
    labels=["09:00", "10:00", "11:00", "12:00", "13:00", "14:00"],
    series=[Series(name="Parcels", values=[120, 168, 214, 190, 151, 96])],
    area=True,
)
# --8<-- [end:area]

# Stacked: Each line starts from the one below it, so that the top line is the sum.
# --8<-- [start:stacked]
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
# --8<-- [end:stacked]


if __name__ == "__main__":
    from show import show

    show(globals())
