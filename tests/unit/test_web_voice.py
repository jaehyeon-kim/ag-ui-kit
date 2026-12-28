"""Tests of speech in the message box and below an answer, on a page."""

import asyncio
import re
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any, ClassVar

import pytest
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation

from ag_ui_kit import ChatSession, ScriptedAgent, web
from ag_ui_kit.client.scripted import say
from ag_ui_kit.web import voice as voices

WEBM = b"\x1aE\xdf\xa3" + b"\0" * 20


@asynccontextmanager
async def _open(**options: Any) -> AsyncIterator[tuple[User, ChatSession]]:
    """Open a page with a chat in a simulated browser."""
    chats: list[ChatSession] = []
    agent = ScriptedAgent([say("Yes.")], repeat=True)
    async with user_simulation(
        lambda: chats.append(web.chat(agent, **options))
    ) as user:
        await user.open("/")
        yield user, chats[0]


def _find(user: User, kind: type[Any], name: str) -> list[Any]:
    """List the elements of a kind with a class or a name."""
    with user:
        return [
            element
            for element in ElementFilter(kind=kind)
            if name in element.classes or element.props.get("aria-label") == name
        ]


def _tell(user: User, state: str) -> None:
    """Report a change of the microphone, as the browser does."""
    (line,) = _find(user, ui.label, "agk-voice-line")
    for listener in line._event_listeners.values():
        if listener.type == "voice":
            line._handle_event({"listener_id": listener.id, "args": state})


def _line(user: User) -> str:
    """Return what the chat says about the microphone."""
    (line,) = _find(user, ui.label, "agk-voice-line")
    return str(line.text)


def _box(user: User) -> ui.textarea:
    (box,) = _find(user, ui.textarea, "Message")
    return box  # type: ignore[no-any-return]


async def _speak(user: User, data: bytes = WEBM, kind: str = "audio/webm") -> None:
    """Send a recording as the browser does."""
    _tell(user, "listening")
    _tell(user, "sending")
    await _post(user, data, kind)


async def _post(user: User, data: Any = WEBM, kind: str = "audio/webm") -> int:
    """Send a request with a recording, and return the status of the answer."""
    (button,) = _find(user, ui.button, "agk-mic")
    scripts = str([entry.js_handler for entry in button._event_listeners.values()])
    (address,) = re.findall(r"/_ag_ui_kit/recording/[\w-]+", scripts)
    headers = {"content-type": kind}
    answer = await user.http_client.post(address, content=data, headers=headers)
    return answer.status_code


async def _until(check: Callable[[], bool]) -> None:
    """Wait until the page has what a test looks for."""
    for _ in range(300):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("the page did not change")


@pytest.mark.parametrize(
    "options", [{}, {"read_aloud": True, "max_seconds": 0}, {"max_seconds": 601}]
)
def test_a_voice_that_does_nothing_is_refused(options: dict[str, Any]) -> None:
    """Neither direction is on, or a recording has no sensible end."""
    if "max_seconds" in options:
        options = {"read_aloud": True, **options}
    with pytest.raises(ValueError, match="transcribe|max_seconds"):
        web.Voice(**options)


async def test_off_by_default() -> None:
    """A chat asks for no microphone and reads nothing."""
    async with _open() as (user, session):
        await session.send("Hi")
        await user.should_see("Yes.")
        assert not _find(user, ui.button, "Speak a message")
        assert not _find(user, ui.button, "Read aloud")


async def test_words_wait_in_the_box() -> None:
    """The user corrects them before they are sent."""
    heard: list[web.Recording] = []

    async def transcribe(recording: web.Recording) -> str:
        heard.append(recording)
        return " Which orders are late? "

    voice = web.Voice(transcribe=transcribe)
    async with _open(voice=voice) as (user, session):
        assert not _find(user, ui.button, "Read aloud")
        _box(user).value = "Hello. "
        await _speak(user, kind="audio/webm;codecs=opus")
        await _until(lambda: _box(user).value == "Hello. Which orders are late?")
        assert (heard[0].data, heard[0].media_type) == (WEBM, "audio/webm")
        assert heard[0].file_name == "recording.webm"
        assert session.messages == []
        assert _line(user) == ""


async def test_the_chat_says_what_the_microphone_does() -> None:
    """A screen reader hears it, and the button changes its name."""
    async with _open(voice=web.Voice(transcribe=lambda _: "")) as (user, _):
        (line,) = _find(user, ui.label, "agk-voice-line")
        assert line.props["role"] == "status"
        for state, name, words, is_pressed in (
            ("asking", "Cancel", "Waiting for the microphone", "false"),
            ("listening", "Finish speaking", "Listening.", "true"),
            ("sending", "Cancel", "Turning your words", "false"),
            ("idle", "Speak a message", "", "false"),
            ("refused", "Speak a message", "does not let", "false"),
            ("missing", "Speak a message", "No microphone", "false"),
            ("insecure", "Speak a message", "https", "false"),
            ("anything", "Speak a message", "", "false"),
        ):
            _tell(user, state)
            (button,) = _find(user, ui.button, "agk-mic")
            assert button.props["aria-label"] == name
            assert button.props["aria-pressed"] == is_pressed
            assert words in _line(user) if words else _line(user) == ""
        _tell(user, "listening")
        _tell(user, "reading")
        assert _line(user).startswith("Listening.")


async def test_a_function_that_waits_does_not_hold_up_the_page() -> None:
    """One that is not async runs in a thread."""
    threads: list[threading.Thread] = []

    def transcribe(recording: web.Recording) -> str:
        threads.append(threading.current_thread())
        return "Hi"

    async with _open(voice=web.Voice(transcribe=transcribe)) as (user, _):
        await _speak(user)
        await _until(lambda: _box(user).value == "Hi")
        assert threads[0] is not threading.current_thread()


@pytest.mark.parametrize("answer", [RuntimeError("secret"), None])
async def test_a_failure_goes_to_the_application(answer: Any) -> None:
    """The user reads that it failed, without the reason."""
    errors: list[Exception] = []

    def transcribe(recording: web.Recording) -> str:
        if isinstance(answer, Exception):
            raise answer
        return answer  # type: ignore[no-any-return]

    voice = web.Voice(transcribe=transcribe)
    async with _open(voice=voice, on_error=errors.append) as (user, _):
        await _speak(user)
        await _until(lambda: bool(errors))
        assert "could not be turned into text" in _line(user)
        await user.should_not_see("secret")
        # The next recording works on
        await _speak(user)
        await _until(lambda: len(errors) == 2)


async def test_silence_is_named() -> None:
    """Nothing goes into the box."""
    async with _open(voice=web.Voice(transcribe=lambda _: "  ")) as (user, _):
        await _speak(user)
        await _until(lambda: _line(user) == "No words were heard.")
        assert not _box(user).value


async def test_only_a_wanted_recording_is_passed_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The browser may send anything, at any time."""
    heard: list[web.Recording] = []

    def transcribe(recording: web.Recording) -> str:
        heard.append(recording)
        return "Hi"

    monkeypatch.setattr(voices, "MAX_RECORDING_SIZE", 100)
    async with _open(voice=web.Voice(transcribe=transcribe)) as (user, _):
        assert await _post(user) == 409
        await asyncio.sleep(0.05)
        assert heard == []
        for data, kind in (
            (b"<script>", "audio/webm"),
            (WEBM, "text/html"),
            (b"?", "text/html"),
            (WEBM + b"\0" * 100, "audio/webm"),
            (b"", "audio/mp4"),
        ):
            await _speak(user, data, kind)
            await _until(lambda: "could not be turned" in _line(user))
            _tell(user, "idle")
        await asyncio.sleep(0.05)
        assert heard == []


async def test_a_recording_can_be_given_up() -> None:
    """Its words do not appear later."""
    is_stopped = asyncio.Event()

    async def transcribe(recording: web.Recording) -> str:
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            is_stopped.set()
            raise
        return "Late"

    async with _open(voice=web.Voice(transcribe=transcribe)) as (user, _):
        await _speak(user)
        await asyncio.sleep(0.05)
        _tell(user, "cancel")
        await asyncio.wait_for(is_stopped.wait(), 2)
        assert (_line(user), _box(user).value or "") == ("", "")


async def test_one_recording_starts_one_transcription() -> None:
    """Each may cost money, and a cancel has to end all of the work."""
    started, ended = [], []

    async def transcribe(recording: web.Recording) -> str:
        started.append(recording)
        await asyncio.sleep(0.1)
        ended.append(recording)
        return "Late"

    async def slowly() -> AsyncIterator[bytes]:
        yield WEBM
        await asyncio.sleep(0.05)
        yield b"0"

    async with _open(voice=web.Voice(transcribe=transcribe)) as (user, _):
        _tell(user, "sending")
        answers = await asyncio.gather(*(_post(user, slowly()) for _ in range(10)))
        assert sorted(answers) == [202] + [409] * 9
        await asyncio.sleep(0.02)
        assert len(started) == 1
        _tell(user, "cancel")
        await asyncio.sleep(0.2)
        assert (ended, _box(user).value or "") == ([], "")


async def test_a_recording_that_is_too_large_is_not_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The rest of it never arrives, whether or not the browser tells its size."""
    monkeypatch.setattr(voices, "MAX_RECORDING_SIZE", 100)
    sent: list[int] = []

    async def endless() -> AsyncIterator[bytes]:
        for number in range(1000):
            sent.append(number)
            yield b"0" * 50

    class Asked:
        headers: ClassVar = {"content-length": "101", "content-type": "audio/webm"}

        def stream(self) -> AsyncIterator[bytes]:
            return endless()

    async with _open(voice=web.Voice(transcribe=lambda _: "Hi")) as (user, _):
        control = list(voices._open.values())[-1]
        for headers, pieces in ((Asked.headers, 0), ({}, 3)):
            asked: Any = Asked()
            asked.headers = headers
            _tell(user, "sending")
            assert await control.take(asked) == 413
            assert len(sent) == pieces
            assert "could not be turned" in _line(user)
            _tell(user, "idle")


async def test_a_recording_may_come_before_its_announcement() -> None:
    """The two use different connections."""
    async with _open(voice=web.Voice(transcribe=lambda _: "Hi")) as (user, _):
        _tell(user, "listening")
        answer = asyncio.create_task(_post(user))
        await asyncio.sleep(0.05)
        _tell(user, "sending")
        assert await answer == 202
        await _until(lambda: _box(user).value == "Hi")


async def test_a_closed_chat_takes_no_recording() -> None:
    """Its key goes with it, and a wrong one opens nothing."""
    async with _open(voice=web.Voice(transcribe=lambda _: "Hi")) as (user, _):
        answer = await user.http_client.post("/_ag_ui_kit/recording/x", content=WEBM)
        assert answer.status_code == 404
        (line,) = _find(user, ui.label, "agk-voice-line")
        key = list(voices._open)[-1]
        line.client.delete()
        assert key not in voices._open


async def test_an_answer_can_be_read_aloud() -> None:
    """It needs no microphone, and says so when the device has no voice."""
    voice = web.Voice(read_aloud=True, language="de-DE")
    async with _open(voice=voice) as (user, session):
        await session.send("Hi")
        await _until(lambda: bool(_find(user, ui.button, "Read aloud")))
        assert not _find(user, ui.button, "Speak a message")
        assert not _find(user, ui.button, "agk-mic")
        _tell(user, "voiceless")
        assert "no voice for the language" in _line(user)
        _tell(user, "reading")
        assert _line(user) == ""


async def test_a_chat_that_left_the_page_is_forgotten() -> None:
    """The page may stay open and draw another chat."""
    voice = web.Voice(transcribe=lambda _: "x")
    agent = ScriptedAgent([say("Yes.")])
    places: list[ui.column] = []

    def page() -> None:
        places.append(ui.column())
        with places[0]:
            web.chat(agent, voice=voice)

    async with user_simulation(page) as user:
        await user.open("/")
        first = set(voices._open)
        places[0].clear()
        with places[0]:
            web.chat(agent, voice=voice)
        assert first
        assert not first & set(voices._open)
        # The new chat begins
        await asyncio.sleep(0.01)
