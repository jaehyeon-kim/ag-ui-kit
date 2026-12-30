"""Opens the Support Desk in the browser, behind a login.

Start the agent first, then: uv run --all-extras python -m examples.support_desk.web
"""

import asyncio
import hmac
import os
import secrets

from fastapi.responses import RedirectResponse
from nicegui import app, ui

from ag_ui_kit import web
from examples.support_desk.chat import AGENT, USER, options

PASSWORD = os.environ.get("SUPPORT_DESK_PASSWORD", "password")


# --8<-- [start:login]
@ui.page("/login")
def login() -> None:
    """Ask for the name and the password. A company asks its login service here."""

    async def enter() -> None:
        given = f"{name.value}\n{password.value}".encode()
        if hmac.compare_digest(given, f"{USER}\n{PASSWORD}".encode()):
            app.storage.user["name"] = name.value
            ui.navigate.to("/")
            return
        await asyncio.sleep(1)  # slows down a program that guesses
        ui.notify("The name or the password is wrong.")

    with ui.card().classes("absolute-center"):
        ui.label("Support Desk").classes("text-xl")
        name = ui.input("Name")
        password = ui.input("Password", password=True).on("keydown.enter", enter)
        ui.button("Log in", on_click=enter)


# --8<-- [end:login]


# --8<-- [start:page]
@ui.page("/")
def page() -> RedirectResponse | None:
    """Open the chat of the user who has logged in."""
    name = app.storage.user.get("name")
    if name is None:
        return RedirectResponse("/login")

    def leave() -> None:
        app.storage.user.clear()
        ui.navigate.to("/login")

    ui.query(".nicegui-content").classes("p-0 gap-0")
    with ui.column().classes("w-full h-screen gap-0 no-wrap"):
        with ui.row().classes("w-full items-center justify-end px-4 py-1"):
            ui.label(name)
            ui.button("Log out", on_click=leave).props("flat dense no-caps")
        with ui.column().classes("w-full grow min-h-0"):
            web.chat(AGENT, user=name, **options)
    return None


# --8<-- [end:page]

if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        host="127.0.0.1",
        port=8080,
        title="Support Desk",
        reload=False,
        show=False,
        # Signs the cookie of a login. Without the variable, a restart ends every login
        storage_secret=os.environ.get("STORAGE_SECRET") or secrets.token_hex(32),
    )
