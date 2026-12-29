"""Files that the user adds to a message."""

# --8<-- [start:example]
from ag_ui_kit import Attachments, ScriptedAgent
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent(
    [say("Thank you for the photo. A new parcel leaves today.")], repeat=True
)
options = {
    "title": "Shop Assistant",
    "attachments": Attachments(types=["image/*"], max_size=2_000_000, max_count=3),
}
# --8<-- [end:example]


if __name__ == "__main__":
    from open_chat import open_chat

    open_chat(agent, options)
