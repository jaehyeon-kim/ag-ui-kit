"""A microphone in the message box, and a button that reads an answer aloud."""

# --8<-- [start:example]
from ag_ui_kit import ScriptedAgent, web
from ag_ui_kit.client.scripted import say


async def transcribe(recording):
    """Turn speech into text. A real one gives recording.data to a speech model."""
    return "Which orders are late?"


agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)
options = {
    "title": "Shop Assistant",
    "voice": web.Voice(transcribe=transcribe, read_aloud=True),
}
# --8<-- [end:example]

if __name__ == "__main__":
    web.run(agent, **options)
