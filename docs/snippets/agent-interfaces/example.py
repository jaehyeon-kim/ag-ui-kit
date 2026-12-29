"""Shows a form that the agent of a shop makes, and answers when it is sent."""

import json
import sys
from pathlib import Path

from ag_ui_kit import A2UI, ScriptedAgent, web
from ag_ui_kit.client.scripted import call_tool, say

sys.path.insert(0, str(Path(__file__).parent))
from form import FORM


# --8<-- [start:action]
def booked(run_input):
    """Read the pressed button from the user's last message."""
    _, _, text = run_input.messages[-1].content.partition("A2UI user action:\n")
    context = json.loads(text)["context"]
    return say(f"Thank you. We collect order 1042 on **{context['date']}**.")


# --8<-- [end:action]
agent = ScriptedAgent(
    [
        [say("Please fill in this form."), call_tool("return_form", result=FORM)],
        booked,
    ],
    repeat=True,
    delay=0.05,
)

# --8<-- [start:web]
interfaces = A2UI()

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        suggestions=["I want to return order 1042."],
        a2ui=interfaces,
    )
# --8<-- [end:web]
