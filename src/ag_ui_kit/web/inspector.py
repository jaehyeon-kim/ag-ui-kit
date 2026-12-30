"""The panel with the events, the tools and the state, for the one who builds the agent."""

from __future__ import annotations

from collections.abc import Callable
from operator import is_
from typing import Any

from nicegui import ui

from ag_ui_kit.client import ChatSession
from ag_ui_kit.client.inspector import (
    InspectedLine,
    InspectedRun,
    InspectedTool,
    Inspector,
    as_json,
)
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.web.elements import (
    ON_ESCAPE,
    focus,
    icon_button,
    style_menu,
    switch,
)

_REFRESH = 0.3
"""Seconds between two looks at the events, so that a fast answer does not fill the
connection to the browser with drawings."""

_MAX_LINES = 1000
"""Lines that the panel draws for one run. The saved file has every event."""


class InspectorPanel:
    """The panel over the right side of a chat, and the button that opens it."""

    def __init__(self, session: ChatSession, inspector: Inspector) -> None:
        """Take the session. `draw_opener` and `draw` put the elements on the page.

        Args:
            session: The session.
            inspector: Its inspector.
        """
        self._session = session
        self._first_inspector = inspector
        self._labels = session.labels
        self._run: InspectedRun | None = None
        self._drawn_run: InspectedRun | None = None
        self._listed: list[InspectedRun] = []
        self._lines: list[_Line] = []
        self._drawn: dict[str, Any] = {}

    @property
    def _inspector(self) -> Inspector:
        """The inspector of the open conversation, which another page may have started."""
        return self._session.inspector or self._first_inspector

    def draw_opener(self) -> None:
        """Draw the button that opens and closes the panel."""
        self._opener = icon_button(
            "sym_r_bug_report", self._labels.inspector, self._toggle
        )
        self._opener.props["aria-expanded"] = "false"

    def draw(self, root: ui.element) -> None:
        """Draw the closed panel at the current place of the page.

        Args:
            root: The chat, which makes room for the panel where it is wide enough.
        """
        self._root = root
        labels = self._labels
        with ui.element("aside").classes("agk-inspector") as self._place:
            self._place.props["aria-label"] = labels.inspector
            self._place.on("keydown.escape.stop", self._toggle, js_handler=ON_ESCAPE)
            with ui.row().classes("agk-inspector-head"):
                ui.label(labels.inspector).classes("agk-title-text")
                self._choice = ui.select({}, on_change=self._choose)
                self._choice.classes("agk-input agk-agents").props("outlined dense")
                self._choice.props["aria-label"] = labels.inspector_runs
                style_menu(self._choice)
                self._save_button = icon_button(
                    "sym_r_download", labels.inspector_save, self._save
                )
                self._close = icon_button(
                    "sym_r_close", labels.close_inspector, self._toggle
                )
            names = {
                "events": labels.inspector_events,
                "tools": labels.inspector_tools,
                "state": labels.inspector_state,
            }
            with ui.tabs() as self._tabs:
                self._tabs.classes("agk-inspector-tabs").props(
                    "no-caps dense align=left"
                )
                for name, label in names.items():
                    ui.tab(name, label=label)
            places: dict[str, ui.element] = {}
            with ui.tab_panels(self._tabs, value="events", animated=False) as panels:
                panels.classes("agk-inspector-panels")
                for name in names:
                    with ui.tab_panel(name):
                        places[name] = ui.element("div").classes("agk-inspector-list")
            self._places = places
        self._tabs.on_value_change(self._refresh)
        self._place.set_visibility(False)
        self._timer = ui.timer(_REFRESH, self._refresh, active=False)

    def _toggle(self) -> None:
        """Open or close the panel, and take the focus along."""
        is_open = not self._place.visible
        self._place.set_visibility(is_open)
        switch(self._root, "agk-inspecting", on=is_open)
        self._opener.props["aria-expanded"] = str(is_open).lower()
        self._timer.active = is_open
        if is_open:
            self._refresh()
        focus(self._close if is_open else self._opener)

    def _choose(self) -> None:
        """Show the run that the user picked."""
        self._run = next(
            (run for run in self._inspector.runs if run.number == self._choice.value),
            None,
        )
        self._draw_events()

    def _save(self) -> None:
        """Let the browser keep the events of the shown run as a file."""
        if self._run is not None:
            ui.download.content(self._run.as_stream(), self._run.file_name())

    def _refresh(self) -> None:
        """Draw what has changed in the open part of the panel."""
        self._show_runs()
        open_tab = self._tabs.value
        now = (self._inspector.version, self._session.thread_id, self._session.status)
        if self._drawn.get(open_tab) == now:
            return
        self._drawn[open_tab] = now
        if open_tab == "events":
            self._draw_events()
        elif open_tab == "tools":
            self._draw_tools()
        else:
            self._draw_state()

    def _show_runs(self) -> None:
        """List the runs, and go on to a new one when the user looks at the newest."""
        runs = self._inspector.runs
        # The runs of another conversation can have the same numbers
        before, self._listed = self._listed, list(runs)
        if len(before) == len(runs) and all(map(is_, before, runs)):
            return
        was_newest = self._run is None or self._run is before[-1]
        names = {
            run.number: " · ".join(
                part
                for part in (
                    fill(self._labels.inspector_run, number=str(run.number)),
                    run.agent,
                    f"{run.started:%H:%M:%S}",
                )
                if part
            )
            for run in reversed(runs)
        }
        is_gone = not any(run is self._run for run in runs)
        newest = next(iter(names), None)
        value = newest if was_newest or is_gone else self._choice.value
        self._choice.set_options(names, value=value)
        # The number can stay the same while the run behind it is another one
        self._choose()

    def _draw_events(self) -> None:
        """Draw the lines of the shown run, and only the new ones when it goes on."""
        place, run = self._places["events"], self._run
        self._save_button.set_enabled(run is not None)
        if run is None:
            self._drawn_run = None
            place.clear()
            with place:
                ui.label(self._labels.inspector_no_events).classes("agk-inspector-none")
            return
        if self._drawn_run is not run:
            self._drawn_run = run
            self._lines = []
            place.clear()
            with place:
                self._list = ui.element("div").classes("agk-inspector-list")
                self._notes = ui.element("div")
        lines = run.lines()
        with self._list:
            for number, line in enumerate(lines[:_MAX_LINES]):
                if number < len(self._lines):
                    self._lines[number].change(line)
                else:
                    self._lines.append(_Line(line, self._labels))
        self._draw_notes(run, len(lines) - _MAX_LINES)

    def _draw_notes(self, run: InspectedRun, not_shown: int) -> None:
        """Say below the events how the run ended, and what is missing."""
        labels = self._labels
        notes = []
        if not_shown > 0:
            notes.append(fill(labels.inspector_not_shown, count=str(not_shown)))
        if run.left_out:
            notes.append(fill(labels.inspector_left_out, count=str(run.left_out)))
        if run.end == "stopped":
            notes.append(labels.inspector_stopped)
        if run.usage is not None:
            notes += labels.usage_of_models(run.usage)
            notes.append(
                fill(
                    labels.inspector_conversation,
                    count=labels.usage(self._session.usage),
                )
            )
        self._notes.clear()
        with self._notes:
            for note in notes:
                ui.label(note).classes("agk-inspector-none")
            if run.end == "failed":
                text = fill(labels.inspector_failed, error=run.error)
                ui.label(text).classes("agk-inspector-none agk-text-danger")

    def _draw_tools(self) -> None:
        """Draw the tools."""
        place = self._places["tools"]
        place.clear()
        with place:
            tools = self._session.inspected_tools()
            if not tools:
                ui.label(self._labels.inspector_no_tools).classes("agk-inspector-none")
            for tool in tools:
                self._draw_tool(tool)

    def _draw_tool(self, tool: InspectedTool) -> None:
        """Draw one tool, which opens when there is more to read."""
        facts = [self._labels.inspector_frontend] if tool.is_frontend else []
        if tool.calls:
            facts.append(fill(self._labels.inspector_calls, count=str(tool.calls)))
        text = "\n".join(part for part in (tool.description, tool.details()) if part)
        with _Opening(lambda: text) as line:
            ui.label(tool.name).classes("agk-inspector-type")
            ui.label(" · ".join(facts)).classes("agk-inspector-about")
        switch(line, "agk-inspector-flat", on=not text)

    def _draw_state(self) -> None:
        """Draw the shared state."""
        place = self._places["state"]
        place.clear()
        with place:
            if self._session.state in (None, {}):
                ui.label(self._labels.inspector_no_state).classes("agk-inspector-none")
            else:
                _draw_code(as_json(self._session.state))


class _Line:
    """One line of events on the page."""

    def __init__(self, line: InspectedLine, labels: Labels) -> None:
        """Draw the line at the current place of the page."""
        self._line, self._labels = line, labels
        with _Opening(lambda: self._line.details()):
            ui.label(str(line.number)).classes("agk-inspector-number")
            kind = ui.label(line.type).classes("agk-inspector-type")
            if line.is_error:
                kind.classes("agk-text-danger")
            self._about = ui.label(labels.inspected(line))
            self._about.classes("agk-inspector-about")
            ui.label(f"{line.seconds:.2f} s").classes("agk-inspector-time")
            self._count = ui.label().classes("agk-inspector-count")
        self._show_count()

    def change(self, line: InspectedLine) -> None:
        """Take a line that has got more events."""
        if len(line.events) != len(self._line.events):
            self._line = line
            self._about.set_text(self._labels.inspected(line))
            self._show_count()

    def _show_count(self) -> None:
        count = len(self._line.events)
        self._count.set_text(f"× {count}" if count > 1 else "")


class _Opening:
    """Draws a line that opens, and its text only once it is open."""

    def __init__(self, read: Callable[[], str]) -> None:
        self._read = read
        self._line = ui.element("details").classes("agk-inspector-line")
        with self._line:
            self._head = ui.element("summary")
            self._body = ui.element("div")
        self._line.on(
            "toggle",
            lambda event: self._show(bool(event.args)),
            js_handler="(event) => emit(event.target.open)",
        )

    def __enter__(self) -> ui.element:
        self._head.__enter__()
        return self._line

    def __exit__(self, *problem: object) -> None:
        self._head.__exit__(*problem)

    def _show(self, is_open: bool) -> None:
        self._body.clear()
        if is_open and (text := self._read()):
            with self._body:
                _draw_code(text)


def _draw_code(text: str) -> None:
    """Draw a text as it is, with its line ends."""
    code = ui.label(text).classes("agk-inspector-code")
    code.props["tabindex"] = "0"
