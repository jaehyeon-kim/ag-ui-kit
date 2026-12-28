"""Adds commands to the message box, and suggestions that follow each answer."""

import asyncio

from ag_ui_kit import Command, ScriptedAgent, web
from ag_ui_kit.client.scripted import say


def answer(run_input):
    """Play the agent of the shop."""
    if "late" in run_input.messages[-1].content:
        return say("Orders **1041** and **1042** are late.")
    return say("The carrier has had both parcels since Monday.")


agent = ScriptedAgent([answer], repeat=True, delay=0.05)


# --8<-- [start:commands]
def late(argument, session):
    """Send a question. The text after the name of the command is the argument."""
    return f"Which orders of {argument or 'all shops'} are late?"


async def new(argument, session):
    """Start again. A command that returns nothing sends nothing."""
    await session.new()


commands = [
    Command("late", "Ask for the late orders of a shop", late),
    Command("new", "Start a new conversation", new),
]
# --8<-- [end:commands]


# --8<-- [start:suggestions]
async def suggest(session):
    """Offer what the user may ask next, as a small model could work it out."""
    if not session.messages:
        return ["Which orders are late?"]
    await asyncio.sleep(1)  # the call of the model
    return ["Where are the parcels?"]


if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", commands=commands, suggestions=suggest)
# --8<-- [end:suggestions]
