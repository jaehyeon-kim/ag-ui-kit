"""Use it for up to about six figures at the top of a card. `Fields` suits values that are no figures, and `LineChart` a change that the user should read exactly.

Keyboard: It takes no focus. A screen reader says whether a figure rose or fell.

Terminal: As many figures stand side by side as have room. A trend is a row of small bars.
"""

# --8<-- [start:example]
from ag_ui_kit import Metric, Metrics

example = Metrics(
    items=[
        Metric(label="Orders", value=1284),
        Metric(label="Wait for a packer", value=9.5, unit="min"),
        Metric(label="Late", value="3 of 14"),
    ]
)
# --8<-- [end:example]

# Change: `change` says how the figure differs from an earlier one. A minus at its start is
# a fall.
# --8<-- [start:change]
changes = Metrics(
    items=[
        Metric(label="Orders", value=1284, change="+12 %"),
        Metric(label="Parcels", value=1410, change="-3 %"),
    ]
)
# --8<-- [end:change]

# Good or Bad: `better` says whether a rise or a fall is good. The change is then green or
# red.
# --8<-- [start:better]
good_and_bad = Metrics(
    items=[
        Metric(label="Orders", value=1284, change="+12 %", better="up"),
        Metric(label="Wait", value=9.5, unit="min", change="+2.5", better="down"),
        Metric(label="Returns", value=40, change="-8", better="down"),
    ]
)
# --8<-- [end:better]

# Trend: The earlier numbers become a small line below the figure. None is a gap in it.
# --8<-- [start:trend]
trends = Metrics(
    items=[
        Metric(label="Orders", value=1284, trend=[980, 1010, 940, 1130, 1284]),
        Metric(
            label="Wait",
            value=9.5,
            unit="min",
            better="down",
            trend=[18, 16, 17, 12, 9.5],
        ),
    ]
)
# --8<-- [end:trend]


if __name__ == "__main__":
    from show import show

    show(globals())
