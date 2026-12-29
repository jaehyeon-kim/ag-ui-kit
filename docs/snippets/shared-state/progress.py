"""Steps that change while the agent works. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import Card, ComponentRegistry, Progress, ScriptedAgent, Task, Tasks
from ag_ui_kit.client.scripted import patch_state, say, set_state

# --8<-- [start:script]
TITLES = ["Find the parcel", "Ask the carrier", "Book a new day"]


def change(number, status):
    """Send only the new status of one step."""
    path = f"/steps/{number}/status"
    return patch_state([{"op": "replace", "path": path, "value": status}])


agent = ScriptedAgent(
    [
        [
            set_state({"steps": [{"title": t, "status": "waiting"} for t in TITLES]}),
            *[
                change(number, status)
                for number in range(len(TITLES))
                for status in ("running", "done")
            ],
            say("Order 1042 arrives on Friday."),
        ]
    ],
    repeat=True,
    delay=0.5,
)
# --8<-- [end:script]

# --8<-- [start:card]
cards = ComponentRegistry()


@cards.state("/steps")
def steps(items):
    """Draw how far the work has come."""
    done = sum(item["status"] == "done" for item in items)
    tasks = [Task(title=item["title"], status=item["status"]) for item in items]
    bar = Progress(label="Late order 1042", value=done, max=len(items))
    return Card(widgets=[bar, Tasks(items=tasks)])


# --8<-- [end:card]

options = {
    "title": "Shop Assistant",
    "cards": cards,
    "suggestions": ["Send order 1042 again."],
}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
