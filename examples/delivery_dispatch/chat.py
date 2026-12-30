"""What the web page and the terminal of Delivery Dispatch have in common."""

from typing import Any
from urllib.parse import urlsplit

from ag_ui_kit import ChatSession, Labels, Media
from cards import AGENT, actions, cards

# --8<-- [start:media]
media = Media(
    # The agent serves the photos, which a terminal then draws too
    picture_hosts=[urlsplit(AGENT).hostname or ""],
    map_tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    map_credit="© OpenStreetMap contributors",
    map_credit_url="https://www.openstreetmap.org/copyright",
)
# --8<-- [end:media]


# --8<-- [start:options]
def suggest(session: ChatSession) -> list[str]:
    """
    Offer the most frequent questions until the dispatcher has written.

    Args:
        session (ChatSession): The chat.

    Returns:
        list[str]: The messages to offer.
    """
    if session.messages:
        return []
    return ["Which deliveries are late?", "Where is van 3?", "Are we falling behind?"]


options: dict[str, Any] = {
    "title": "Assistant",
    "cards": cards,
    "actions": actions,
    "media": media,
    "suggestions": suggest,
    "labels": Labels(
        welcome="What do you need?",
        approve="Yes, please",
        deny="No, leave it",
        approved="You confirmed this",
        tools={
            "late_deliveries": "Look for late deliveries",
            "show_van": "Look up the van",
            "show_delivery": "Look up the delivery",
            "find_vans": "Compare the routes",
            "move_stops": "Move the stops",
            "move_form": "Open the form",
            "move_delivery": "Book the new time",
            "compare_drivers": "Add up three days",
            "show_delays": "Add up the delays",
        },
    ),
}
# --8<-- [end:options]
