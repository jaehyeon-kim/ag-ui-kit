"""The pages of the gallery: the list of the apps, and one app in a frame below a bar."""

from __future__ import annotations

import logging
import tempfile
from collections.abc import Callable
from functools import partial
from pathlib import Path

from nicegui import app as page_server
from nicegui import ui
from nicegui.events import UploadEventArguments

from ag_ui_kit.gallery.archive import MAX_ZIP, MEGABYTE
from ag_ui_kit.gallery.keeper import Keeper
from ag_ui_kit.gallery.library import App
from ag_ui_kit.gallery.proxy import AppProxy
from ag_ui_kit.gallery.routes import APPS, Routes
from ag_ui_kit.gallery.spec import AppError, is_text_icon
from ag_ui_kit.web import draw_logo, draw_mode_button, favicon
from ag_ui_kit.web.brand import address, path_of_page
from ag_ui_kit.web.elements import focus, icon_button
from ag_ui_kit.web.headers import ReferrerPolicy
from ag_ui_kit.web.login import log_out, name_to_log_out
from ag_ui_kit.web.mode import chosen_mode
from ag_ui_kit.web.theme import load_styles

_CSS = Path(__file__).with_name("gallery.css")
_BADGES = {
    "installing": ("Installing", "agk-badge-warning"),
    "ready": ("Ready", ""),
    "starting": ("Starting", "agk-badge-warning"),
    "running": ("Running", "agk-badge-success"),
    "failed": ("Failed", "agk-badge-danger"),
}
_FRAME_RIGHTS = "autoplay; clipboard-write; fullscreen; microphone"
# The server does not know the time zone of the reader
_LOCAL_TIME = """(() => {
    const place = getHtmlElement(%d);
    if (!place) return;
    const options = { dateStyle: "medium", timeStyle: "short" };
    place.textContent = new Date(place.dateTime).toLocaleString([], options);
})()"""
_STOP_SECONDS = 5

_log = logging.getLogger(__name__)


def add_pages(keeper: Keeper, title: str) -> None:
    """Add the pages, the addresses and the background work to the NiceGUI app.

    Args:
        keeper: The apps.
        title: The title of the gallery.
    """
    proxy = AppProxy()

    @ui.page("/", title=title, favicon=favicon())
    def list_page() -> None:
        _start_page()
        _List(keeper, title)

    @ui.page("/open/{name}", title=title, favicon=favicon())
    def app_page(name: str) -> None:
        _start_page()
        _Opened(keeper, name)

    page_server.add_middleware(ReferrerPolicy)
    page_server.add_middleware(Routes, keeper=keeper, proxy=proxy)
    page_server.on_startup(keeper.open)
    page_server.on_shutdown(keeper.close)
    page_server.on_shutdown(proxy.close)


def serve(*, title: str, host: str, port: int) -> None:
    """Run the server until it is stopped.

    Args:
        title: The title of the gallery.
        host: The address to listen on.
        port: The port to listen on.
    """
    ui.run(
        host=host,
        port=port,
        title=title,
        show=False,
        reload=False,
        dark=None,
        # An open page of an app would otherwise hold the server for ever
        timeout_graceful_shutdown=_STOP_SECONDS,
    )


def _start_page() -> None:
    """Give a page its styles, before it is sent."""
    load_styles()
    ui.add_css(_CSS)
    ui.query(".nicegui-content").classes("p-0")
    ui.context.client.run_javascript('document.documentElement.lang = "en"')


def _follow(keeper: Keeper, show: Callable[[], None]) -> None:
    """Call a function after each change, until the page is closed."""
    ui.context.client.on_delete(keeper.on_change(show))


class _List:
    """The page with all apps."""

    def __init__(self, keeper: Keeper, title: str) -> None:
        self._keeper = keeper
        self._entries: dict[str, _Entry] = {}
        self._question: ui.dialog | None = None
        with ui.element("main").classes("agk agk-shelf"):
            with ui.element("div").classes("agk-shelf-top"):
                draw_logo()
                heading = ui.label(title).classes("agk-shelf-title")
                heading.props("role=heading aria-level=1")
                draw_mode_button()
                if (user := name_to_log_out()) is not None:
                    icon_button("sym_r_logout", f"Log out ({user})", log_out)
            self._notice = ui.label().classes("agk-shelf-notice")
            self._notice.props("role=status")
            if any(app.is_example for app in keeper.apps.values()):
                self._draw_heading("Examples")
                self._examples = ui.element("ul").classes("agk-shelf-list")
            with ui.element("div").classes("agk-shelf-row"):
                self._draw_heading("Custom Apps")
                self._draw_upload()
            self._message = ui.label().classes("agk-shelf-message")
            self._message.props("role=status")
            self._empty = ui.label(
                "No app yet. Upload the zip file of a folder with an app.yaml."
            ).classes("agk-small")
            self._custom = ui.element("ul").classes("agk-shelf-list")
        self._show()
        _follow(keeper, self._show)

    @staticmethod
    def _draw_heading(text: str) -> None:
        heading = ui.label(text).classes("agk-shelf-heading")
        heading.props("role=heading aria-level=2")

    def _draw_upload(self) -> None:
        """Draw the button, and the element of NiceGUI that sends the file."""
        loader = ui.upload(
            auto_upload=True,
            max_file_size=MAX_ZIP,
            on_begin_upload=lambda: self._say("Uploading the zip file"),
            on_upload=self._take,
            on_rejected=lambda: self._say(
                f"The file is no zip file, or larger than {MAX_ZIP // MEGABYTE} MB.",
                is_error=True,
            ),
        )
        loader.classes("agk-shelf-loader").props('accept=".zip" aria-hidden=true')
        loader.on(
            "failed",
            lambda: self._say("The file did not arrive. Try again.", is_error=True),
            js_handler="() => emit()",
        )
        # A reset by the server can cancel an upload whose answer is still on its way
        loader.on("finish", js_handler=f"() => runMethod({loader.id}, 'reset', [])")
        self._upload = ui.button("Upload", icon="sym_r_upload", color=None)
        self._upload.classes("agk-button agk-button-primary").props(
            "unelevated no-caps"
        )
        self._upload.on(
            "click",
            js_handler=f'(event) => runMethod({loader.id}, "pickFiles", [event])',
        )

    async def _take(self, event: UploadEventArguments) -> None:
        """Add the file that the browser has sent."""
        try:
            with tempfile.TemporaryDirectory(prefix="ag-ui-kit-") as place:
                file = Path(place) / "app.zip"
                await event.file.save(file)
                app = await self._keeper.add(file)
        except AppError as error:
            text = str(error)
            self._say(f"{text[:1].upper()}{text[1:]}.", is_error=True)
        except OSError as error:
            self._say(f"The file cannot be stored: {error.strerror}.", is_error=True)
        else:
            self._say(f"{app.spec.title} is added as {app.name}.")

    def _say(self, text: str, *, is_error: bool = False) -> None:
        self._message.classes(
            add="agk-text-danger" if is_error else "",
            remove="" if is_error else "agk-text-danger",
        )
        self._message.set_text(text)

    def _show(self) -> None:
        """Bring the list up to date. An entry that stays keeps the focus of its buttons."""
        apps = self._keeper.apps
        for name in [name for name in self._entries if name not in apps]:
            self._entries.pop(name).delete()
        for name, app in apps.items():
            entry = self._entries.get(name)
            if entry is None:
                place = self._examples if app.is_example else self._custom
                with place:
                    entry = self._entries[name] = _Entry(app, self._ask_to_delete)
                if not app.is_example:
                    # In the order of the gallery, whose newest upload is the first
                    others = [one for one in apps.values() if not one.is_example]
                    entry.item.move(target_index=others.index(app))
            entry.show(self._keeper.hint(app))
        self._notice.set_text(self._keeper.notice)
        self._notice.set_visibility(bool(self._keeper.notice))
        self._empty.set_visibility(all(app.is_example for app in apps.values()))

    def _ask_to_delete(self, app: App) -> None:
        """Ask before everything of an app is gone."""
        if self._question is not None and self._question.value:
            return  # the second click of a double click
        with self._custom.client.layout, ui.dialog() as dialog:
            dialog.props["aria-label"] = f"Delete {app.spec.title}"
            with ui.element("div").classes("agk agk-card agk-shelf-question"):
                ui.label(f"Delete {app.spec.title}?").classes("agk-heading-text")
                ui.label(
                    f"The code, the packages and the conversations of {app.name} are "
                    "removed. Tables that it made in a database stay."
                )
                with ui.element("div").classes("agk-shelf-buttons"):
                    keep = ui.button("Keep", color=None, on_click=dialog.close)
                    keep.classes("agk-button agk-button-default").props(
                        "unelevated no-caps"
                    )
                    remove = ui.button(
                        "Delete",
                        color=None,
                        on_click=partial(self._delete, app, dialog),
                    )
                    remove.classes("agk-button agk-button-danger").props(
                        "unelevated no-caps"
                    )
        dialog.on("hide", dialog.delete)
        dialog.open()
        self._question = dialog
        focus(keep)

    async def _delete(self, app: App, dialog: ui.dialog) -> None:
        if not dialog.value:
            return  # the second click of a double click
        dialog.close()
        self._say(f"Deleting {app.spec.title}")
        try:
            await self._keeper.delete(app.name)
        except AppError as error:
            self._say(f"{app.spec.title} is not deleted: {error}.", is_error=True)
            return
        self._say(f"{app.spec.title} is deleted.")
        # The button with the focus is gone
        focus(self._upload)


class _Entry:
    """One app in the list."""

    def __init__(self, app: App, delete: Callable[[App], None]) -> None:
        self._app = app
        spec = app.spec
        with ui.element("li").classes("agk-card agk-shelf-app") as self.item:
            _draw_icon(app)
            with ui.element("div").classes("agk-shelf-about"):
                ui.link(spec.title, f"/open/{app.name}").classes("agk-shelf-link")
                if spec.description:
                    ui.label(spec.description)
                with ui.element("div").classes("agk-shelf-facts agk-small"):
                    self._badge = ui.label().classes("agk-badge")
                    if spec.model:
                        ui.label(spec.model)
                    if app.uploaded is not None:
                        ui.label(app.name)
                        self._draw_time(app.uploaded.isoformat())
                self._hint = ui.label().classes("agk-small agk-shelf-hint")
                self._log = _draw_log()
            if app.can_be_deleted:
                icon_button(
                    "sym_r_delete",
                    f"Delete {spec.title}, {app.name}",
                    lambda: delete(app),
                ).classes("agk-shelf-delete")

    @staticmethod
    def _draw_time(moment: str) -> None:
        place = ui.element("time")
        place.props["datetime"] = moment
        with place:
            ui.html(moment[:16].replace("T", " "), sanitize=False, tag="span")
        ui.context.client.run_javascript(_LOCAL_TIME % place.id)

    def show(self, hint: str) -> None:
        """Show how the app is now."""
        _show_badge(self._badge, self._app)
        self._hint.set_text(hint)
        self._hint.set_visibility(bool(hint))
        _show_log(self._log, self._app)

    def delete(self) -> None:
        """Take the entry out of the list."""
        self.item.delete()


class _Opened:
    """The page of one app: a bar with the way back, and the app below it."""

    def __init__(self, keeper: Keeper, name: str) -> None:
        self._keeper, self._name = keeper, name
        self._path = path_of_page()
        self._shown: int | None = None
        app = keeper.apps.get(name)
        with ui.element("main").classes("agk agk-shelf-open"):
            with ui.element("div").classes("agk-shelf-bar"):
                back = icon_button("sym_r_arrow_back", "All apps")
                back.on("click", js_handler=f'() => location.assign("{self._path}/")')
                if app is not None:
                    _draw_icon(app)
                    ui.label(app.spec.title).classes("agk-title-text").props(
                        "role=heading aria-level=1"
                    )
                    self._badge = ui.label().classes("agk-badge")
            self._place = ui.element("div").classes("agk-shelf-frame")
            with ui.element("div").classes("agk-shelf-wait") as self._wait:
                if app is None:
                    ui.label("There is no app at this address.")
                    return
                self._text = ui.label().props("role=status")
                self._log = _draw_log()
                self._again = ui.button("Try Again", color=None, on_click=self._start)
                self._again.classes("agk-button agk-button-primary").props(
                    "unelevated no-caps"
                )
        ui.page_title(app.spec.title)
        # The mode that the user has chosen in the list or in an app
        request = ui.context.client.request
        if (mode := chosen_mode(request.cookies)) is not None:
            ui.dark_mode(mode == "dark")
        self._start()
        self._show()
        _follow(keeper, self._show)

    def _start(self) -> None:
        if self._name in self._keeper.apps:
            self._keeper.start(self._name)

    def _show(self) -> None:
        """Show the app when it runs, and otherwise what is going on."""
        app = self._keeper.apps.get(self._name)
        if app is None:
            self._leave_frame()
            self._text.set_text("The app is deleted.")
            self._again.set_visibility(False)
            self._badge.set_visibility(False)
            return
        if app.status == "ready":
            # Its packages are installed or its data is loaded, and this page waits for it
            self._start()
        _show_badge(self._badge, app)
        port = self._keeper.port_of(self._name)
        if port is None:
            self._leave_frame()
            text = self._keeper.hint(app) or f"{app.spec.title} is starting"
            self._text.set_text(text)
            _show_log(self._log, app)
            self._again.set_visibility(app.status == "failed")
        elif port != self._shown:
            self._shown = port
            self._wait.set_visibility(False)
            self._place.clear()
            with self._place:
                frame = ui.element("iframe")
                frame.props["src"] = f"{self._path}{APPS}{self._name}/"
                frame.props["title"] = app.spec.title
                frame.props["allow"] = _FRAME_RIGHTS

    def _leave_frame(self) -> None:
        if self._shown is not None:
            self._shown = None
            self._place.clear()
        self._wait.set_visibility(True)


def _draw_icon(app: App) -> None:
    """Draw the picture of an app, its emoji, or the first letter of its title."""
    icon = app.spec.icon
    with ui.element("div").classes("agk-shelf-icon") as place:
        place.props["aria-hidden"] = "true"
        if icon is None or is_text_icon(icon):
            ui.label(icon or app.spec.title[0].upper())
        elif (app.folder / icon).is_file():
            picture = ui.element("img")
            picture.props["src"] = address(app.folder / icon)
            picture.props["alt"] = ""


def _draw_log() -> ui.element:
    """Draw the fold for the last lines of an app that failed."""
    with ui.element("details").classes("agk-shelf-log") as fold:
        with ui.element("summary"):
            ui.label("Last Lines of the Log")
        ui.label().classes("agk-shelf-lines").props("tabindex=0")
    return fold


def _show_log(fold: ui.element, app: App) -> None:
    lines = list(fold.descendants())[-1]
    assert isinstance(lines, ui.label)
    lines.set_text("\n".join(app.lines))
    fold.set_visibility(bool(app.lines))


def _show_badge(badge: ui.label, app: App) -> None:
    text, look = _BADGES[app.status]
    badge.set_text(text)
    badge.classes(replace=f"agk-badge {look}".strip())
