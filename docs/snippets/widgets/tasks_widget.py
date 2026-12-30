"""Use it for the steps of a piece of work that goes on. `Progress` shows one number, and `Timeline` what happened and when. In a card of the shared state, the steps change as the agent works, as [Shared State](../../../guides/agents/shared-state.md) shows.

Keyboard: It takes no focus. A screen reader says the status of each step.

Terminal: Each status has a sign of its own, and nothing moves.
"""

# --8<-- [start:example]
from ag_ui_kit import Task, Tasks

example = Tasks(
    items=[
        Task(title="Read the orders", status="done"),
        Task(title="Print the labels", status="running"),
        Task(title="Tell the carrier"),
    ]
)
# --8<-- [end:example]

# Status: Each status has a sign and a colour. `waiting` is the default. A text below the
# title can give a reason.
# --8<-- [start:status]
every_status = Tasks(
    items=[
        Task(title="Read the orders", status="done"),
        Task(title="Check the stock", status="skipped", text="The stock is of today"),
        Task(title="Print the labels", status="failed", text="The printer is empty"),
        Task(title="Pack the parcels", status="running"),
        Task(title="Tell the carrier", status="waiting"),
    ]
)
# --8<-- [end:status]


if __name__ == "__main__":
    from show import show

    show(globals())
