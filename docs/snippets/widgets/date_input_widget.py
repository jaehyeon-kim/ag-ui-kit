"""Use it for a day. `TimeInput` takes a time of the day, and `Select` suits a few days to pick from.

Keyboard: Tab goes to the day, the month and the year, and the arrow keys change each of them. Most browsers have a button behind the date that opens a calendar.

Terminal: The date is typed as `2026-12-30`, and there is no calendar. With `time`, it is `2026-12-30T14:30`.
"""

# --8<-- [start:example]
from ag_ui_kit import DateInput

example = DateInput(id="delivery", label="Day of the delivery", value="2026-12-30")
# --8<-- [end:example]

# Date with Its Time: With `time`, the box takes the time of the day too.
# --8<-- [start:time]
with_time = DateInput(id="pickup", label="Pickup", value="2026-12-30T14:30", time=True)
# --8<-- [end:time]

# Range: With `range`, the user gives a first and a last day, and the answer is a list of
# both.
# --8<-- [start:range]
holiday = DateInput(
    id="holiday",
    label="Shop closed",
    value=["2026-12-24", "2026-12-31"],
    range=True,
)
# --8<-- [end:range]

# Limits: `min` and `max` are the earliest and the latest day. The calendar of the browser
# offers no other.
# --8<-- [start:min]
this_week = DateInput(
    id="day",
    label="Day of the delivery",
    value="2026-12-30",
    min="2026-12-28",
    max="2026-12-31",
)
# --8<-- [end:min]


if __name__ == "__main__":
    from show import show

    show(globals())
