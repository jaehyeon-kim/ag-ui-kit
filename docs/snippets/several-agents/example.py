"""Lets the user choose between two agents, of which one gives work to sub-agents.

Run it with `web` or `terminal`.
"""

import sys

from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, delegate, say

shop = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)

# --8<-- [start:operations]
services = delegate(
    "Services",
    [
        call_tool("read_status", {"service": "payments"}, result="slow since 10:12"),
        say("The payments service has been slow since 10:12."),
    ],
    description="Reads the state of the services",
)
simulation = delegate(
    "Simulation",
    [
        call_tool("run_model", {"servers": 3}, result={"queue": 0}),
        say("With a third server, the queue is gone after five minutes."),
    ],
    description="Runs the model of the shop",
)
answer = say("**Payments** is slow. A third server clears the queue in five minutes.")
operations = ScriptedAgent([[services, simulation, answer]], repeat=True, delay=0.05)
# --8<-- [end:operations]

# --8<-- [start:agents]
agents = {"Shop Assistant": shop, "Operations": operations}
options = {"suggestions": ["Which orders are late?", "Why is the shop slow?"]}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agents, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agents, **options)
# --8<-- [end:agents]
