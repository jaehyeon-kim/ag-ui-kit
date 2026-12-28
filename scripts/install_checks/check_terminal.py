"""The extra `terminal` alone opens the terminal chat, on a screen in memory."""

import asyncio

from ag_ui_kit import ScriptedAgent, terminal
from ag_ui_kit.client.scripted import say


async def main() -> None:
    """Open the chat and close it."""
    app = terminal.ChatApp(ScriptedAgent([say("Two orders are late.")]))
    async with app.run_test() as pilot:
        await pilot.pause()


asyncio.run(main())
