"""Use it to compare a few things. `LineChart` suits a change over many points in time, and `PieChart` the parts of a whole.

Keyboard: It takes no focus. A screen reader reads the numbers as a table.

Terminal: The bars always go from left to right, each with its number, so `horizontal` changes nothing there. Series differ by a name, and the parts of a stacked bar by a sign.
"""

# --8<-- [start:example]
from ag_ui_kit import BarChart, Series

example = BarChart(
    labels=["Mon", "Tue", "Wed", "Thu"],
    series=[Series(name="Orders", values=[31, 42, 28, 39])],
)
# --8<-- [end:example]

# Several Series: The bars of each label stand side by side, and a legend names the series.
# --8<-- [start:series]
two_weeks = BarChart(
    title="Wait for a packer",
    unit="min",
    labels=["Mon", "Tue", "Wed", "Thu"],
    series=[
        Series(name="Last week", values=[10, 11, 14, 12]),
        Series(name="This week", values=[12, 18, 16, 9]),
    ],
)
# --8<-- [end:series]

# Stacked: The series stand on top of each other, so that the height of a bar is their sum.
# --8<-- [start:stacked]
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
# --8<-- [end:stacked]

# Horizontal: The bars go from left to right, which leaves room for long labels.
# --8<-- [start:horizontal]
horizontal = BarChart(
    title="Reasons for a return",
    unit="orders",
    labels=["Damaged on the way", "Arrived too late", "Wrong size", "Not as shown"],
    series=[Series(name="Returns", values=[12, 7, 21, 4])],
    horizontal=True,
)
# --8<-- [end:horizontal]


if __name__ == "__main__":
    from show import show

    show(globals())
