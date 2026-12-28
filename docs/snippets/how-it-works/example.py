"""Prints the events of one run, and the items that a channel draws from them."""

import asyncio

from ag_ui_kit import ChatSession, ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, say, set_state

ORDERS = [{"id": 1042, "status": "late"}]


class PrintingAgent(ScriptedAgent):
    """A scripted agent that prints the type of each event."""

    async def run(self, run_input):
        """Pass the events on."""
        async for event in super().run(run_input):
            print(event.type.value)
            yield event


# --8<-- [start:main]
async def main():
    """Send one message and print what happens."""
    agent = PrintingAgent(
        [
            [
                call_tool("list_orders", {"status": "late"}, result=ORDERS),
                set_state({"orders": ORDERS}),
                say("One is late."),
            ]
        ]
    )
    session = ChatSession(agent)
    await session.send("Which orders are late?")
    print()
    for item in session.items:
        print(f"{item.kind}: {item.name or item.text}")
    print(f"state: {session.state}")


# --8<-- [end:main]

if __name__ == "__main__":
    asyncio.run(main())
