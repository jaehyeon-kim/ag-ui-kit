"""Tests of the transport: framing, limits, HTTP errors and the check of a saved stream."""

import json
import time
import traceback
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest
import uvicorn
from ag_ui.core import RunAgentInput, UserMessage

from ag_ui_kit import AgentError, HttpAgent, ScriptedAgent, StreamError, check_stream
from ag_ui_kit.client import agent, sse
from ag_ui_kit.client.agent import shown_address
from ag_ui_kit.client.enforce import parse_event
from ag_ui_kit.client.scripted import ask_approval, call_tool, delegate, say
from ag_ui_kit.client.sse import read_events

START = {"type": "RUN_STARTED", "threadId": "t", "runId": "r"}
END = {"type": "RUN_FINISHED", "threadId": "t", "runId": "r"}
INPUT = RunAgentInput(
    thread_id="t", run_id="r", messages=[UserMessage(id="1", content="Hi")]
)


def _sse(*events: Any) -> str:
    """Return events as the text of a stream."""
    return "".join(f"data: {json.dumps(event)}\n\n" for event in events)


async def _read(*chunks: str) -> list[Any]:
    """Read the values of a stream that arrives in these chunks."""

    async def arrive() -> AsyncIterator[str]:
        for chunk in chunks:
            yield chunk

    return [value async for value in read_events(arrive())]


def _agent(
    answer: Callable[[httpx.Request], httpx.Response], **options: Any
) -> HttpAgent:
    """Return an agent whose server is a function."""
    return HttpAgent(
        "http://agent.test/run", transport=httpx.MockTransport(answer), **options
    )


async def _run(agent: HttpAgent) -> list[str]:
    """Return the types of the events of one run."""
    return [event.type.value async for event in agent.run(INPUT)]


@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("size", [1, 2, 5, 1000])
async def test_framing(end: str, size: int) -> None:
    """Every line end works, wherever the stream is split."""
    text = f': hello{end}data: {{"a":{end}data: 1}}{end}{end}event: x{end}data: 2{end}{end}'
    chunks = [text[i : i + size] for i in range(0, len(text), size)]
    assert await _read(*chunks) == [{"a": 1}, 2]


async def test_the_last_event_needs_no_empty_line() -> None:
    """An agent that closes the connection after its last line is read in full."""
    assert await _read("data: 1") == [1]


async def test_an_endless_event_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """The limit counts one event, not the whole stream."""
    monkeypatch.setattr(sse, "MAX_EVENT_SIZE", 50)
    many = [f"data: {n}\n\n" for n in range(100)]
    assert len(await _read(*many)) == 100
    with pytest.raises(StreamError, match="larger than 50 characters"):
        await _read("data: ", *["1" * 10] * 10)
    # Also one that arrives whole, and one that ends in the chunk that is too much
    whole = f"data: {'1' * 60}\n\n"
    for chunks in (
        [whole],
        ["data: 1\n\n" + whole],
        [whole[:40], whole[40:] + "data: 2"],
    ):
        with pytest.raises(StreamError, match="larger than 50 characters"):
            await _read(*chunks)
    # An empty line split over two chunks still ends its event
    twos = "2" * 35
    assert await _read("data: 1\n", f"\ndata: {twos}\n", "\n") == [1, int(twos)]


async def test_deep_json_is_refused() -> None:
    """Nesting above the limit is an error, and brackets in a text do not count."""
    with pytest.raises(StreamError, match="nested deeper than 100 levels"):
        await _read(f"data: {'[' * 5000}{']' * 5000}\n\n")
    brackets = json.dumps("[" * 500 + '"')
    assert await _read(f"data: {brackets}\n\n") == ["[" * 500 + '"']


async def test_an_open_text_is_read_once() -> None:
    """Quotes in a text without an end do not make the check of its depth slow."""
    text = "[" * 100 + '"' + '\\"' * 200_000 + "[" * 10
    start = time.monotonic()
    with pytest.raises(StreamError, match="not JSON"):
        await _read(f"data: {text}\n\n")
    assert time.monotonic() - start < 5


async def test_text_that_is_not_json_is_named() -> None:
    """The error shows the start of the data."""
    with pytest.raises(StreamError, match="an event is not JSON .*: hello"):
        await _read("data: hello\n\n")


async def test_a_run_is_posted() -> None:
    """The request holds the headers and the body AG-UI asks for."""
    seen: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        headers = {"content-type": "text/event-stream; charset=utf-8"}
        return httpx.Response(200, headers=headers, content=_sse(START, END).encode())

    agent = _agent(answer, headers={"Authorization": "Bearer x"})
    assert await _run(agent) == ["RUN_STARTED", "RUN_FINISHED"]
    assert seen[0].headers["accept"] == "text/event-stream"
    assert seen[0].headers["authorization"] == "Bearer x"
    body = json.loads(seen[0].content)
    assert body["messages"] == [{"id": "1", "role": "user", "content": "Hi"}]
    assert "resume" not in body


async def test_a_broken_connection_is_named() -> None:
    """An answer that is cut is not reported as an agent that cannot be reached."""

    async def cut() -> AsyncIterator[bytes]:
        yield _sse(START).encode()
        raise httpx.ReadError("")

    def answer(request: httpx.Request) -> httpx.Response:
        headers = {"content-type": "text/event-stream"}
        return httpx.Response(200, headers=headers, content=cut())

    with pytest.raises(StreamError, match=r"broke before the run ended \(ReadError\)"):
        await _run(_agent(answer))


async def test_a_saved_answer_has_a_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """An agent that never stops does not fill the memory of the check."""
    monkeypatch.setattr(agent, "MAX_STREAM_SIZE", 50)

    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=_sse(START, END))

    with pytest.raises(StreamError, match="longer than 50 characters"):
        await _agent(answer).fetch(INPUT)


async def test_a_stream_without_an_end_is_an_error() -> None:
    """A connection that closes early is not a finished run."""

    def answer(request: httpx.Request) -> httpx.Response:
        headers = {"content-type": "text/event-stream"}
        return httpx.Response(200, headers=headers, content=_sse(START).encode())

    with pytest.raises(StreamError, match="the stream ended before the run did"):
        await _run(_agent(answer))


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (
            httpx.Response(500, text="no\nmodel"),
            "refused the run with status 500: no model",
        ),
        (httpx.Response(404), "refused the run with status 404: Not Found"),
        (
            httpx.Response(307, headers={"location": "http://agent.test/run/"}),
            r"moved to http://agent\.test/run/\. Use that address",
        ),
    ],
)
async def test_http_errors_say_what_happened(
    response: httpx.Response, message: str
) -> None:
    """The error names the address, the status and the words of the agent."""
    with pytest.raises(AgentError, match=message) as raised:
        await _run(_agent(lambda request: response))
    assert "http://agent.test/run" in str(raised.value)


async def test_a_long_error_is_read_only_at_its_start() -> None:
    """An agent that refuses without an end does not hold the client."""
    sent: list[int] = []

    async def endless() -> AsyncIterator[bytes]:
        for number in range(1000):
            sent.append(number)
            yield b"no model " * 10

    response = httpx.Response(500, content=endless())
    with pytest.raises(AgentError) as raised:
        await _run(_agent(lambda request: response))
    reason = str(raised.value).partition("status 500: ")[2]
    assert reason == " ".join(("no model " * 40)[:300].split())
    assert len(sent) < 10


def _stream(text: str) -> httpx.Response:
    """Answer with a stream of this text."""
    kind = {"content-type": "text/event-stream"}
    return httpx.Response(200, text=text, headers=kind)


SECRET = 'to"ken-nobody-may-see'
HEADERS = {"Authorization": f"Bearer {SECRET}", "X-Count": "1"}
FAILED = {"type": "RUN_ERROR", "message": f"no user has {SECRET}"}


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(401, text=f"1 key, {SECRET}, is wrong"),
        httpx.Response(422, json={"headers": HEADERS}),
        httpx.Response(500, text="x" * 290 + SECRET + "x" * 100),
        httpx.Response(302, headers={"location": f"/login/{SECRET}"}),
        _stream(_sse({"kind": SECRET})),
        _stream(_sse("x" * 70 + SECRET)),
        _stream(f"data: {'x' * 70}{SECRET}\n\n"),
        _stream(_sse(START, {**START, "type": SECRET})),
        _stream(_sse(START, FAILED)),
    ],
)
async def test_no_message_shows_a_header(response: httpx.Response) -> None:
    """The agent may repeat the token that it got, whole or where a message cuts it."""
    told: list[str] = []
    agent = _agent(lambda request: response, headers=HEADERS, warn=told.append)
    try:
        async for event in agent.run(INPUT):
            told.append(getattr(event, "message", ""))
    except (AgentError, StreamError) as error:
        told.append("".join(traceback.format_exception(error)))
    text = "".join(told)
    assert "[hidden]" in text
    for start in range(len(SECRET) - 5):
        assert SECRET[start : start + 6] not in text


BASIC = {"Authorization": "Basic YW5uOnMzY3JldC13b3Jk"}  # ann:s3cret-word


@pytest.mark.parametrize(
    ("headers", "answer", "shown"),
    [
        (BASIC, "wrong password s3cret-word", "wrong password [hidden]"),
        (BASIC, "wrong login ann:s3cret-word", "wrong login [hidden]"),
        ({"Authorization": "Basic no-base64"}, "wrong no-base64", "wrong [hidden]"),
        (
            {"Cookie": "a=1; session=abcdef123"},
            "unknown session abcdef123",
            "unknown session [hidden]",
        ),
        ({"X-Api-Key": "k-1234567"}, "bad key k-1234567", "bad key [hidden]"),
        (
            {"X-Shop": "f3a9c1d27b6e4a5f8c0d"},
            "no f3a9c1d27b6e4a5f8c0d here",
            "no [hidden] here",
        ),
        ({"X-Client": "agent"}, "the agent is away", "the agent is away"),
        ({"X-Team": "shop one"}, "shop one is closed", "shop one is closed"),
    ],
)
async def test_only_the_secrets_of_the_headers_are_hidden(
    headers: dict[str, str], answer: str, shown: str
) -> None:
    """A password inside a value is one, and the name of a client is none."""
    refuse = httpx.Response(401, text=answer)
    with pytest.raises(AgentError) as raised:
        await _run(_agent(lambda request: refuse, headers=headers))
    assert str(raised.value) == (
        f"the agent at http://agent.test/run refused the run with status 401: {shown}"
    )


async def test_no_message_shows_the_whole_address() -> None:
    """A user, a password, a query and a fragment can hold a secret."""
    told: list[str] = []
    place = f"agent.test/run?key={SECRET}#{SECRET}"
    address = f"http://ann:{SECRET}@{place}"

    def broken(error: type[httpx.TransportError]) -> Any:
        def answer(request: httpx.Request) -> httpx.Response:
            raise error("", request=request)

        return answer

    answers: list[Any] = [
        *map(broken, (httpx.ConnectError, httpx.ReadError, httpx.ReadTimeout)),
        lambda request: httpx.Response(401, text="no"),
        lambda request: httpx.Response(302, headers={"location": address}),
        lambda request: httpx.Response(404),
    ]
    for answer in answers:
        agent = HttpAgent(
            address,
            capabilities_url=address,
            transport=httpx.MockTransport(answer),
            warn=told.append,
        )
        await agent.get_capabilities()
        with pytest.raises((AgentError, StreamError)) as raised:
            await _run(agent)
        told.append("".join(traceback.format_exception(raised.value)))
        assert "http://agent.test/run" in str(raised.value)
    with pytest.raises(AgentError) as refused:
        HttpAgent(place)
    told.append(str(refused.value))
    assert "'agent.test/run'" in told[-1]
    assert "no capabilities from http://agent.test/run: status 404" in told
    assert SECRET not in "".join(told)


@pytest.mark.parametrize(
    "error", [httpx.LocalProtocolError, httpx.ReadError, httpx.ConnectError]
)
async def test_an_error_of_the_connection_shows_no_secret(
    error: type[httpx.TransportError],
) -> None:
    """The HTTP library quotes a header that it refuses, such as one with a line end."""
    told: list[str] = []

    def refuse(request: httpx.Request) -> httpx.Response:
        raise error(f"Illegal header value b'Bearer {SECRET}\\n'", request=request)

    agent = HttpAgent(
        "http://agent.test/run",
        capabilities_url="http://agent.test/about",
        headers={"Authorization": f"Bearer {SECRET}\n"},
        transport=httpx.MockTransport(refuse),
        warn=told.append,
    )
    await agent.get_capabilities()
    with pytest.raises((AgentError, StreamError)) as raised:
        await _run(agent)
    told.append("".join(traceback.format_exception(raised.value)))
    assert len(told) == 2
    assert all("[hidden]" in text and SECRET not in text for text in told)


async def test_a_web_page_is_not_a_stream() -> None:
    """A wrong path often answers with a page."""
    page = httpx.Response(200, html="<p>Hello</p>")
    with pytest.raises(StreamError, match="answered with text/html"):
        await _run(_agent(lambda request: page))


def test_an_address_needs_its_scheme() -> None:
    """The error shows the address as it was given."""
    with pytest.raises(AgentError, match="'localhost:8000' must start with http://"):
        HttpAgent("localhost:8000")
    assert HttpAgent("HTTPS://localhost/A").url == "HTTPS://localhost/A"


@pytest.mark.parametrize("port", ["99999", "abc"])
def test_an_address_with_an_impossible_port(port: str) -> None:
    with pytest.raises(AgentError, match="is not right") as caught:
        HttpAgent(f"http://ann:hunter2@127.0.0.1:{port}/")
    assert "hunter2" not in str(caught.value)


@pytest.mark.parametrize(
    "login",
    [
        "ann:hunt/er2",
        "ann:hunt#er2",
        "ann:hunt?er2",
        "ann:x@hunt:y/er2",
        "ann:hunt]/er2",
    ],
)
def test_a_password_that_breaks_the_address_is_not_shown(login: str) -> None:
    address = f"http://{login}@127.0.0.1/"
    assert shown_address(address) == "http://..."
    with pytest.raises(AgentError, match="write / as %2F") as caught:
        HttpAgent(address)
    assert "hunt" not in str(caught.value)
    assert "er2" not in str(caught.value)


@pytest.mark.parametrize(
    ("address", "shown"),
    [
        ("http://127.0.0.1:8000/@ann?key=x", "http://127.0.0.1:8000/@ann"),
        ("http://ann:hunter2@[::1]:8000/a", "http://[::1]:8000/a"),
        ("https://ann@shop.example/a#b", "https://shop.example/a"),
        ("http://[::1]/a@b", "http://[::1]/a@b"),
        ("http://ann:/hunter2@127.0.0.1/", "http://..."),
        ("http://127.0.0.1/@ann", "http://127.0.0.1/@ann"),
        ("http://127.0.0.1:/a", "http://127.0.0.1:/a"),
        ("localhost:8000", "localhost:8000"),
    ],
)
def test_the_part_of_an_address_that_a_message_shows(address: str, shown: str) -> None:
    assert shown_address(address) == shown


@pytest.mark.parametrize(
    ("answer", "name", "warned"),
    [
        ({"identity": {"name": "Shop"}}, "Shop", False),
        ({"identity": "Shop"}, None, True),
    ],
)
async def test_capabilities_come_from_their_address(
    answer: Any, name: str | None, warned: bool
) -> None:
    """Valid ones are used, and wrong ones are left out with a warning."""
    warnings: list[str] = []
    url = "http://agent.test/capabilities"
    agent = _agent(
        lambda request: httpx.Response(200, json=answer),
        capabilities_url=url,
        warn=warnings.append,
    )
    found = await agent.get_capabilities()
    assert (found.identity.name if found and found.identity else None) == name
    assert [f"no capabilities from {url}" in warning for warning in warnings] == (
        [True] if warned else []
    )


async def test_the_scripted_agent_serves_http() -> None:
    """The script behaves the same over HTTP, and says when it is at its end."""
    script = ScriptedAgent([say("Hello")])
    transport = httpx.ASGITransport(app=script.app)  # type: ignore[arg-type]
    agent = HttpAgent("http://agent.test/", transport=transport)
    assert await _run(agent) == [
        "RUN_STARTED",
        "TEXT_MESSAGE_START",
        "TEXT_MESSAGE_CONTENT",
        "TEXT_MESSAGE_END",
        "RUN_FINISHED",
    ]
    assert script.inputs[0].messages[0].content == "Hi"
    assert await _run(agent) == ["RUN_ERROR"]
    async with httpx.AsyncClient(transport=transport) as client:
        wrong = await client.post("http://agent.test/", json={})
    assert wrong.status_code == 422


async def test_check_reports_a_good_stream() -> None:
    """The report counts the events and names what is still open."""
    script = [call_tool("a", result=1), ask_approval("b", message="Do b?")]
    transport = httpx.ASGITransport(app=ScriptedAgent([script]).app)  # type: ignore[arg-type]
    text = await HttpAgent("http://agent.test/", transport=transport).fetch(INPUT)
    check = check_stream(text)
    assert check.valid
    assert check.ended == "interrupt"
    assert check.events["TOOL_CALL_START"] == 2
    assert [call.name for call in check.calls_without_result] == ["b"]
    assert [interrupt.message for interrupt in check.open_interrupts] == ["Do b?"]


def test_check_finds_every_broken_rule() -> None:
    """The check goes on after an error, and each error has the number of its event."""
    content = {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m", "delta": "x"}
    text = _sse(START, content, {"type": "NEW"}, {"type": "STATE_DELTA"}, content)
    check = check_stream(text + "data: {\n\n")
    assert not check.valid
    assert check.ended is None
    assert [problem.event for problem in check.errors] == [2, 4, 5, 6, 6]
    assert "No active text message found with ID 'm'" in check.errors[0].message
    assert "delta: Field required" in check.errors[1].message
    assert "not JSON" in check.errors[3].message
    assert "the stream ended before the run did" in check.errors[4].message
    assert [problem.event for problem in check.warnings] == [3]


def test_check_needs_an_event() -> None:
    """A file that is no stream is an error, not an empty report."""
    with pytest.raises(StreamError, match="there is no event in the text"):
        check_stream("hello")


@pytest.mark.parametrize(
    ("value", "shown"), [("x", '"x"'), ("x" * 500, '"' + "x" * 79 + "...")]
)
def test_an_error_shows_a_long_value_cut(value: str, shown: str) -> None:
    """The message stays on one line, and a short value is whole."""
    with pytest.raises(StreamError) as raised:
        parse_event(value, lambda text: None)
    assert str(raised.value).endswith(f"with a type: {shown}")


@pytest.mark.parametrize(
    ("event", "kept", "warning"),
    [
        (
            {"type": "TEXT_MESSAGE_START", "messageId": "m", "role": "critic"},
            True,
            "removed /role from TEXT_MESSAGE_START",
        ),
        (
            {
                "type": "REASONING_ENCRYPTED_VALUE",
                "subtype": "new",
                "entityId": "e",
                "encryptedValue": "x",
            },
            False,
            "dropped an event REASONING_ENCRYPTED_VALUE",
        ),
    ],
)
def test_a_name_of_a_newer_protocol_does_not_end_the_run(
    event: Any, kept: bool, warning: str
) -> None:
    """An optional field goes, and an event goes whose needed field has the new name."""
    warnings: list[str] = []
    assert (parse_event(event, warnings.append) is not None) == kept
    assert [text.startswith(warning) for text in warnings] == [True]


def test_a_role_that_is_no_text_is_an_error() -> None:
    """A wrong kind of value is a defect of the agent, not a newer protocol."""
    with pytest.raises(StreamError, match="role"):
        parse_event(
            {"type": "TEXT_MESSAGE_START", "messageId": "m", "role": 1}, lambda _: None
        )


def test_a_result_in_a_snapshot_is_a_result() -> None:
    call = {"id": "c", "type": "function", "function": {"name": "f", "arguments": "{}"}}
    messages = [
        {"id": "a", "role": "assistant", "toolCalls": [call]},
        {"id": "t", "role": "tool", "toolCallId": "c", "content": "42"},
    ]
    report = check_stream(
        _sse(
            START,
            {"type": "TOOL_CALL_START", "toolCallId": "c", "toolCallName": "f"},
            {"type": "TOOL_CALL_END", "toolCallId": "c"},
            {"type": "MESSAGES_SNAPSHOT", "messages": messages},
            END,
        )
    )
    assert report.valid
    assert report.calls_without_result == []


def test_uvicorn_serves_a_script() -> None:
    """It takes a method for an application of an old kind, and fails with each request."""
    config = uvicorn.Config(ScriptedAgent([say("Hi")]).app)
    config.load()
    assert config.interface == "asgi3"


async def test_a_served_script_that_breaks_a_rule_ends_with_an_error() -> None:
    """The one who runs it reads what is wrong with the script."""
    twice = [delegate("r", say(text), subagent_id="x") for text in ("a", "b")]
    served = ScriptedAgent([twice])
    transport = httpx.ASGITransport(app=served.app)
    text = await HttpAgent("http://agent.test/", transport=transport).fetch(INPUT)
    assert '"RUN_ERROR"' in text
    assert "already started" in text
