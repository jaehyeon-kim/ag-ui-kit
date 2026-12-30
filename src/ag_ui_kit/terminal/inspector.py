"""The screen with the events, the tools and the state, for the one who builds the agent."""

from collections.abc import Sequence

from textual import on
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.content import Content
from textual.screen import ModalScreen
from textual.widgets import OptionList, Select, Static, Tab, Tabs
from textual.widgets.option_list import Option

from ag_ui_kit.client import ChatSession
from ag_ui_kit.client.export import save_new
from ag_ui_kit.client.inspector import (
    InspectedLine,
    InspectedRun,
    InspectedTool,
    Inspector,
    as_json,
)
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.terminal.lists import KeyLine
from ag_ui_kit.terminal.text import content, plain

_REFRESH = 0.3
"""Seconds between two looks at the events, so that a fast answer does not hold up the keys."""

_MAX_LINES = 1000
"""Lines that the screen draws for one run. The saved file has every event."""


class InspectorScreen(ModalScreen[None]):
    """What the agent sent: a list, and below it the JSON of the chosen line."""

    def __init__(self, session: ChatSession, inspector: Inspector) -> None:
        """
        Prepare the screen.

        Args:
            session (ChatSession): The chat, with its tools and its state.
            inspector (Inspector): Its inspector.
        """
        super().__init__(classes="over inspector")
        self._session = session
        self._inspector = inspector
        self._labels = session.labels
        self._run: InspectedRun | None = None
        self._numbers: list[int] = []
        self._entries: Sequence[InspectedLine | InspectedTool] = []
        self._drawn: object = None
        self._shown = ""
        self._bindings.bind("s", "save", plain(self._labels.inspector_save))
        self._bindings.bind("escape", "dismiss", plain(self._labels.close_inspector))

    def compose(self) -> ComposeResult:
        """
        Draw the empty parts.

        Yields:
            Widget: The title, the runs, the tabs, the list, the JSON and the keys.
        """
        labels = self._labels
        yield Static(content(labels.inspector), classes="over-title")
        yield Select[int]([], compact=True, prompt=plain(labels.inspector_runs))
        yield Tabs(
            Tab(content(labels.inspector_events), id="events"),
            Tab(content(labels.inspector_tools), id="tools"),
            Tab(content(labels.inspector_state), id="state"),
        )
        yield Static(classes="over-note")
        yield OptionList(markup=False, compact=True)
        with VerticalScroll(classes="details"):
            yield Static()
        yield KeyLine()

    def on_mount(self) -> None:
        """Draw what there is, and look for more while the agent works."""
        self.query_one(OptionList).focus()
        self._follow()
        self.set_interval(_REFRESH, self._follow)

    @property
    def _tab(self) -> str:
        return self.query_one(Tabs).active

    def _follow(self) -> None:
        """Draw what has changed in the open tab."""
        self._show_runs()
        session = self._session
        now = (self._tab, self._run, self._inspector.version, session.status)
        if self._drawn != now:
            self._drawn = now
            self._draw()

    def _show_runs(self) -> None:
        """List the runs, and go on to a new one when the user looks at the newest."""
        runs = self._inspector.runs[::-1]
        numbers = [run.number for run in runs]
        if numbers == self._numbers:
            return
        choice = self.query_one(Select)
        now, newest = self._run, self._numbers[:1]
        self._numbers = numbers
        if now is None or [now.number] == newest or now.number not in numbers:
            self._look_at(runs[0])
        with choice.prevent(Select.Changed):
            choice.set_options([(self._title_of(run), run.number) for run in runs])
            if self._run is not None:
                choice.value = self._run.number

    def _title_of(self, run: InspectedRun) -> Content:
        number = fill(self._labels.inspector_run, number=str(run.number))
        parts = [number, " ".join(run.agent.split()), f"{run.started:%H:%M:%S}"]
        return content(" · ".join(part for part in parts if part))

    def _look_at(self, run: InspectedRun) -> None:
        self._run = run
        # The lines of another run take none of the places of these
        self._entries, self._drawn = [], None

    @on(Select.Changed)
    def _take_run(self, event: Select.Changed) -> None:
        event.stop()
        run = next((r for r in self._inspector.runs if r.number == event.value), None)
        if run is not None:
            self._look_at(run)
            self._follow()
        elif self._run is not None:
            # The first line of the list names it and is no run
            self.query_one(Select).value = self._run.number

    @on(Tabs.TabActivated)
    def _take_tab(self, event: Tabs.TabActivated) -> None:
        event.stop()
        self._entries, self._drawn = [], None
        self._follow()

    def _draw(self) -> None:
        """Draw the open tab."""
        tab, labels = self._tab, self._labels
        self.query_one(OptionList).display = tab != "state"
        self.query_one(Select).display = tab == "events" and self._run is not None
        notes: list[str] = []
        if tab == "events":
            events = self._run.lines() if self._run else []
            notes = self._notes(len(events))
            events = events[:_MAX_LINES]
            self._list(events, [_event_line(line, labels) for line in events])
        elif tab == "tools":
            tools = self._session.inspected_tools()
            notes = [] if tools else [labels.inspector_no_tools]
            self._list(tools, [self._tool_line(tool) for tool in tools])
        elif not self._session.state:
            notes = [labels.inspector_no_state]
        note = self.query_one(".over-note", Static)
        note.update(content("\n".join(notes)))
        note.display = bool(notes)
        self._show_details()
        self.refresh_bindings()

    def _notes(self, count: int) -> list[str]:
        """Say how the run ended, and what is missing."""
        labels, run = self._labels, self._run
        if run is None:
            return [labels.inspector_no_events]
        notes = []
        if run.end == "failed":
            notes.append(fill(labels.inspector_failed, error=run.error))
        if run.end == "stopped":
            notes.append(labels.inspector_stopped)
        if (more := count - _MAX_LINES) > 0:
            notes.append(fill(labels.inspector_not_shown, count=str(more)))
        if run.left_out:
            notes.append(fill(labels.inspector_left_out, count=str(run.left_out)))
        if run.usage is not None:
            notes += labels.usage_of_models(run.usage)
            total = labels.usage(self._session.usage)
            notes.append(fill(labels.inspector_conversation, count=total))
        return notes

    def _list(
        self, entries: Sequence[InspectedLine | InspectedTool], texts: list[Content]
    ) -> None:
        """Bring the lines up to date. The last one, when it is chosen, stays the last."""
        lines, before = self.query_one(OptionList), self._entries
        self._entries = entries
        if not before or len(before) > len(entries):
            lines.set_options([Option(text) for text in texts])
            lines.highlighted = 0 if entries else None
            return
        was_last = lines.highlighted == len(before) - 1
        for number, entry in enumerate(before):
            if entry != entries[number]:
                lines.replace_option_prompt_at_index(number, texts[number])
        lines.add_options([Option(text) for text in texts[len(before) :]])
        if was_last:
            lines.highlighted = len(entries) - 1

    def _tool_line(self, tool: InspectedTool) -> Content:
        facts = [self._labels.inspector_frontend] if tool.is_frontend else []
        if tool.calls:
            facts.append(fill(self._labels.inspector_calls, count=str(tool.calls)))
        about = plain(" · ".join(facts))
        return Content.assemble(
            (_in_a_line(tool.name), "bold"), (f"  {about}", "$text-muted")
        )

    @on(OptionList.OptionHighlighted)
    def _show_chosen(self, event: OptionList.OptionHighlighted) -> None:
        event.stop()
        self._show_details()

    def _show_details(self) -> None:
        """Show the whole of the chosen line, or the state."""
        text = ""
        place = self.query_one(OptionList).highlighted
        if self._tab == "state":
            text = as_json(self._session.state) if self._session.state else ""
        elif place is not None and place < len(self._entries):
            entry = self._entries[place]
            text = entry.details()
            if isinstance(entry, InspectedTool):
                text = "\n\n".join(part for part in (entry.description, text) if part)
        if text != self._shown:
            self._shown = text
            box = self.query_one(".details", VerticalScroll)
            box.query_one(Static).update(content(text))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """
        Offer to save only while there are events.

        Args:
            action (str): The name of the action.
            parameters (tuple[object, ...]): Its parameters.

        Returns:
            bool | None: Whether the action can run now.
        """
        if action == "save":
            return self._run is not None
        return True

    def action_save(self) -> None:
        """Write the events of the shown run into the current folder."""
        if self._run is None:
            return
        labels = self._labels
        try:
            # The name holds the time and a number, and nothing of the agent
            path = save_new(self._run.file_name(), self._run.as_stream())
        except OSError as error:
            text = fill(labels.inspector_not_saved, reason=str(error))
            self.notify(plain(text), severity="warning", markup=False)
            return
        text = fill(labels.inspector_saved, file=str(path))
        self.notify(plain(text), markup=False)


def _event_line(line: InspectedLine, labels: Labels) -> Content:
    """One line of events: its number, when it came, its type, and what it is about."""
    count = f" × {len(line.events)}" if len(line.events) > 1 else ""
    kind = "bold $text-error" if line.is_error else "bold"
    return Content.assemble(
        (f"{line.number:>4} {line.seconds:>7.2f} s  ", "$text-muted"),
        (_in_a_line(line.type), kind),
        (count, "$text-muted"),
        f"  {_in_a_line(labels.inspected(line))}",
    )


def _in_a_line(text: str) -> str:
    return " ".join(plain(text).split())
