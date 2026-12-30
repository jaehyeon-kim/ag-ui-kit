"""Use it for details that are not needed at first. `Tabs` divides a card into equal parts, and `Tree` opens on many levels. When a button finds a wrong answer in a closed part, the part opens.

Keyboard: Tab goes to the title, and Enter or Space opens and closes the part.

Terminal: Enter opens and closes the part.
"""

# --8<-- [start:example]
from ag_ui_kit import Collapsible, Text

example = Collapsible(
    title="How this was worked out",
    widgets=[Text(text="The wait is the mean of the last 200 orders.")],
)
# --8<-- [end:example]

# Open at First: With `open`, the user sees the widgets and can close them.
# --8<-- [start:open]
opened = Collapsible(
    title="How this was worked out",
    widgets=[Text(text="The wait is the mean of the last 200 orders.")],
    open=True,
)
# --8<-- [end:open]


if __name__ == "__main__":
    from show import show

    show(globals())
