"""The core install alone runs a chat with a scripted agent, and has no toolkit."""

import asyncio
from importlib.util import find_spec

from ag_ui_kit import ChatSession, ScriptedAgent
from ag_ui_kit.client.scripted import say

for toolkit in ("nicegui", "textual", "mcp"):
    assert find_spec(toolkit) is None, f"the core install brings {toolkit}"

session = ChatSession(ScriptedAgent([say("Two orders are late.")]))
asyncio.run(session.send("Which orders are late?"))
assert len(session.items) == 2
