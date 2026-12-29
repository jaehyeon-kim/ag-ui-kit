"""Use it for a time of the day. `DateInput` with `time` takes the day too.

Keyboard: Tab goes to the hours and the minutes, and the arrow keys change each of them.

Terminal: The time is typed as `14:30`.
"""

# --8<-- [start:example]
from ag_ui_kit import TimeInput

example = TimeInput(id="pickup", label="Time of the pickup", value="14:30")
# --8<-- [end:example]

# Limits: `min` and `max` are the earliest and the latest time that a button sends.
# --8<-- [start:min]
opening_hours = TimeInput(
    id="visit",
    label="Visit",
    help="The shop is open from 08:00 to 18:00.",
    value="09:15",
    min="08:00",
    max="18:00",
)
# --8<-- [end:min]


if __name__ == "__main__":
    from show import show

    show(globals())
