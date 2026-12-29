"""Commands that the user starts with a slash in the message box."""

# --8<-- [start:example]
from ag_ui_kit import Command, ScriptedAgent
from ag_ui_kit.client.scripted import say


def late(argument, session):
    """Send a question. The text after the name of the command is the argument."""
    return f"Which orders of {argument or 'all shops'} are late?"


async def new(argument, session):
    """Start again. A command that returns nothing sends nothing."""
    await session.new()


agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)
options = {
    "title": "Shop Assistant",
    "commands": [
        Command("late", "Ask for the late orders of a shop", late),
        Command("new", "Start a new conversation", new),
    ],
}
# --8<-- [end:example]


if __name__ == "__main__":
    from open_chat import open_chat

    open_chat(agent, options)
