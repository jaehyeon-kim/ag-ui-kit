"""Lets the user speak a message and hear the answer."""

import asyncio

from ag_ui_kit import ScriptedAgent, web
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent(
    [say("Two orders are late. Order **1042** has waited longest.")],
    repeat=True,
    delay=0.05,
)


# --8<-- [start:voice]
async def transcribe(recording):
    """Turn speech into text. Here every recording says the same."""
    print(recording.file_name, len(recording.data), "bytes")
    await asyncio.sleep(1)  # the call of a speech model with recording.data
    return "Which orders are late?"


voice = web.Voice(transcribe=transcribe, read_aloud=True)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", voice=voice)
# --8<-- [end:voice]
