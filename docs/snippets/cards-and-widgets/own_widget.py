"""Shows a widget of the application: the shelves of a warehouse, drawn with NiceGUI."""

from typing import Literal

from nicegui import ui

from ag_ui_kit import (
    Card,
    ComponentRegistry,
    CustomWidget,
    Header,
    ScriptedAgent,
    web,
)
from ag_ui_kit.client.scripted import call_tool, say


# --8<-- [start:widget]
class Shelves(CustomWidget):
    """The shelves of a warehouse, and which of them are full."""

    type: Literal["shop.shelves"] = "shop.shelves"
    full: dict[str, bool]


cards = ComponentRegistry()
components = ComponentRegistry()


@cards.tool("find_space")
def space(result):
    """Draw the shelves that the tool returned."""
    free = [name for name, is_full in result.items() if not is_full]
    text = f"Free: {', '.join(free)}"
    return Card(widgets=[Header(text="Shelves"), Shelves(full=result, text=text)])


@components.widget(Shelves)
def shelves(widget):
    """Draw one box for each shelf in the browser."""
    with ui.row():
        for name, is_full in widget.full.items():
            ui.badge(f"{name} {'full' if is_full else 'free'}", outline=not is_full)


# --8<-- [end:widget]
agent = ScriptedAgent(
    [
        call_tool("find_space", result={"A1": True, "A2": False, "B1": False}),
        say("Two shelves are free."),
    ],
    repeat=True,
)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        cards=cards,
        components=components,
        suggestions=["Where is space?"],
    )
