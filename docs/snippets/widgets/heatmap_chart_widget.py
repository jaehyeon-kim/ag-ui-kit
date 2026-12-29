"""Use it to find the high and the low places in many numbers, such as the busy hours of a week. `Table` is easier to read when the exact numbers matter.

Keyboard: It takes no focus. A screen reader reads the numbers as a table.

Terminal: The numbers stand in a table, each on a ground that is stronger the higher it is.
"""

# --8<-- [start:example]
from ag_ui_kit import HeatmapChart

example = HeatmapChart(
    title="Orders by day and hour",
    columns=["09:00", "11:00", "13:00", "15:00", "17:00"],
    rows=["Mon", "Tue", "Wed"],
    values=[[4, 18, 26, 9, 3], [6, 12, 31, 14, 5], [2, 9, 17, None, 4]],
)
# --8<-- [end:example]


if __name__ == "__main__":
    from show import show

    show(globals())
