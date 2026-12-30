"""Opens the days of the warehouse in the browser, with the assistant beside them.

Start the agent first, then: python web.py
"""

import copy
import os
from collections.abc import Awaitable, Callable
from typing import Any

from nicegui import ui

import database
import simulation
from ag_ui_kit import Alert, Card, ChatBusyError, ChatSession, Header, web
from cards import AGENT, VIEWS, actions, cards, form, ideas, labels, message_of

_QUIET = "text-slate-500 dark:text-zinc-400"


def frame(title: str) -> tuple[ui.column, ui.column]:
    """
    Draw the page: its title, the place for its content, and the assistant.

    The assistant is at the right, and on a phone in the lower half of the screen.

    Args:
        title (str): The name of the application.

    Returns:
        tuple[ui.column, ui.column]: The places for the content and for the assistant.
    """
    ui.colors(primary="#2563eb")
    ui.query("body").classes("bg-slate-50 dark:bg-zinc-950")
    ui.query(".nicegui-content").classes("p-0")
    edge = "border-slate-200 bg-[white] dark:bg-zinc-900 dark:border-zinc-700"
    with ui.element("div").classes("flex no-wrap flex-col lg:flex-row w-full h-dvh"):
        with ui.column().classes(
            "w-full lg:w-auto grow min-w-0 min-h-0 h-1/2 lg:h-full gap-0 no-wrap"
        ):
            with ui.row().classes(
                f"w-full items-center gap-3 px-6 py-3 border-b {edge}"
            ):
                web.draw_logo()
                ui.label(title).classes("text-base font-semibold grow")
                web.draw_mode_button()
            content = ui.column().classes(
                "w-full grow min-h-0 overflow-auto px-4 lg:px-6 py-4 gap-4 no-wrap"
            )
        assistant = ui.column().classes(
            "w-full lg:w-[420px] shrink-0 h-1/2 lg:h-full border-t lg:border-t-0 "
            f"lg:border-l {edge}"
        )
    return content, assistant


def draw_choices(ask: Callable[..., Awaitable[None]]) -> None:
    """
    Draw the form and the ideas side by side.

    Args:
        ask (Callable[..., Awaitable[None]]): Gets the button that the user presses.
    """
    with ui.element("div").classes("grid sm:grid-cols-2 w-full gap-4"):
        for title, widgets in {"Try a day": form(), "Ideas": [ideas()]}.items():
            with ui.column().classes("min-w-0"):
                web.draw_card(Card(widgets=[Header(text=title), *widgets]), ask)


# --8<-- [start:views]
class Views:
    """The four views of the shared state, each on a tab."""

    def __init__(self, ask: Callable[..., Awaitable[None]]) -> None:
        """
        Draw the tabs, with the choices above the experiments.

        Args:
            ask (Callable[..., Awaitable[None]]): Gets the button that the user presses.
        """
        self.shown: dict[str, Any] = {}
        self.today: dict[str, Any] = {}
        self.places: dict[str, ui.column] = {}
        self.tabs = ui.tabs().props("no-caps align=left dense").classes("w-full")
        with self.tabs:
            for name in VIEWS:
                ui.tab(name).classes("px-2 sm:px-4")
        panels = ui.tab_panels(self.tabs, value="Experiments")
        with panels.classes("w-full bg-transparent"):
            for name in VIEWS:
                with ui.tab_panel(name).classes("p-0 gap-4"):
                    if name == "Experiments":
                        draw_choices(ask)
                    self.places[name] = ui.column().classes("w-full")
                    with self.places[name]:
                        ui.label("The first day is running.").classes(_QUIET)

    def refresh(self, state: dict[str, Any] | None) -> None:
        """
        Draw the shared state when an agent has changed it, and open its view.

        Args:
            state (dict[str, Any] | None): The state of the chat.
        """
        if not state:
            return
        # A question that came before the first day has a state without its parts
        parts = {
            name: state[name] or self.today.get(name) for name in ("days", "model")
        }
        state = state | {name: part for name, part in parts.items() if part}
        if state == self.shown:
            return
        is_answer = state["questions"] != self.shown.get("questions", 0)
        self.shown = copy.deepcopy(state)
        for name, draw in VIEWS.items():
            self.fill(name, draw(self.shown))
        if is_answer:
            self.tabs.set_value(self.shown["view"])

    def fill(self, name: str, card: Card | None) -> None:
        """
        Put a card into a view, in place of the one before.

        Args:
            name (str): The view.
            card (Card | None): The card, or None for an empty view.
        """
        self.places[name].clear()
        if card is not None:
            with self.places[name]:
                web.draw_card(card)


# --8<-- [end:views]


async def open_today(session: ChatSession, views: Views) -> None:
    """
    Fill the page with today's setting, before anybody asks.

    Args:
        session (ChatSession): The chat, whose state the page shows.
        views (Views): The views, which say why when there is no day.
    """
    try:
        found = await simulation.open_today()
    except simulation.ServerError as error:
        if session.state:  # a question has been answered meanwhile
            return
        alert = Alert(title="No day was simulated", text=str(error), style="danger")
        for name in VIEWS:
            views.fill(name, Card(widgets=[alert]))
        return
    views.today = found.model_dump()
    if not session.state:
        await session.set_state(views.today)


# --8<-- [start:page]
@ui.page("/")
def page() -> None:
    """Show the simulated days. A question to the assistant adds one and opens its view."""
    content, assistant = frame("Warehouse Operations")
    with assistant:
        session = web.chat(
            AGENT,
            title="Warehouse Assistant",
            cards=cards,
            labels=labels,
            actions=actions,
            suggestions=[
                "Orders wait too long. Would a third packer help?",
                "When is it busiest?",
                "Where does the time go?",
            ],
        )

    async def ask(widget: Any, value: Any, values: dict[str, Any]) -> None:
        """Send what the user chose on the page as a message."""
        try:
            await session.send(message_of(values) if widget.id == "try" else value)
        except ChatBusyError as error:
            ui.notify(str(error))

    with content:
        views = Views(ask)
    ui.timer(0.5, lambda: views.refresh(session.state))
    ui.timer(0.1, lambda: open_today(session, views), once=True)


# --8<-- [end:page]


if __name__ in {"__main__", "__mp_main__"}:
    database.prepare()
    ui.run(
        host="127.0.0.1",
        port=int(os.environ.get("WEB_PORT", "8080")),
        title="Warehouse Operations",
        favicon=web.favicon(),
        reload=False,
        show=False,
    )
