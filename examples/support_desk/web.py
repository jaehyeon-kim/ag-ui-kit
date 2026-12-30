"""Opens the page of a customer with the Support Desk in its corner, behind a login.

Start the agent first, then: python web.py
"""

import asyncio
import hmac
import os
import secrets
from typing import Any

import psycopg
from fastapi.responses import RedirectResponse
from nicegui import app, run, ui

import database
from ag_ui_kit import web
from cards import status_of
from chat import AGENT, CUSTOMERS, USER, options_for

SHOP = "Main Street Shop"
PASSWORD = os.environ.get("SUPPORT_DESK_PASSWORD", "password")
# The gallery of ag-ui-kit has a login for all its applications
IN_GALLERY = bool(os.environ.get("AG_UI_KIT_GALLERY"))
# Quasar has a `bg-white` of its own, which would stay white in the dark mode
_CARD = "rounded-xl border border-slate-200 bg-[white] dark:bg-zinc-900 dark:border-zinc-700"
_QUIET = "text-slate-500 dark:text-zinc-400"
_COLOURS = {
    "late": "bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200",
    "delivered": "bg-green-100 text-green-900 dark:bg-green-900/40 dark:text-green-200",
    "cancelled": "bg-slate-100 text-slate-600 dark:bg-zinc-800 dark:text-zinc-300",
}
_WAITING = "bg-slate-200 dark:bg-zinc-700"
_OPEN = "bg-blue-100 text-blue-900 dark:bg-blue-900/40 dark:text-blue-200"


def look() -> None:
    """Set the colours of a page, for the light and the dark mode."""
    ui.colors(primary="#2563eb")
    ui.query("body").classes("bg-slate-50 dark:bg-zinc-950")
    ui.query(".nicegui-content").classes("p-0")


# --8<-- [start:login]
@ui.page("/login")
def login() -> None:
    """Ask for the name and the password. A shop asks its own login service here."""

    async def enter() -> None:
        given = f"{name.value}\n{password.value}".encode()
        if hmac.compare_digest(given, f"{USER}\n{PASSWORD}".encode()):
            app.storage.user["name"] = name.value
            ui.navigate.to("/")
            return
        button.props("loading")
        await asyncio.sleep(1)  # slows down a program that guesses
        button.props(remove="loading")
        password.props("error error-message='The name or the password is wrong.'")

    look()
    with ui.element("div").classes("absolute top-4 right-4"):
        web.draw_mode_button()
    # On a phone, the card keeps a margin
    place = "absolute-center w-[calc(100%-2rem)] max-w-sm"
    with ui.column().classes(f"{place} p-8 gap-5 {_CARD}"):
        with ui.row().classes("items-center gap-3"):
            web.draw_logo()
            ui.label(SHOP).classes("text-lg font-semibold")
        with ui.column().classes("gap-1"):
            ui.label("Log in").classes("text-2xl font-semibold")
            ui.label("See your orders and talk to us").classes(_QUIET)
        name = ui.input("Name").props("outlined autofocus").classes("w-full")
        password = ui.input("Password", password=True, password_toggle_button=True)
        password.props("outlined hide-bottom-space").classes("w-full")
        password.on("keydown.enter", enter)
        button = ui.button("Log in", on_click=enter).props("no-caps unelevated")
        button.classes("w-full h-12 rounded-lg text-base")


# --8<-- [end:login]


# --8<-- [start:page]
def who_is_here() -> str | None:
    """Return the name of the login. The gallery has asked for one, so nobody is asked again."""
    return USER if IN_GALLERY else app.storage.user.get("name")


@ui.page("/")
def page() -> RedirectResponse | None:
    """Show a customer their orders, and open the support chat from the corner."""
    user = who_is_here()
    if user not in CUSTOMERS:
        return RedirectResponse("/login")

    def leave() -> None:
        app.storage.user.clear()
        ui.navigate.to("/login")

    look()
    with ui.row().classes(
        "w-full items-center gap-3 px-6 py-3 border-b border-slate-200 "
        "bg-[white] dark:bg-zinc-900 dark:border-zinc-700"
    ):
        web.draw_logo()
        ui.label(SHOP).classes("text-base font-semibold")
        ui.space()
        credit = ui.label().classes("text-sm font-medium")
        web.draw_mode_button()
        if not IN_GALLERY:
            button = ui.button("Log out", on_click=leave, color=None)
            button.props("flat dense no-caps")
            button.classes("text-blue-600 dark:text-blue-400")

    # Beside the open chat on a wide screen, and in the middle of a wider one
    with ui.column().classes("w-full max-w-xl min-[1400px]:mx-auto p-6 gap-4"):
        ui.label("Your orders").classes("text-2xl font-semibold")
        problem = ui.label("We cannot look up your orders at the moment.")
        problem.classes(_QUIET).set_visibility(False)
        orders = ui.column().classes("w-full gap-3")
    shown: list[dict[str, Any]] = []

    async def refresh() -> None:
        """Show the orders, and then what the support has changed."""
        nonlocal shown
        if who_is_here() != user:
            # The customer has logged out in another tab
            ui.navigate.to("/login")
            return
        try:
            # In a thread, so that a slow database does not stop the other pages
            dollars = await run.io_bound(database.credit, CUSTOMERS[user])
            now = await run.io_bound(database.orders_of, CUSTOMERS[user])
        except psycopg.Error:
            problem.set_visibility(True)
            return
        problem.set_visibility(False)
        credit.set_text(f"Credit ${dollars:.2f}" if dollars else "")
        if now != shown:
            shown = now
            draw(orders, now)

    ui.timer(1.0, refresh)
    # The open chat leaves the header free on a low screen
    height = "min(640px, calc(100dvh - 96px))"
    ui.query("body").style(f"--agk-panel-height: {height}")
    web.chat(AGENT, layout="popup", **options_for(user))
    return None


# --8<-- [end:page]


# --8<-- [start:orders]
def draw(place: ui.column, orders: list[dict[str, Any]]) -> None:
    """
    Draw one line for each order, with a bar that shows how far it is.

    Args:
        place (ui.column): Where the lines stand.
        orders (list[dict[str, Any]]): The orders, the newest first.
    """
    place.clear()
    for order in orders:
        status = status_of(order)
        done = 1 + bool(order["packed"]) + bool(order["delivered"])
        with place, ui.column().classes(f"w-full p-4 gap-3 {_CARD}"):
            with ui.row().classes("w-full items-center no-wrap gap-2 sm:gap-4"):
                with ui.column().classes("gap-0 grow"):
                    ui.label(order["item"]).classes("text-base font-medium")
                    text = f"Order {order['id']}, {order['ordered']}"
                    ui.label(text).classes(f"text-sm whitespace-nowrap {_QUIET}")
                colours = _COLOURS.get(status, _OPEN)
                ui.label(status.capitalize()).classes(
                    f"px-2 sm:px-3 py-1 rounded-full text-sm font-medium "
                    f"whitespace-nowrap {colours}"
                )
                price = ui.label(f"${order['price']:.2f}")
                price.classes("sm:w-16 text-right font-medium")
            if status not in ("delivered", "cancelled"):
                with ui.row().classes("w-full gap-1 no-wrap"):
                    for step in range(3):
                        colour = "bg-blue-600" if step < done else _WAITING
                        ui.element("div").classes(f"grow h-1.5 rounded-full {colour}")
            if order["swapped_for"]:
                ui.label(f"Swapped for: {order['swapped_for']}").classes(
                    f"text-sm {_QUIET}"
                )
            if order["refunded"]:
                paid = f"${order['refunded']:.2f} paid back"
                ui.label(paid).classes(f"text-sm {_QUIET}")


# --8<-- [end:orders]

if __name__ in {"__main__", "__mp_main__"}:
    database.prepare()
    ui.run(
        host="127.0.0.1",
        port=int(os.environ.get("WEB_PORT", "8080")),
        title=SHOP,
        favicon=web.favicon(),
        reload=False,
        show=False,
        # Signs the cookie of a login. Without the variable, a restart ends every login
        storage_secret=os.environ.get("STORAGE_SECRET") or secrets.token_hex(32),
    )
