"""Shows the tokens of each answer and adds them up. Run it with `web` or `terminal`."""

import sys
from collections import Counter

from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import report_usage, say

agent = ScriptedAgent(
    [
        [
            say("Orders **1041**, **1042** and **1044** are late."),
            report_usage(1180, 24, model="small-model"),
        ]
    ],
    repeat=True,
    delay=0.05,
)

# --8<-- [start:usage]
TOKENS = Counter()


def count(usage, session):
    """Add the tokens of a run to those of its user."""
    TOKENS[session.user] += usage.total_tokens or 0


options = {
    "title": "Shop Assistant",
    "show_usage": True,
    "on_usage": count,
    "suggestions": ["Which orders are late?"],
}
# --8<-- [end:usage]

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
