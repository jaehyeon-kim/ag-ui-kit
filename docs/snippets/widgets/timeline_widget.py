"""Use it for what happened, with the first event at the top. `Tasks` shows what is still to do.

Keyboard: It takes no focus.

Terminal: A line joins the signs at the left, and the time stands before the title.
"""

# --8<-- [start:example]
from ag_ui_kit import Timeline, TimelineEvent

example = Timeline(
    events=[
        TimelineEvent(time="Mon 09:12", title="Order received"),
        TimelineEvent(time="Mon 15:40", title="Packed", text="By Lena Fischer"),
        TimelineEvent(time="Tue 08:05", title="Handed to the carrier"),
    ]
)
# --8<-- [end:example]

# Style: The style is the meaning of an event, which gives it a colour and a sign. `normal`
# is the default.
# --8<-- [start:style]
styles = Timeline(
    events=[
        TimelineEvent(time="Mon", title="Order received", style="normal"),
        TimelineEvent(time="Mon", title="Note read", style="muted"),
        TimelineEvent(time="Tue", title="New address given", style="info"),
        TimelineEvent(time="Tue", title="Packed", style="success"),
        TimelineEvent(time="Wed", title="Late", style="warning"),
        TimelineEvent(time="Fri", title="Lost", style="danger"),
    ]
)
# --8<-- [end:style]


if __name__ == "__main__":
    from show import show

    show(globals())
