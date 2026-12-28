"""A button that calls a function of the application, with a note that the user types."""

from ag_ui_kit import Actions, Button, Card, ComponentRegistry, Input, ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, say

agent = ScriptedAgent(
    [[call_tool("get_order", {"order_id": 1042}, result={"id": 1042})], say("Noted.")],
    repeat=True,
)
cards = ComponentRegistry()

# --8<-- [start:action]
NOTES = {}


@cards.tool("get_order")
def order(result):
    """Draw a box for a note, with a button that saves it."""
    save = Button(id="save-note", label="Save", value=result["id"])
    return Card(widgets=[Actions(items=[Input(id="note", label="Note"), save])])


async def save_note(interaction, session):
    """Keep the note, then tell the agent about it."""
    NOTES[interaction.value] = interaction.values["note"]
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
