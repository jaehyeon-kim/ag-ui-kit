"""A chat with the inspector. The second answer of the agent breaks a rule of AG-UI."""

from ag_ui.core import TextMessageEndEvent

from ag_ui_kit import ScriptedAgent, web
from ag_ui_kit.client.scripted import Step, call_tool, report_usage, say, set_state

ORDERS = [
    {"id": 1042, "customer": "Ana Souza", "days_late": 5},
    {"id": 1041, "customer": "Oskar Lind", "days_late": 3},
]

agent = ScriptedAgent(
    [
        [
            call_tool("list_orders", {"status": "late"}, result=ORDERS),
            set_state({"orders": ORDERS}),
            say("Two orders are late. Order **1042** has waited longest."),
            report_usage(1180, 24, model="small-model"),
        ],
        # The end of a message that never started
        [Step(lambda _: [TextMessageEndEvent(message_id="answer-2")])],
    ],
    repeat=True,
    delay=0.05,
)

if __name__ in {"__main__", "__mp_main__"}:
    # --8<-- [start:run]
    web.run(
        agent,
        title="Shop Assistant",
        suggestions=["Which orders are late?", "Cancel order 1042."],
        inspector=True,
    )
    # --8<-- [end:run]
