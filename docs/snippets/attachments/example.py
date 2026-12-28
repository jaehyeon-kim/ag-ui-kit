"""Lets the user send photos and PDF files. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import Attachments, ScriptedAgent
from ag_ui_kit.client.scripted import say


def look(run_input):
    """Answer with what the agent got. A real agent gives the files to its model."""
    content = run_input.messages[-1].content
    if isinstance(content, str):  # a message without files is a text
        return say("Please add a photo of the parcel.")
    names = [part.metadata["filename"] for part in content if part.type != "text"]
    return say(f"Thank you, I got **{', '.join(names)}**. A new parcel leaves today.")


agent = ScriptedAgent([look], repeat=True, delay=0.05)

# --8<-- [start:attachments]
photos = Attachments(
    types=["image/*", "application/pdf"], max_size=2_000_000, max_count=3
)
options = {"title": "Shop Assistant", "attachments": photos}
# --8<-- [end:attachments]

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
