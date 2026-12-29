"""Use it to compare two or three things by several numbers of the same scale, such as marks from 1 to 5. `Table` shows the same numbers exactly, and `BarChart` compares things by one number.

Keyboard: It takes no focus. A screen reader reads the numbers as a table.

Terminal: The numbers stand in a table, because a shape needs a finer drawing than a terminal has.
"""

# --8<-- [start:example]
from ag_ui_kit import RadarChart, Series

example = RadarChart(
    title="Two carriers",
    labels=["Price", "Speed", "Care", "Reach"],
    series=[
        Series(name="North Post", values=[4, 3, 5, 2]),
        Series(name="Quick Van", values=[2, 5, 3, 4]),
    ],
)
# --8<-- [end:example]

# End of the Axes: `max` is the number at the end of every axis. Without it, the largest
# value stands there, so that a chart of low marks looks like one of high marks.
# --8<-- [start:max]
up_to_ten = RadarChart(
    title="Two carriers, marks up to 10",
    labels=["Price", "Speed", "Care", "Reach"],
    series=[
        Series(name="North Post", values=[4, 3, 5, 2]),
        Series(name="Quick Van", values=[2, 5, 3, 4]),
    ],
    max=10,
)
# --8<-- [end:max]


if __name__ == "__main__":
    from show import show

    show(globals())
