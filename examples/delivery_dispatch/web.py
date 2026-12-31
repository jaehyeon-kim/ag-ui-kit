"""Opens the page of the dispatcher: the vans, their routes on a map, and the assistant.

Start the agent first, then: python web.py
"""

import os
from collections.abc import Callable
from html import escape
from pathlib import Path
from typing import Any

import psycopg
from nicegui import app, run, ui

import database
from ag_ui_kit import ChatBusyError, web
from cards import AGENT, use_media
from chat import media, options
from routes import name_of_day

NAME = "Larkwing Parcels"
_EDGE = "border-slate-200 dark:border-zinc-700"
_PANEL = f"bg-[white] dark:bg-zinc-900 {_EDGE}"
_QUIET = "text-slate-500 dark:text-zinc-400"
# One colour for each van. Green, amber and red are kept for the state of a stop
_VANS = ["#2563eb", "#7c3aed", "#0e7490", "#be185d", "#78350f"]
_STOPS = {
    "delivered": "#16a34a",
    "delivered late": "#d97706",
    "late": "#d97706",
    "no van": "#dc2626",
}
_CSS = """
.leaflet-container { z-index: 0; font: inherit }
.body--dark .leaflet-tile-pane { filter: invert(1) hue-rotate(180deg) brightness(.9) contrast(.85) }
.van { display: flex; align-items: center; justify-content: center; color: white;
  font-weight: 700; font-size: 14px; border: 2px solid white; border-radius: 8px;
  box-shadow: 0 1px 4px rgb(0 0 0 / .5) }
"""


def colour_of(van: int) -> str:
    """
    Choose the colour of a van, which is the same in the list and on the map.

    Args:
        van (int): The number of the van.

    Returns:
        str: The colour.
    """
    return _VANS[(van - 1) % len(_VANS)]


# --8<-- [start:media]
# A browser may reach this page and not the agent, so the page serves the files too
app.add_static_files("/media", Path(__file__).parent / "media")


def media_of_page() -> str:
    """Write the address of the files as the browser of this page sees it."""
    request = ui.context.client.request
    # A proxy that gives the page a path names it in this header
    path = request.headers.get("X-Forwarded-Prefix", "")
    return f"{request.url.scheme}://{request.url.netloc}{path}/media"


use_media(media_of_page)
# --8<-- [end:media]


# --8<-- [start:page]
@ui.page("/")
def page() -> None:
    """Show the vans, the map and the stops, with the assistant at the right."""
    ui.colors(primary="#2563eb")
    ui.query("body").classes("bg-slate-50 dark:bg-zinc-950")
    ui.query(".nicegui-content").classes("p-0")
    ui.add_css(_CSS)
    # On a phone (max-lg) the parts stand below each other, with the assistant at the end
    with ui.row().classes(
        "w-full h-screen no-wrap gap-0 max-lg:flex-col max-lg:h-auto"
    ):
        content = ui.column().classes(
            "grow min-w-0 h-full gap-0 no-wrap max-lg:w-full max-lg:h-auto"
        )
        assistant = ui.column().classes(
            f"w-[380px] xl:w-[420px] shrink-0 h-full border-l {_PANEL} "
            "max-lg:w-full max-lg:h-dvh max-lg:border-l-0 max-lg:border-t"
        )
        with assistant:
            session = web.chat(AGENT, **options)

    async def ask(text: str) -> None:
        # Moves only a page on which the assistant is out of sight
        ui.run_javascript(
            f"getHtmlElement({assistant.id}).scrollIntoView("
            '{behavior: "smooth", block: "nearest"})'
        )
        try:
            await session.send(text)
        except ChatBusyError as error:  # the assistant works, or waits for an answer
            ui.notify(str(error))

    with content:
        board = Board(ask)
    ui.timer(2.0, board.refresh)


# --8<-- [end:page]


# --8<-- [start:board]
class Board:
    """The part of the page that shows the day, and draws it again when it changes."""

    def __init__(self, ask: Callable[[str], Any]) -> None:
        """
        Draw the empty page. `refresh` reads the routes, also for the first time.

        Args:
            ask (Callable[[str], Any]): Sends a message to the assistant.
        """
        self.ask = ask
        self.day: dict[str, Any] | None = None
        self.van: int | None = None
        """The van that the dispatcher has chosen in the list, or None for all."""
        with ui.row().classes(
            f"w-full items-center no-wrap gap-4 px-5 py-3 border-b {_PANEL}"
        ):
            self.top = ui.row().classes("grow items-center gap-x-6 gap-y-1")
            web.draw_mode_button()
        with ui.row().classes("w-full grow min-h-0 no-wrap gap-0 max-lg:flex-col"):
            self.vans = ui.column().classes(
                f"w-56 xl:w-60 shrink-0 h-full overflow-auto p-3 gap-2 border-r {_EDGE} "
                "no-wrap max-lg:flex-row max-lg:w-full max-lg:h-auto max-lg:border-r-0"
            )
            with ui.column().classes(
                "grow min-w-0 h-full gap-0 no-wrap max-lg:w-full max-lg:h-auto"
            ):
                self.problem = ui.label().classes(
                    "w-full px-4 py-2 text-sm font-medium bg-amber-50 text-amber-900 "
                    "dark:bg-amber-950 dark:text-amber-100"
                )
                self.problem.set_visibility(False)
                self.alert = ui.column().classes("w-full gap-0")
                self.map = RouteMap()
                self.filter = ui.toggle(
                    ["All", "Late", "Open", "Delivered"], value="All"
                )
                self.filter.props(
                    "no-caps unelevated dense toggle-color=primary padding='2px 12px'"
                )
                self.filter.classes("mx-4 mt-3 shrink-0")
                self.table = _stops_table()
        self.filter.on_value_change(self.draw_stops)
        self.table.on(
            "row-click",
            lambda event: self.ask(f"Show me the delivery of {event.args}."),
            js_handler="(event, row) => emit(row.customer)",
        )

    async def refresh(self) -> None:
        """Read the day, which the assistant may have changed, and draw what is new."""
        day, problem = self.day, ""
        try:
            # In a thread, so that a slow database does not stop the other pages
            day = await run.io_bound(database.read_day)
        except database.NoRoutes as error:
            # The routes that come next are drawn, also when they are the same
            self.day = day = None
            problem = str(error)
        except psycopg.Error:
            problem = "The database does not answer. The page tries again."
            if self.day:
                problem += f" It shows the routes as they were at {self.day['now']}."
        self.problem.set_text(problem)
        self.problem.set_visibility(bool(problem))
        if day != self.day:
            self.day = day
            self.draw()

    def choose(self, van: int) -> None:
        """
        Show one van alone, or all of them after a second click.

        Args:
            van (int): The number of the van.
        """
        self.van = None if self.van == van else van
        self.draw()

    def draw(self) -> None:
        """Draw every part of the page."""
        if self.day is None:
            return
        self.top.clear()
        with self.top:
            draw_top(self.day)
        self.vans.clear()
        with self.vans:
            for van in self.day["vans"]:
                draw_van(van, van["van"] == self.van, self.choose)
        self.alert.clear()
        with self.alert:
            self.draw_alert()
        self.map.draw(self.day, self.van)
        self.draw_stops()

    # --8<-- [end:board]

    def draw_alert(self) -> None:
        """Say which van is broken as long as it has open stops."""
        for van in self.day["vans"] if self.day else []:
            left = van["stops"] - van["done"]
            if not van["breakdown"] or not left:
                continue
            with ui.row().classes(
                "w-full items-center no-wrap gap-3 px-4 py-2 bg-red-50 text-red-900 "
                "dark:bg-red-950 dark:text-red-100"
            ):
                ui.icon("sym_r_car_crash").classes("text-xl")
                text = f"Van {van['van']} has broken down with {left} open stops."
                ui.label(text).classes("grow text-sm font-medium")
                question = f"Van {van['van']} broke down. Who can take its stops?"
                ui.button(
                    "Find other vans", on_click=lambda q=question: self.ask(q)
                ).props("flat dense no-caps color=inherit").classes("shrink-0")

    def draw_stops(self) -> None:
        """Fill the table with the stops of the chosen van and the chosen state."""
        if self.day is None:
            return
        wanted = {
            "All": lambda stop: True,
            "Late": lambda stop: stop["status"] in ("late", "no van"),
            "Open": lambda stop: not stop["delivered"],
            "Delivered": lambda stop: bool(stop["delivered"]),
        }[self.filter.value]
        # What needs the dispatcher comes first
        first = ["no van", "late", "on time", "another day", "delivered late"]
        stops = sorted(
            self.day["stops"],
            key=lambda stop: (
                first.index(stop["status"]) if stop["status"] in first else 9,
                stop["day"] or "",
                stop["due"],
            ),
        )
        self.table.rows = [
            {
                "id": stop["id"],
                "customer": stop["customer"],
                "van": stop["van"],
                "due": f"{name_of_day(stop['day'])}, {stop['due']}"
                if stop["day"]
                else stop["due"],
                "time": stop["delivered"] or stop["expected"] or "",
                "status": stop["status"],
            }
            for stop in stops
            if self.van in (None, stop["van"]) and wanted(stop)
        ]


# --8<-- [start:top]
def draw_top(day: dict[str, Any]) -> None:
    """
    Draw the name of the company, the time and the figures of the day.

    Args:
        day (dict[str, Any]): What `database.read_day` returns.
    """
    web.draw_logo()
    with ui.column().classes("gap-0 grow"):
        ui.label(NAME).classes("text-base font-semibold leading-tight")
        ui.label(f"{name_of_day(day['date'])}, {day['now']}").classes(
            f"text-sm {_QUIET}"
        )
    stops = [stop for stop in day["stops"] if not stop["day"]]
    delivered = sum(bool(stop["delivered"]) for stop in stops)
    figures = {
        "Delivered": f"{delivered} of {len(stops)}",
        "Will be late": sum(stop["status"] == "late" for stop in stops),
        "Without a van": sum(stop["status"] == "no van" for stop in stops),
    }
    for label, value in figures.items():
        with ui.column().classes("gap-0"):
            ui.label(str(value)).classes("text-lg font-semibold leading-tight")
            ui.label(label).classes(f"text-xs {_QUIET}")


# --8<-- [end:top]


# --8<-- [start:van]
def draw_van(
    van: dict[str, Any], is_chosen: bool, choose: Callable[[int], Any]
) -> None:
    """
    Draw a van of the list: its driver, how far it is, and what is wrong.

    Args:
        van (dict[str, Any]): The van.
        is_chosen (bool): Whether the map shows this van alone.
        choose (Callable[[int], Any]): Takes the number of the van that is clicked.
    """
    edge = "border-blue-600 dark:border-blue-400" if is_chosen else _EDGE
    look = f"w-full p-3 gap-2 rounded-xl border bg-[white] dark:bg-zinc-900 {edge} "
    look += "shrink-0 max-lg:w-56"
    colour = colour_of(van["van"])
    with ui.element("button").classes(f"text-left flex flex-col {look}") as button:
        button.props["type"] = "button"
        button.props["aria-pressed"] = str(is_chosen).lower()
        button.on("click", lambda: choose(van["van"]))
        with ui.row().classes("w-full items-center no-wrap gap-2"):
            ui.label(str(van["van"])).classes("van w-7 h-7 shrink-0").style(
                f"background: {colour}"
            )
            ui.label(van["driver"]).classes("grow text-sm font-medium")
            ui.label(f"{van['done']}/{van['stops']}").classes(f"text-sm {_QUIET}")
        with ui.element("div").classes(
            "w-full h-1.5 rounded-full bg-slate-200 dark:bg-zinc-700"
        ):
            share = 100 * van["done"] / max(1, van["stops"])
            ui.element("div").classes("h-full rounded-full").style(
                f"width: {share}%; background: {colour}"
            )
        text, tone = f"Next: {van['next']}", _QUIET
        if van["breakdown"]:
            text = f"Broken down at {van['breakdown']['time']}"
            tone = "text-red-700 dark:text-red-300"
        elif van["next"] is None:
            text = "All stops done"
        ui.label(text).classes(f"text-xs {tone}")
        if van["late"]:
            late = f"{van['late']} will be late"
            ui.label(late).classes("text-xs text-amber-700 dark:text-amber-300")


# --8<-- [end:van]


# --8<-- [start:map]
class RouteMap:
    """The map with a line for each route, a point for each stop, and the vans."""

    def __init__(self) -> None:
        """Draw the city from the same server that the cards of the chat use."""
        self.map = ui.leaflet(center=(-33.916, 151.15), zoom=11)
        self.map.classes("w-full h-1/2 shrink-0 max-lg:h-80")
        self.map.clear_layers()  # NiceGUI adds a server of its own
        credit = f'<a href="{media.map_credit_url}">{media.map_credit}</a>'
        # The server of OpenStreetMap asks which page shows its map
        self.map.tile_layer(
            url_template=media.map_tiles or "",
            options={"attribution": credit, "maxZoom": 19, "referrerPolicy": "origin"},
        )
        self.layers: list[Any] = []
        self.shown: tuple[dict[str, Any], int | None] | None = None
        self.map.on("init", self._draw_again)

    def draw(self, day: dict[str, Any], chosen: int | None) -> None:
        """
        Draw the routes.

        Args:
            day (dict[str, Any]): What `database.read_day` returns.
            chosen (int | None): The van to show alone, or None for all.
        """
        self.shown = day, chosen
        for layer in self.layers:
            self.map.remove_layer(layer)
        self.layers.clear()
        vans = [van for van in day["vans"] if chosen in (None, van["van"])]
        points: list[list[float]] = []
        for van in vans:
            stops = [s for s in day["stops"] if s["van"] == van["van"] and not s["day"]]
            stops.sort(key=lambda s: s["delivered"] or s["expected"] or f"9{s['due']}")
            done = [[s["lat"], s["lon"]] for s in stops if s["delivered"]]
            left = [[s["lat"], s["lon"]] for s in stops if not s["delivered"]]
            self._line([*done, van["place"]], van["van"], opacity=0.35)
            # Nobody drives the rest of a route whose van is broken
            dashes = "4 8" if van["breakdown"] else None
            self._line([van["place"], *left], van["van"], opacity=0.9, dashArray=dashes)
            for stop in stops:
                self._stop(stop)
            points += [*done, van["place"], *left]
        for van in vans:
            self._van(van)
        self.map.run_map_method("fitBounds", points, {"padding": [24, 24]})

    def _draw_again(self) -> None:
        # Names and icons need the map in the browser, which is there only now
        if self.shown is not None:
            self.draw(*self.shown)

    def _line(self, points: list[Any], van: int, **look: Any) -> None:
        look |= {"color": colour_of(van), "weight": 4}
        self.layers.append(self.map.generic_layer(name="polyline", args=[points, look]))

    def _stop(self, stop: dict[str, Any]) -> None:
        colour = _STOPS.get(stop["status"], "#ffffff")
        edge = "#ffffff" if stop["status"] in _STOPS else colour_of(stop["van"])
        look = {"radius": 6, "color": edge, "weight": 2, "fillColor": colour}
        layer = self.map.generic_layer(
            name="circleMarker",
            args=[[stop["lat"], stop["lon"]], look | {"fillOpacity": 1}],
        )
        time = f"{stop['status']}, due {stop['due']}"
        # Leaflet reads the text as HTML
        layer.run_method("bindTooltip", escape(f"{stop['customer']}: {time}"))
        self.layers.append(layer)

    def _van(self, van: dict[str, Any]) -> None:
        layer = self.map.marker(
            latlng=tuple(van["place"]), options={"zIndexOffset": 999}
        )
        number = int(van["van"])
        layer.run_method(
            ":setIcon",
            f"L.divIcon({{className: '', iconSize: [28, 28], html: '<div class=\"van\" "
            f'style="width: 28px; height: 28px; background: {colour_of(number)}">'
            f"{number}</div>'}})",
        )
        layer.run_method("bindTooltip", escape(f"Van {number}, {van['driver']}"))
        self.layers.append(layer)


# --8<-- [end:map]


def _stops_table() -> ui.table:
    """Draw the empty table of the stops. A click on a row asks the assistant about it."""
    titles = {
        "customer": "Customer",
        "van": "Van",
        "due": "Due",
        "time": "Arrival",
        "status": "Status",
    }
    columns = [
        {"name": key, "label": title, "field": key, "align": "left"}
        for key, title in titles.items()
    ]
    table = ui.table(columns=columns, rows=[], row_key="id")
    table.props("dense flat virtual-scroll hide-bottom")
    table.classes(
        "w-full grow min-h-0 px-2 pt-1 cursor-pointer bg-transparent max-lg:h-96"
    )
    table.add_slot("body-cell-status", _BADGE)
    return table


# Vue draws the status of each row as a badge
_BADGE = """
<q-td :props="props">
  <span class="px-2 py-0.5 rounded-full text-xs font-medium" :class="{
    late: 'bg-amber-100 text-amber-900 dark:bg-amber-900/50 dark:text-amber-100',
    'delivered late': 'bg-amber-100 text-amber-900 dark:bg-amber-900/50 dark:text-amber-100',
    'no van': 'bg-red-100 text-red-900 dark:bg-red-900/50 dark:text-red-100',
    delivered: 'bg-green-100 text-green-900 dark:bg-green-900/50 dark:text-green-100',
  }[props.value] || 'bg-slate-200 text-slate-800 dark:bg-zinc-700 dark:text-zinc-100'"
  >{{ props.value }}</span>
</q-td>
"""

if __name__ in {"__main__", "__mp_main__"}:
    database.prepare()
    ui.run(
        host="127.0.0.1",
        port=int(os.environ.get("WEB_PORT", "8080")),
        title=NAME,
        favicon=web.favicon(),
        reload=False,
        show=False,
    )
