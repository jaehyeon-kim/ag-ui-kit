"""Serves the pages that the browser tests open: python pages.py <port> <folder>"""

import sys
from pathlib import Path
from typing import Any, cast

from nicegui import ui

from ag_ui_kit import (
    Card,
    ComponentRegistry,
    ConversationStore,
    Map,
    Media,
    Place,
    ScriptedAgent,
    Select,
    web,
)
from ag_ui_kit.client.scripted import ask_approval, call_tool, finish_tool, say
from ag_ui_kit.models import Input, Option, Table, list_widgets, widget_example

port, folder = int(sys.argv[1]), Path(sys.argv[2])
store = ConversationStore(folder / "chats.db")
cards = ComponentRegistry()
LONG = "word " * 2000
ROWS = [
    [1000 + n, "Ana Souza", "A long description of the item", "late"] for n in range(30)
]


@cards.tool("orders")
def orders(rows: list[list[Any]]) -> Card:
    """Draw a table, and a box below it."""
    names = ["Order", "Customer", "Item", "Status"]
    table = Table(columns=names, rows=rows)
    return Card(widgets=[table, Input(id="note", label="Note")])


def answer(run_input: Any) -> Any:
    """Answer by the first word of the message."""
    if run_input.resume:
        if run_input.resume[0].payload.get("approved"):
            return [finish_tool("ok"), say("It is cancelled.")]
        return say("I left it as it is.")
    text = str(run_input.messages[-1].content)
    match text.partition(" ")[0]:
        case "Cancel":
            return [say("One moment."), ask_approval("cancel_order", {"order": 1042})]
        case "Write":
            return [say(LONG), say("The end.")]
        case "List":
            return [call_tool("orders", {}, result=ROWS), say("Here they are.")]
    return say(f"You said: {text}")


agent = ScriptedAgent([answer], repeat=True, delay=0.002)


@ui.page("/")
def full_page(user: str = "ann", dark: bool = False) -> None:
    """The chat in a page of its own."""
    ui.dark_mode(dark)
    choice = Select(id="model", label="Model", options=[Option(label="A", value="a")])
    ui.query(".nicegui-content").classes("p-0")
    with ui.column().classes("w-full h-screen"):
        web.chat(
            agent,
            title="Orders",
            cards=cards,
            conversations=store,
            user=user,
            settings=Card(widgets=[choice]),
            suggestions=["List the orders"],
        )


@ui.page("/popup")
def popup(user: str = "popup") -> None:
    """The chat in the corner of another page."""
    ui.label("A shop")
    web.chat(
        agent,
        title="Help",
        conversations=store,
        user=user,
        layout="popup",
        is_open=True,
    )


@ui.page("/mode")
def mode_button() -> None:
    """A page of an application with the button for light and dark."""
    web.draw_mode_button()
    ui.label("A shop")


@ui.page("/widget/{name}")
def one_widget(name: str, dark: bool = False) -> None:
    """The example of one widget."""
    ui.dark_mode(dark)
    payload = cast("dict[str, Any]", widget_example(name).payload)
    data = payload if "type" not in payload else {"widgets": [payload]}
    with ui.element("div").props("id=place").style("width: 100%"):
        web.draw_card(Card.model_validate(data))


@ui.page("/map")
def near_places() -> None:
    """A map on which four of five places are next to each other."""
    places = [
        Place(label=f"Stop {n} of the van", latitude=53.55 + n / 500, longitude=9.99)
        for n in range(4)
    ]
    places.append(Place(label="Warehouse", latitude=53.05, longitude=8.8))
    # Nobody answers there, and the names need no picture of a street
    tiles = Media(map_tiles="http://127.0.0.1:9/{z}/{x}/{y}.png")
    with ui.element("div").style("width: 100%"):
        web.draw_card(Card(widgets=[Map(places=places)]), media=tiles)


if __name__ in {"__main__", "__mp_main__"}:
    assert list_widgets()
    ui.run(host="127.0.0.1", port=port, show=False, reload=False, favicon=web.favicon())
