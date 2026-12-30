"""Buttons under each answer, and texts in German."""

from nicegui import ui

from ag_ui_kit import Labels, ScriptedAgent, web
from ag_ui_kit.client.scripted import call_tool, say, think

agent = ScriptedAgent(
    [
        [
            think("Die Bestellungen kommen aus zwei Listen."),
            call_tool("list_orders", {"status": "late"}, result=[1041, 1042]),
            call_tool("list_orders", {"status": "packed"}, result=[1043]),
            say("Die Bestellungen **1041** und **1042** sind verspätet."),
        ]
    ],
    repeat=True,
)

# --8<-- [start:answers]
labels = Labels(
    language="de",
    welcome="Womit kann ich helfen?",
    placeholder="Nachricht schreiben",
    good_answer="Gute Antwort",
    bad_answer="Schlechte Antwort",
    rating_comment="Was war falsch? (freiwillig)",
    thought_briefly="Kurz nachgedacht",
    tools_used="{count} Werkzeuge benutzt",
    tools={"list_orders": "Bestellungen lesen"},
)


def forward(message, session):
    """Send an answer on. Here it only appears as a note on the page."""
    ui.notify("An das Team gesendet")


def rated(message, session):
    """Keep what the user thinks of an answer: up, down or None, and why."""
    print(message.run_id, message.rating, message.comment)


def report(error):
    """Tell the operators of the page about an error."""
    print(f"error: {error}")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop",
        labels=labels,
        message_actions={"Weiterleiten": forward},
        on_rating=rated,
        on_error=report,
        suggestions=["Welche Bestellungen sind verspätet?"],
    )
# --8<-- [end:answers]
