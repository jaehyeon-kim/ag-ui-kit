"""Keeps the events of an agent as they came, for the inspector of a chat."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, fields
from datetime import datetime
from typing import Any, Literal

from ag_ui.core import BaseEvent

from ag_ui_kit.client.json_text import (
    is_too_deep,
    load_json,
    replace_halves,
    replace_texts,
)
from ag_ui_kit.client.usage import Usage
from ag_ui_kit.config import (
    MAX_INSPECTED_RUNS,
    MAX_INSPECTED_SIZE,
    MAX_INSPECTED_TEXT,
)

NOT_JSON = "?"
"""Stands in place of the type of an event that cannot be read."""

# The events that carry a long text in pieces, and the id that the pieces share
_PIECES = {
    "TEXT_MESSAGE_CONTENT": "messageId",
    "TEXT_MESSAGE_CHUNK": "messageId",
    "REASONING_MESSAGE_CONTENT": "messageId",
    "REASONING_MESSAGE_CHUNK": "messageId",
    "TOOL_CALL_ARGS": "toolCallId",
    "TOOL_CALL_CHUNK": "toolCallId",
}
# The first of these that an event has says what it is about
_ABOUT = (
    "toolCallName",
    "activityType",
    "delta",
    "message",
    "content",
    "stepName",
    "name",
    "snapshot",
    "outcome",
    "role",
)
_MAX_ABOUT = 200
_IN_LIST = 8
# Python ends a line at these too. In JSON they stand only inside a text
_LINE_ENDS = re.compile("[\x0b\x0c\x1c-\x1e\x85\u2028\u2029]")

_watcher: ContextVar[Callable[[str], None] | None] = ContextVar(
    "ag_ui_kit_watcher", default=None
)


@contextmanager
def watched(take: Callable[[str], None] | None) -> Iterator[None]:
    """Give the text of each event that is read inside the block to a function.

    Args:
        take: Takes the JSON text of an event before anything checks it. With None,
            nobody sees the events.

    Yields:
        Nothing.
    """
    token = _watcher.set(take)
    try:
        yield
    finally:
        _watcher.reset(token)


def seen(data: str) -> None:
    """Tell the one who watches, if there is one, of an event.

    Args:
        data: The JSON text of the event, as the agent sent it.
    """
    take = _watcher.get()
    if take is not None:
        take(data)


def text_of(event: BaseEvent) -> str:
    """Write an event as JSON, without the optional fields that it does not use.

    Args:
        event: The event.

    Returns:
        The JSON text.
    """
    # A script can hold half of an emoji, which Pydantic's own JSON refuses
    value = replace_halves(event.model_dump(mode="json", by_alias=True))
    for name, info in type(event).model_fields.items():
        if getattr(event, name) is None and not info.is_required():
            value.pop(info.serialization_alias or info.alias or name, None)
    return json.dumps(value, ensure_ascii=False)


@dataclass(frozen=True, kw_only=True, slots=True)
class InspectedEvent:
    """One event of an agent."""

    number: int
    """Its place in the run, from 1. `ag-ui-kit check` counts in the same way."""
    seconds: float
    """How long after the start of the run it came."""
    type: str
    """Its type, or `?` when it cannot be read."""
    about: str
    """What it is about, in a few words."""
    text: str
    """The JSON as the agent sent it."""
    piece_of: str = ""
    """The id of the text that it adds a piece to, or an empty text."""
    is_error: bool = False
    """Whether it says that the run or a tool failed."""


@dataclass(frozen=True, kw_only=True)
class InspectedLine:
    """One event, or several in a row that add to the same text."""

    events: tuple[InspectedEvent, ...]

    @property
    def number(self) -> int:
        """The place of the first event."""
        return self.events[0].number

    @property
    def type(self) -> str:
        """The type of the events."""
        return self.events[0].type

    @property
    def is_error(self) -> bool:
        """Whether the event says that the run or a tool failed."""
        return self.events[0].is_error

    @property
    def seconds(self) -> float:
        """When the first event came."""
        return self.events[0].seconds

    @property
    def about(self) -> str:
        """What the events are about: the whole text, when they are its pieces."""
        text = ""
        for event in self.events:
            text += event.about
            if len(text) > _MAX_ABOUT:
                return f"{text[:_MAX_ABOUT]}…"
        return text

    def details(self) -> str:
        """Write the events as indented JSON, to read them.

        Returns:
            The text, cut at a limit.
        """
        texts, size = [], 0
        for event in self.events:
            text = _indented(event.text)
            texts.append(text)
            size += len(text)
            if size > MAX_INSPECTED_TEXT:
                break
        return _cut("\n".join(texts))


@dataclass(kw_only=True)
class InspectedRun:
    """The events of one run."""

    number: int
    """Its place in the chat, from 1."""
    agent: str
    """The name of the agent, empty when the chat has a single one."""
    started: datetime
    events: list[InspectedEvent] = field(default_factory=list)
    end: Literal["", "finished", "failed", "stopped"] = ""
    """How it ended, empty while it goes."""
    error: str = ""
    """Why it failed."""
    usage: Usage | None = None
    """The tokens that it took, None until it ends."""
    left_out: int = 0
    """How many events were not kept, because the run passed the limit on its size."""
    size: int = 0
    """How many bytes the events take in memory."""

    def lines(self) -> list[InspectedLine]:
        """Put the pieces of one text that follow each other into one line.

        Returns:
            The lines, from the first to the last.
        """
        groups: list[list[InspectedEvent]] = []
        for event in self.events:
            last = groups[-1][-1] if groups else None
            if (
                last is not None
                and event.piece_of
                and (event.type, event.piece_of) == (last.type, last.piece_of)
            ):
                groups[-1].append(event)
            else:
                groups.append([event])
        return [InspectedLine(events=tuple(group)) for group in groups]

    def file_name(self) -> str:
        """Return a name for the file with the events.

        Returns:
            The name, such as `events-20261229-143055-2.sse`.
        """
        return f"events-{self.started:%Y%m%d-%H%M%S}-{self.number}.sse"

    def as_stream(self) -> str:
        """Write the events as Server-Sent Events, which `ag-ui-kit check` reads.

        Returns:
            The content of a file.
        """
        agent = " ".join(self.agent.split())
        lines = [f": run {self.number}{f' of {agent}' if agent else ''}"]
        if self.left_out:
            lines.append(f": {self.left_out} events are left out, because of the size")
        lines.append("")
        for event in self.events:
            lines += [f"data: {line}" for line in _lines_of(event.text)]
            lines.append("")
        return "\n".join([*lines, ""])


@dataclass(frozen=True, kw_only=True)
class InspectedTool:
    """A tool that the agent has, or that it has called."""

    name: str
    description: str = ""
    parameters: Mapping[str, Any] = field(default_factory=dict)
    is_frontend: bool = False
    """Whether it runs in the interface, and not in the agent."""
    calls: int = 0
    """How often the conversation shows a call of it."""

    def details(self) -> str:
        """Write the parameters as indented JSON Schema, to read them.

        Returns:
            The text, empty when the agent did not tell them.
        """
        return as_json(self.parameters) if self.parameters else ""


class Inspector:
    """The last runs of a chat, with every event as the agent sent it.

    A `ChatSession` with `inspector=True` has one as `session.inspector`.

    Example:
        ```python
        session = ChatSession("http://127.0.0.1:8000/", inspector=True)
        await session.send("Which orders are late?")
        run = session.inspector.runs[-1]
        Path(run.file_name()).write_text(run.as_stream(), encoding="utf-8")
        ```
    """

    def __init__(self) -> None:
        """Start without a run."""
        self.runs: list[InspectedRun] = []
        """The runs, from the oldest to the newest. Old ones are left out."""
        self.version = 0
        """Goes up with each change, so that a panel knows when to draw again."""
        self.hidden: Mapping[str, str] = {}
        """The messages with a password, each with what is kept in its place. An agent can
        send a message of the user back."""
        self._count = 0
        self._clock: Callable[[], datetime] = datetime.now

    @contextmanager
    def run(self, agent: str) -> Iterator[InspectedRun]:
        """Keep the events that are read inside the block.

        Args:
            agent: The name of the agent.

        Yields:
            The run.
        """
        self._count += 1
        run = InspectedRun(number=self._count, agent=agent, started=self._clock())
        self.runs.append(run)
        del self.runs[:-MAX_INSPECTED_RUNS]
        self.version += 1
        try:
            with watched(lambda data: self.add(run, data)):
                yield run
        except Exception as error:
            run.end, run.error = "failed", str(error)
            raise
        except BaseException:
            run.end = "stopped"
            raise
        else:
            run.end = "failed" if run.error else "finished"
        finally:
            self.version += 1

    def add(self, run: InspectedRun, data: str) -> None:
        """Keep one event.

        Args:
            run: The run that it belongs to.
            data: Its JSON text.
        """
        self.version += 1
        # Once an event is missing, those behind it would make no sense to a check
        if run.left_out:
            run.left_out += 1
            return
        if self.hidden:
            data = replace_texts(data, self.hidden)
        kind, about, piece_of, is_error = _read(data)
        event = InspectedEvent(
            number=len(run.events) + 1,
            seconds=(self._clock() - run.started).total_seconds(),
            type=kind,
            about=about,
            text=data,
            piece_of=piece_of,
            is_error=is_error,
        )
        size = _size_of(event)
        while (
            len(self.runs) > 1
            and self.runs[0] is not run
            and sum(kept.size for kept in self.runs) + size > MAX_INSPECTED_SIZE
        ):
            del self.runs[0]
        if run.size + size > MAX_INSPECTED_SIZE:
            run.left_out += 1
            return
        run.size += size
        run.events.append(event)


def as_json(value: Any) -> str:
    """Write a value as indented JSON, to read it.

    Args:
        value: The value, such as the shared state.

    Returns:
        The text, cut at a limit.
    """
    try:
        return _cut(json.dumps(value, ensure_ascii=False, indent=2, default=str))
    except (ValueError, RecursionError):
        return _cut(str(value))


def _size_of(event: InspectedEvent) -> int:
    """Return the bytes that an event takes: a short one is mostly the objects around it."""
    parts = (getattr(event, field.name) for field in fields(event))
    return sys.getsizeof(event) + sum(map(sys.getsizeof, parts)) + _IN_LIST


def _read(data: str) -> tuple[str, str, str, bool]:
    """Return the type of an event, what it is about, what it is a piece of, and whether it
    says that something failed."""
    try:
        value = None if is_too_deep(data) else load_json(data)
    except ValueError:
        value = None
    kind = value.get("type") if isinstance(value, dict) else None
    if not isinstance(value, dict) or not isinstance(kind, str):
        return NOT_JSON, data[:_MAX_ABOUT], "", False
    error = value.get("error") if kind == "TOOL_CALL_RESULT" else None
    about = next((value[key] for key in _ABOUT if value.get(key)), "")
    if isinstance(error, str) and error:
        about = error
    if isinstance(about, dict) and isinstance(about.get("type"), str):
        about = about["type"]
    if not isinstance(about, str):
        about = json.dumps(about, ensure_ascii=False)[: _MAX_ABOUT + 1]
    piece_of = value.get(_PIECES.get(kind, ""))
    return (
        kind[:80],
        about[: _MAX_ABOUT + 1],
        piece_of if isinstance(piece_of, str) else "",
        kind == "RUN_ERROR" or isinstance(error, str),
    )


def _lines_of(data: str) -> list[str]:
    """Split the JSON text of an event into lines that every reader of a stream splits so."""
    data = _LINE_ENDS.sub(lambda found: f"\\u{ord(found[0]):04x}", data)
    return re.split(r"\r\n|\r|\n", data)


def _indented(data: str) -> str:
    """Write the JSON text of an event with indents, or as it is when it cannot be read."""
    try:
        return data if is_too_deep(data) else as_json(load_json(data))
    except ValueError:
        return data


def _cut(text: str) -> str:
    return (
        text if len(text) <= MAX_INSPECTED_TEXT else f"{text[:MAX_INSPECTED_TEXT]}\n…"
    )
