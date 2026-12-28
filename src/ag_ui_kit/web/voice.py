"""Speech: a message that the user speaks, and an answer that the browser reads aloud."""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import secrets
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from fastapi import Request, Response
from nicegui import app, background_tasks, ui
from nicegui.events import GenericEventArguments
from starlette.requests import ClientDisconnect

from ag_ui_kit.client.session import ChatSession
from ag_ui_kit.config import MAX_RECORDING_SECONDS, MAX_RECORDING_SIZE
from ag_ui_kit.web.elements import icon_button, switch

_log = logging.getLogger("ag_ui_kit.web")

# What browsers record, with the ending that services expect and the signs of each kind
_KINDS = {
    "audio/webm": ("webm", 0, b"\x1aE\xdf\xa3"),
    "audio/mp4": ("m4a", 4, b"ftyp"),
    "audio/ogg": ("ogg", 0, b"OggS"),
}

_ADDRESS = "/_ag_ui_kit/recording/{key}"
_open: dict[str, VoiceControl] = {}
"""The microphones of the open chats, by a key that only the browser of each one knows."""


@dataclass(frozen=True, kw_only=True)
class Recording:
    """What the user said, as the browser recorded it."""

    data: bytes = field(repr=False)
    """The sound."""
    media_type: str
    """`audio/webm`, `audio/mp4` or `audio/ogg`, as the browser likes it."""

    @property
    def file_name(self) -> str:
        """A name with the right ending, which many services need."""
        return f"recording.{_KINDS[self.media_type][0]}"


Transcribe = Callable[[Recording], str | Awaitable[str]]
"""Turns a recording into text. A function that is not async runs in a thread of its own."""


@dataclass(frozen=True, kw_only=True)
class Voice:
    """Lets the user speak a message, and hear an answer.

    The recording goes to the server of the application and there to `transcribe`, and to
    nobody else. An answer is read by a voice of the user's device, so its text goes nowhere.

    Example:
        ```python
        async def transcribe(recording):
            file = (recording.file_name, recording.data)
            answer = await client.audio.transcriptions.create(model=MODEL, file=file)
            return answer.text


        web.run("http://127.0.0.1:8000/", voice=web.Voice(transcribe=transcribe))
        ```
    """

    transcribe: Transcribe | None = None
    """Turns a recording into text, which the user can correct before sending it. Without it,
    there is no microphone."""
    read_aloud: bool = False
    """Whether each answer has a button that reads it aloud."""
    language: str = ""
    """The language of the answers, such as `de-DE`. Without it, that of the browser."""
    max_seconds: int = 120
    """After how many seconds a recording ends by itself."""

    def __post_init__(self) -> None:
        """Check the values.

        Raises:
            ValueError: Neither direction is on, or `max_seconds` is out of range.
        """
        if self.transcribe is None and not self.read_aloud:
            raise ValueError("a voice needs `transcribe`, `read_aloud=True` or both")
        if not 1 <= self.max_seconds <= MAX_RECORDING_SECONDS:
            raise ValueError(f"max_seconds is from 1 to {MAX_RECORDING_SECONDS}")


class VoiceControl:
    """The microphone in the message box, and the line that says what it does."""

    def __init__(
        self, session: ChatSession, voice: Voice, *, on_text: Callable[[str], None]
    ) -> None:
        """Draw the line. `draw_button` puts the microphone on the page.

        Args:
            session: The conversation.
            voice: What the application allows.
            on_text: Called with the words of a recording.
        """
        self._session = session
        self._labels = session.labels
        self._voice = voice
        self._on_text = on_text
        self._work: asyncio.Task[None] | None = None
        self._state = ""
        self._is_receiving = False
        self._button: ui.button | None = None
        self._line = ui.label().classes("agk-voice-line").props("role=status")
        self._line.on("voice", self._change, js_handler="(event) => emit(event.detail)")

    def draw_button(self) -> None:
        """Draw the microphone, when the application can turn speech into text."""
        if self._voice.transcribe is None:
            return
        _serve_recordings()
        # A chat may leave a page that stays open
        for old, control in list(_open.items()):
            if control._line.is_deleted:
                del _open[old]
                control._cancel()
        key = secrets.token_urlsafe(16)
        _open[key] = self
        self._button = icon_button("sym_r_mic", self._labels.record)
        self._button.classes("agk-mic").props["aria-pressed"] = "false"
        self._button.on(
            "click",
            js_handler=f"""(event) => agk.record(event.currentTarget,
                getHtmlElement({self._line.id}), "{_ADDRESS.format(key=key)}",
                {self._voice.max_seconds})""",
        )

        def leave() -> None:
            _open.pop(key, None)
            self._cancel()

        self._button.client.on_delete(leave)

    def draw_reader(self) -> None:
        """Draw the button that reads the answer above it aloud, if the application wants it."""
        if not self._voice.read_aloud:
            return
        button = icon_button("sym_r_volume_up", self._labels.read_aloud)
        texts = json.dumps([self._voice.language, self._labels.stop_reading])
        button.on(
            "click",
            js_handler=f"""(event) => agk.speak(event.currentTarget,
                getHtmlElement({self._line.id}), ...{texts})""",
        )

    def _change(self, event: GenericEventArguments) -> None:
        """Follow what the browser does."""
        labels = self._labels
        if event.args in ("reading", "voiceless") and self._state:
            # An answer that is read has nothing to say about a recording
            return
        if event.args == "cancel":
            self._cancel()
            self._show()
        elif event.args == "asking":
            self._show("asking", labels.microphone_asked)
        elif event.args == "listening":
            self._show("listening", labels.listening)
        elif event.args == "sending":
            self._show("working", labels.transcribing)
        else:
            problems = {
                "refused": labels.microphone_refused,
                "missing": labels.microphone_missing,
                "insecure": labels.microphone_insecure,
                "voiceless": labels.no_voice,
                "lost": labels.speech_failed,
            }
            self._show(problem=problems.get(str(event.args), ""))

    def _show(self, state: str = "", text: str = "", *, problem: str = "") -> None:
        """Show what the microphone does, or why it does nothing."""
        self._state = state
        self._line.set_text(text or problem)
        switch(self._line, "agk-voice-problem", on=bool(problem))
        switch(self._line, "agk-voice-listening", on=state == "listening")
        if self._button is None:
            return
        names = {
            "asking": self._labels.cancel,
            "listening": self._labels.stop_recording,
            "working": self._labels.cancel,
        }
        icons = {
            "asking": "sym_r_close",
            "listening": "sym_r_stop",
            "working": "sym_r_progress_activity",
        }
        label = names.get(state, self._labels.record)
        self._button.set_icon(icons.get(state, "sym_r_mic"))
        self._button.props["aria-label"] = self._button.props["title"] = label
        self._button.props["aria-pressed"] = str(state == "listening").lower()
        # The next press then gives up, and does not start a second recording
        self._button.props["aria-busy"] = str(state == "working").lower()
        for name in ("listening", "working"):
            switch(self._button, f"agk-mic-{name}", on=state == name)

    def _lose(self) -> None:
        """Say that a recording did not arrive."""
        self._show(problem=self._labels.speech_failed)

    def _cancel(self) -> None:
        """Give up a recording that is turned into text."""
        if self._work is not None:
            self._work.cancel()
            self._work = None

    async def take(self, request: Request) -> int:
        """Turn a recording into text, one at a time.

        Args:
            request: The request of the browser. It is read only as far as its size is allowed.

        Returns:
            The HTTP status of the answer.
        """
        # The browser says that it sends over another connection, maybe a moment later
        for _ in range(100):
            if self._state != "listening":
                break
            await asyncio.sleep(0.02)
        if not self._is_wanted() or self._is_receiving:
            return 409
        self._is_receiving = True
        try:
            data = await self._receive(request)
        except ClientDisconnect:
            data = None
        finally:
            self._is_receiving = False
        # The user may have given up while the recording was on its way
        if not self._is_wanted():
            return 409
        if data is None:
            self._lose()
            return 413
        kind = request.headers.get("content-type", "")
        kind = kind.partition(";")[0].strip().lower()
        _, start, sign = _KINDS.get(kind, ("", 0, b""))
        if not sign or data[start : start + len(sign)] != sign:
            self._lose()
            return 415
        work = self._listen_to(Recording(data=data, media_type=kind))
        self._work = background_tasks.create(work, name="ag-ui-kit voice")
        return 202

    def _is_wanted(self) -> bool:
        """Tell whether the chat waits for a recording that has not come yet."""
        return self._state == "working" and self._work is None

    async def _receive(self, request: Request) -> bytes | None:
        """Read a recording, or nothing when it is too large or the user gives up."""
        size = request.headers.get("content-length", "")
        if size.isdecimal() and int(size) > MAX_RECORDING_SIZE:
            return None
        data = bytearray()
        async for piece in request.stream():
            data += piece
            if len(data) > MAX_RECORDING_SIZE or not self._is_wanted():
                return None
        return bytes(data)

    async def _listen_to(self, recording: Recording) -> None:
        """Ask the application for the words, and pass them on."""
        # `transcribe` and `on_error` can then show something with NiceGUI
        with self._line:
            await self._ask(recording)

    async def _ask(self, recording: Recording) -> None:
        try:
            text = (await _transcribed(self._voice.transcribe, recording)).strip()
        except Exception as error:  # noqa: BLE001
            _log.exception("the function that turns speech into text failed")
            self._work = None
            self._lose()
            await self._session.report(error)
            return
        self._work = None
        self._show(problem="" if text else self._labels.speech_empty)
        if text:
            self._on_text(text)


def _serve_recordings() -> None:
    """Take the recordings of all chats at one address.

    `ui.upload` stores a file whole before it asks about its size, so it does not fit.
    """
    if any(getattr(route, "path", "") == _ADDRESS for route in app.routes):
        return

    @app.post(_ADDRESS, include_in_schema=False)
    async def recording(key: str, request: Request) -> Response:
        control = _open.get(key)
        return Response(status_code=await control.take(request) if control else 404)


async def _transcribed(transcribe: Transcribe | None, recording: Recording) -> str:
    """Call the function of the application, which must not hold up the page."""
    assert transcribe is not None, "there is no microphone without it"
    found = (
        transcribe(recording)
        if inspect.iscoroutinefunction(transcribe)
        else await asyncio.to_thread(transcribe, recording)
    )
    text = await found if inspect.isawaitable(found) else found
    if not isinstance(text, str):
        raise TypeError(f"`transcribe` returned {type(text).__name__} and not a text")
    return text
