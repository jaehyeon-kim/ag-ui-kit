"""Saves the events of a run without an interface."""

import asyncio
from pathlib import Path

from example import agent

from ag_ui_kit import ChatSession


async def main():
    """Ask the agent, and write what it sent."""
    session = ChatSession(agent, inspector=True)
    await session.send("Which orders are late?")
    run = session.inspector.runs[-1]
    Path(run.file_name()).write_text(run.as_stream(), encoding="utf-8")
    print(f"{len(run.events)} events, {run.end}")


if __name__ == "__main__":
    asyncio.run(main())
