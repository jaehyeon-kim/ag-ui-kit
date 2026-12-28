"""The chat as part of a Textual program: a key of its own that asks for the late orders."""

from typing import ClassVar

from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import say
from ag_ui_kit.terminal import ChatApp

agent = ScriptedAgent([say("Orders 1041, 1042 and 1044 are late.")], repeat=True)


# --8<-- [start:app]
class ShopApp(ChatApp):
    """The chat, with F2 for the question that the staff asks most."""

    BINDINGS: ClassVar = [("f2", "ask_late", "Late orders")]

    def action_ask_late(self):
        """Send the question as the user's message."""
        self.ask("Which orders are late?")


if __name__ == "__main__":
    ShopApp(agent, title="Shop Assistant").run()
# --8<-- [end:app]
