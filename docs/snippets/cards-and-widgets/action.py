"""A form whose button calls a function of the application."""

from ag_ui_kit import (
    Actions,
    Button,
    Card,
    ComponentRegistry,
    DateInput,
    Header,
    Input,
    Option,
    ScriptedAgent,
    Select,
)
from ag_ui_kit.client.scripted import call_tool, say

agent = ScriptedAgent(
    [
        [call_tool("get_order", {"order_id": 1042}, result={"id": 1042})],
        say("All right."),
    ],
    repeat=True,
)
cards = ComponentRegistry()

# --8<-- [start:action]
NOTES = {}


@cards.tool("get_order")
def order(result):
    """Draw a form for a note. Save checks the boxes, and Cancel does not."""
    reasons = ["The customer called", "The address is wrong"]
    reason = Select(
        id="reason",
        label="Reason",
        options=[Option(label=text, value=text) for text in reasons],
        look="list",
        required=True,
    )
    save = Button(id="save-note", label="Save", style="primary", value=result["id"])
    cancel = Button(id="cancel", label="Cancel", value="No note.", checks=False)
    return Card(
        widgets=[
            Header(text=f"Note on order {result['id']}"),
            reason,
            Input(id="note", label="Note", required=True),
            DateInput(
                id="day", label="Call back on", help="Leave it empty for no call"
            ),
            Actions(items=[save, cancel]),
        ]
    )


async def save_note(interaction, session):
    """Keep the answers, then tell the agent about them."""
    NOTES[interaction.value] = interaction.values
    await session.send(f"I saved a note on order {interaction.value}.")


actions = {"save-note": save_note}
# --8<-- [end:action]

options = {
    "title": "Shop Assistant",
    "cards": cards,
    "actions": actions,
    "suggestions": ["Show order 1042."],
}

if __name__ == "__main__":
    from ag_ui_kit import terminal

    terminal.run(agent, **options)
