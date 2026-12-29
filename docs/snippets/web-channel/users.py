"""A chat that sends the token of the user who has logged in."""

import os

from fastapi.responses import RedirectResponse
from nicegui import app, ui

from ag_ui_kit import web


@ui.page("/login")
def login():
    """Take the token as it is. A real application asks its login service."""

    def enter():
        app.storage.user["token"] = token.value
        ui.navigate.to("/")

    token = ui.input("Token", password=True)
    ui.button("Log in", on_click=enter)


# --8<-- [start:users]
@ui.page("/")
def page():
    """Open a chat for the user of this browser."""
    token = app.storage.user.get("token")
    if token is None:
        return RedirectResponse("/login")
    with ui.column().classes("w-full h-screen"):
        web.chat(
            "http://127.0.0.1:8000",
            title="Shop Assistant",
            headers={"Authorization": f"Bearer {token}"},
        )


# --8<-- [end:users]

if __name__ in {"__main__", "__mp_main__"}:
    # NiceGUI signs the cookie of a user with this secret
    secret = os.environ.get("STORAGE_SECRET", "only for this example")
    ui.run(host="127.0.0.1", port=8080, storage_secret=secret)
