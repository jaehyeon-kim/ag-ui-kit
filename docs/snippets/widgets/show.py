"""Shows the examples of a widget in a chat, and answers with what a click sends.

python docs/snippets/widgets/table_widget.py web
python docs/snippets/widgets/table_widget.py terminal
"""

import sys

from ag_ui_kit import Card, ComponentRegistry, ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, say
from ag_ui_kit.models import WIDGETS, walk

QUESTION = "Show the examples."


def cards_of(names):
    """Put each example of a file into a card, unless it is one already."""
    found = {}
    for name, value in names.items():
        if isinstance(value, Card):
            found[name] = value
        elif isinstance(value, WIDGETS):
            found[name] = Card(widgets=[value])
    return found


def chat_of(names):
    """Make a chat that shows the examples, as an agent and the options of a channel."""
    examples = cards_of(names)
    cards = ComponentRegistry()

    @cards.tool("show_example")
    def draw(name):
        return examples[name]

    def answer(run_input):
        """Call a tool for each example, and repeat every other message."""
        text = run_input.messages[-1].content
        if text != QUESTION:
            return say(text)
        return [call_tool("show_example", {}, result=name) for name in examples]

    async def tell(interaction, session):
        """Send what a click carries as a message."""
        await session.send(f"`{interaction.value!r}` with `{interaction.values}`")

    placed = [
        place.widget for card in examples.values() for place in walk(card.widgets)
    ]
    return ScriptedAgent([answer], repeat=True), {
        "title": "Widgets",
        "cards": cards,
        "actions": {widget.id: tell for widget in placed if hasattr(widget, "id")},
        "media": names.get("media"),
        "suggestions": [QUESTION],
    }


def show(names):
    """Open the chat in the channel that the command names."""
    agent, options = chat_of(names)
    if "terminal" in sys.argv:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
    else:
        from ag_ui_kit import web

        web.run(agent, **options)
