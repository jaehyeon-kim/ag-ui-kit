"""A Textual widget in place of a card."""

from math import ceil
from time import monotonic

from textual.widgets import Digits

from ag_ui_kit import ComponentRegistry, ScriptedAgent, terminal
from ag_ui_kit.client.scripted import call_tool, say

agent = ScriptedAgent(
    [[call_tool("next_pick_up", result={"minutes": 45}), say("Pack 1042 first.")]],
    repeat=True,
)


# --8<-- [start:component]
class Countdown(Digits):
    """A clock that runs backwards, in hours and minutes."""

    def __init__(self, minutes):
        self.end = monotonic() + minutes * 60
        super().__init__(self.left())

    def on_mount(self):
        """Look at the time every second."""
        self.set_interval(1, lambda: self.update(self.left()))

    def left(self):
        """Return the time that is left."""
        minutes = max(0, ceil((self.end - monotonic()) / 60))
        return f"{minutes // 60}:{minutes % 60:02}"


components = ComponentRegistry()


@components.tool("next_pick_up")
def next_pick_up(result):
    """Count down to the carrier."""
    return Countdown(result["minutes"])


# --8<-- [end:component]

# --8<-- [start:run]
if __name__ == "__main__":
    terminal.run(
        agent,
        title="Shop Assistant",
        components=components,
        suggestions=["When does the carrier come?"],
    )
# --8<-- [end:run]
