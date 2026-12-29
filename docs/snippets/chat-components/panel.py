"""A chat in a panel at the side of a page, and one in a window above a button."""

from nicegui import ui

from ag_ui_kit import ScriptedAgent, web
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent(
    [say("Order **1042** arrives tomorrow, before noon.")], repeat=True
)


def shop():
    """Draw a page of the shop."""
    ui.dark_mode(None)  # light or dark, as the system of the user
    ui.label("Main Street Shop").classes("text-2xl")
    ui.label("Your order 1042: a wool scarf and two mugs.")


# --8<-- [start:sidebar]
@ui.page("/")
def side_panel():
    """Open the chat at the side of the window."""
    shop()
    web.chat(
        agent,
        title="Shop Assistant",
        suggestions=["Where is order 1042?"],
        layout="sidebar",
    )


# --8<-- [end:sidebar]


# --8<-- [start:popup]
@ui.page("/popup")
def pop_up():
    """Open the chat above the button, and have it open from the start."""
    shop()
    web.chat(
        agent,
        title="Shop Assistant",
        suggestions=["Where is order 1042?"],
        layout="popup",
        is_open=True,
    )


# --8<-- [end:popup]

if __name__ == "__main__":
    ui.run(host="127.0.0.1", port=8080, title="Main Street Shop", reload=False)
