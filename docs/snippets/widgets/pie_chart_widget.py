"""Use it for up to about five parts of a whole. `BarChart` is easier to read for more parts, and for parts of nearly the same size.

Keyboard: It takes no focus. A screen reader reads the numbers as a table.

Terminal: Each part is a bar with its share and its number, so `ring` changes nothing there.
"""

# --8<-- [start:example]
from ag_ui_kit import PieChart

example = PieChart(
    title="Reasons for a return",
    unit="orders",
    labels=["Damaged", "Too late", "Wrong size"],
    values=[12, 7, 21],
)
# --8<-- [end:example]

# Full Circle: Without the ring, the parts reach the middle.
# --8<-- [start:ring]
full_circle = PieChart(
    title="Reasons for a return",
    unit="orders",
    labels=["Damaged", "Too late", "Wrong size"],
    values=[12, 7, 21],
    ring=False,
)
# --8<-- [end:ring]


if __name__ == "__main__":
    from show import show

    show(globals())
