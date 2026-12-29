"""Use it for one number between two ends, such as how full a warehouse is. `Progress` shows how far a piece of work has come, and `Metrics` a figure without an end.

Keyboard: It takes no focus. A screen reader reads the number, its ends and its limits.

Terminal: The gauge is a bar with its two ends. The limits stand below it, each with its sign.
"""

# --8<-- [start:example]
from ag_ui_kit import Card, GaugeChart, Limit

example = GaugeChart(value=62, unit="%", label="Shelves in use")
# --8<-- [end:example]

# Limits: From each limit on, the colour has another meaning. The number takes the colour
# of the last limit that it has passed.
# --8<-- [start:limits]
limits = Card(
    widgets=[
        GaugeChart(
            title="Warehouse",
            value=82,
            unit="%",
            limits=[
                Limit(value=0, style="success"),
                Limit(value=75, style="warning"),
                Limit(value=90, style="danger"),
            ],
        ),
        GaugeChart(
            title="Van",
            value=45,
            unit="%",
            limits=[
                Limit(value=0, style="muted"),
                Limit(value=30, style="info"),
                Limit(value=80, style="normal"),
            ],
        ),
    ]
)
# --8<-- [end:limits]

# Other Ends: `min` and `max` are the numbers at both ends, which are 0 and 100 without
# them.
# --8<-- [start:min]
cold_room = GaugeChart(
    title="Cold room", value=-6, unit="°C", min=-20, max=10, label="Now"
)
# --8<-- [end:min]


if __name__ == "__main__":
    from show import show

    show(globals())
