"""Transport: posts a run to an agent and reads its events.

The names follow `@ag-ui/client`, the official TypeScript client, so that the official Python
client can take the place of this module when it is released.
"""

from __future__ import annotations

import base64
import inspect
import json
import logging
import re
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Mapping
from contextlib import asynccontextmanager, contextmanager
from typing import Any, Protocol, runtime_checkable
from urllib.parse import urlsplit

import httpx
from ag_ui.core import AgentCapabilities, BaseEvent, RunAgentInput, RunErrorEvent
from pydantic import ValidationError
from pydantic_core import PydanticSerializationError

from ag_ui_kit.client.chunks import ChunkExpander
from ag_ui_kit.client.enforce import Warn, parse_event
from ag_ui_kit.client.errors import AgentError, StreamError
from ag_ui_kit.client.json_text import replace_halves
from ag_ui_kit.client.sse import read_events
from ag_ui_kit.client.verify import Verifier
from ag_ui_kit.config import CONNECT_TIMEOUT, MAX_STREAM_SIZE, READ_TIMEOUT

_log = logging.getLogger("ag_ui_kit.client")

Headers = (
    Mapping[str, str] | Callable[[], Mapping[str, str] | Awaitable[Mapping[str, str]]]
)
"""The headers of a request, or a function that returns them before each one."""

_KEPT_HEADERS = 50
"""How many of the last headers of a function an error may still not show. A function that
renews a token gives the same one many times, and it counts once."""
# A shorter value, such as 1 or no, is no secret, and hiding it would spoil every sentence
_SHORTEST_SECRET = 4
_SECRET_NAME = re.compile(
    "auth|cookie|key|token|secret|pass|credential|session|signature", re.IGNORECASE
)
_PARTS_OF_ADDRESS = re.compile(r"([^/?#]*//)?([^/?#]*)(.*)", re.DOTALL)
# Long, with letters and digits and no space, as programs make them
_GENERATED = re.compile(r"(?=.*[A-Za-z])(?=.*\d)\S{20,}")


def wrong_in_address(address: str) -> str:
    """Say why no request can go to an address, without a part of its password.

    Args:
        address: The address.

    Returns:
        The reason, empty for an address that can be right.
    """
    try:
        # Reading the port checks it
        parts = urlsplit(address)
        _ = parts.port
        httpx.URL(address)
    except (ValueError, httpx.InvalidURL) as error:
        if "@" not in address:
            return str(error)
        # The words of the error can repeat a part of the password
        return (
            "look at the name of the server and its port. In a password, write / as %2F, "
            "? as %3F and # as %23"
        )
    return "" if parts.hostname else "it names no computer"


@runtime_checkable
class Agent(Protocol):
    """What a chat needs of an agent. `HttpAgent` and `ScriptedAgent` have it."""

    def run(self, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
        """Start a run and yield its events.

        Args:
            run_input: The thread, its messages, the tools, the state and the context.

        Returns:
            The events, checked and with chunks expanded.
        """
        ...

    async def get_capabilities(self) -> AgentCapabilities | None:
        """Return what the agent says it supports.

        Returns:
            The capabilities, or None when the agent does not say.
        """
        ...


class HttpAgent:
    """An AG-UI agent behind an HTTP address.

    Example:
        ```python
        agent = HttpAgent("http://127.0.0.1:8000/")
        async for event in agent.run(run_input):
            print(event.type)
        ```
    """

    def __init__(
        self,
        url: str,
        *,
        headers: Headers | None = None,
        capabilities: AgentCapabilities | None = None,
        capabilities_url: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        warn: Warn | None = None,
    ) -> None:
        """Describe the agent. Nothing is sent before the first run.

        Args:
            url: Address of the agent's AG-UI endpoint.
            headers: Headers for every request, such as an authorization, or a function
                that returns them, sync or async. It is called before each request, so it
                can give a new token when the old one runs out. No error and no
                warning shows a secret among them, also when the agent repeats it. That is
                the value of a name such as `Authorization`, `Cookie` or `X-Api-Key`, and
                one that looks as if a program made it.
            capabilities: What the agent supports, when the application knows it.
            capabilities_url: Address that answers with the capabilities as JSON. AG-UI
                defines their shape and no address, so the agent has to name one.
            transport: Transport of httpx, such as `httpx.ASGITransport(app)` in a test.
            warn: Called with a sentence for each part of a stream that is left out. Without
                it, the sentence goes to the logger `ag_ui_kit.client`.

        Raises:
            AgentError: The address does not start with http:// or https://, or it cannot
                be right, for example its port.
        """
        for address in (url, capabilities_url):
            if address is not None and not address.lower().startswith(
                ("http://", "https://")
            ):
                raise AgentError(
                    f"the agent's address {shown_address(address)!r} must start with "
                    "http:// or https://"
                )
            if address is not None and (reason := wrong_in_address(address)):
                raise AgentError(
                    f"the agent's address {shown_address(address)!r} is not right: "
                    f"{reason}"
                )
        self.url = url
        self._shown_url = shown_address(url)
        self._ask_headers = headers if callable(headers) else None
        self.headers = {} if callable(headers) else dict(headers or {})
        """The headers of every request, empty when a function gives them."""
        self._secrets = _list_secrets(self.headers)
        self._recent: deque[dict[str, str]] = deque(maxlen=_KEPT_HEADERS)
        self._capabilities = capabilities
        self._capabilities_url = capabilities_url
        self._transport = transport
        tell = warn or _log.warning
        self._warn: Warn = lambda text: tell(self._hide(text))

    async def run(self, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
        """Post a run and yield its events as they arrive.

        Args:
            run_input: The thread, its messages, the tools, the state and the context.

        Yields:
            The events, checked and with chunks expanded.

        Raises:
            AgentError: The agent cannot be reached, or it refused the run.
            StreamError: The stream breaks a rule of AG-UI, or ends before the run does.
        """
        body = _write(run_input)
        async with self._post(body) as response:
            content_type = response.headers.get("content-type", "")
            values = read_events(
                response.aiter_text(), content_type=content_type, sent=len(body)
            )
            async for event in process_events(values, self._warn):
                if isinstance(event, RunErrorEvent):
                    message = self._hide(event.message)
                    event = event.model_copy(update={"message": message})
                yield event

    async def fetch(self, run_input: RunAgentInput) -> str:
        """Post a run and return its stream as text, without checking it.

        Args:
            run_input: The thread, its messages, the tools, the state and the context.

        Returns:
            The Server-Sent Events as the agent sent them, for `check_stream`.

        Raises:
            AgentError: The agent cannot be reached, or it refused the run.
            StreamError: The connection breaks, or the answer passes the limit on its size.
        """
        chunks: list[str] = []
        size = 0
        async with self._post(_write(run_input)) as response:
            async for chunk in response.aiter_text():
                size += len(chunk)
                if size > MAX_STREAM_SIZE:
                    raise StreamError(
                        f"the answer is longer than {MAX_STREAM_SIZE} characters, the limit"
                    )
                chunks.append(chunk)
        return "".join(chunks)

    @asynccontextmanager
    async def _post(self, body: str) -> AsyncIterator[httpx.Response]:
        """Post a run, and turn errors of the connection into those of this package."""
        headers = {
            "Accept": "text/event-stream",
            "Cache-Control": "no-store",
            "Content-Type": "application/json",
            **await self._headers(),
        }
        with self._hiding():
            try:
                async with (
                    self._client() as client,
                    client.stream(
                        "POST", self.url, content=body, headers=headers
                    ) as response,
                ):
                    await self._check_response(response)
                    yield response
            except (httpx.RemoteProtocolError, httpx.ReadError) as error:
                raise StreamError(
                    f"the connection to {self._shown_url} broke before the run ended "
                    f"({str(error) or type(error).__name__})"
                ) from error
            except httpx.TimeoutException as error:
                raise AgentError(
                    f"the agent at {self._shown_url} did not answer in time"
                ) from error
            except httpx.HTTPError as error:
                raise AgentError(
                    f"cannot reach the agent at {self._shown_url} "
                    f"({str(error) or type(error).__name__}). Check that it runs and that the address is right"
                ) from error

    async def get_capabilities(self) -> AgentCapabilities | None:
        """Return what the agent says it supports.

        Returns:
            The capabilities given to the constructor, or those the capabilities address
            answers with. None when there are none or they are not valid, because a chat works
            without them.
        """
        if self._capabilities is None and self._capabilities_url is not None:
            try:
                headers = await self._headers()
                async with self._client() as client:
                    response = await client.get(self._capabilities_url, headers=headers)
                    response.raise_for_status()
                self._capabilities = AgentCapabilities.model_validate_json(
                    response.content
                )
            except (httpx.HTTPError, ValidationError, AgentError) as error:
                reason = (str(error) or type(error).__name__).splitlines()[0]
                if isinstance(error, httpx.HTTPStatusError):
                    # Its own words hold the whole address
                    reason = f"status {error.response.status_code}"
                place = shown_address(self._capabilities_url)
                self._warn(f"no capabilities from {place}: {self._hide(reason)}")
        return self._capabilities

    async def _headers(self) -> dict[str, str]:
        """Return the headers of the next request, and note what no message may show."""
        if self._ask_headers is None:
            return _checked(self.headers)
        try:
            given = self._ask_headers()
            if inspect.isawaitable(given):
                given = await given
            headers = dict(given)
        except Exception as error:
            # Its words may hold the secret, so they stay with the application
            raise AgentError(
                "the function for the headers of the agent failed "
                f"({type(error).__name__})"
            ) from error
        for name, value in headers.items():
            if not isinstance(name, str) or not isinstance(value, str):
                raise AgentError(
                    "the function for the headers of the agent returned a value that is "
                    f"no text, but {type(value).__name__}"
                )
        _checked(headers)
        if headers in self._recent:
            # Those that are still in use must be the last to be forgotten
            self._recent.remove(headers)
            self._recent.append(headers)
        else:
            self._recent.append(headers)
            found = {one for past in self._recent for one in _list_secrets(past)}
            self._secrets = sorted(found, key=len, reverse=True)
        return headers

    def _hide(self, text: str) -> str:
        """Take the values of the headers out of a text, which the agent may have written."""
        for secret in self._secrets:
            text = text.replace(secret, "[hidden]")
            if "..." not in text:
                continue
            # A message cuts a long value of the agent, and may divide the secret in it
            for size in range(len(secret) - 1, _SHORTEST_SECRET - 1, -1):
                text = text.replace(f"{secret[:size]}...", "[hidden]...")
                text = text.replace(f"...{secret[-size:]}", "...[hidden]")
        return text

    @contextmanager
    def _hiding(self) -> Iterator[None]:
        """Raise an error of this package again without the values of the headers."""
        try:
            yield
        except (AgentError, StreamError) as error:
            text = self._hide(str(error))
            if text == str(error):
                raise
            raise type(error)(text) from None

    def _client(self) -> httpx.AsyncClient:
        """Return a client for one request."""
        return httpx.AsyncClient(
            timeout=httpx.Timeout(READ_TIMEOUT, connect=CONNECT_TIMEOUT),
            transport=self._transport,
        )

    async def _check_response(self, response: httpx.Response) -> None:
        """Raise an error that names the status and the agent's own words, if it refused."""
        if response.status_code == httpx.codes.OK:
            return
        if response.is_redirect:
            target = shown_address(response.headers.get("location", "another address"))
            raise AgentError(
                f"the agent at {self._shown_url} moved to {target}. Use that address instead"
            )
        text = ""
        # A value that the cut would divide could not be found
        enough = 300 + max(map(len, self._secrets), default=0)
        async for chunk in response.aiter_text():
            text += chunk
            if len(text) > enough:
                break
        reason = " ".join(self._hide(text)[:300].split()) or response.reason_phrase
        raise AgentError(
            f"the agent at {self._shown_url} refused the run with status "
            f"{response.status_code}: {reason}"
        )


def _checked(headers: dict[str, str]) -> dict[str, str]:
    """Return the headers, or raise an error for one that HTTP cannot carry."""
    for name, value in headers.items():
        if not name.isascii() or not value.isascii():
            # The value can be a secret
            raise AgentError(
                f"the header {name!r} of the agent has a sign that is not ASCII. Encode its "
                "value, for example with urllib.parse.quote"
            )
    return headers


def shown_address(url: str) -> str:
    """Return the part of an address that a message may show.

    Args:
        url: The address.

    Returns:
        The address without a user, a password, a query and a fragment, which can hold a
        secret. Only its start is left when a password can be told to go on behind a /,
        ? or #. One such as `ann:12/34` looks like a port and a path, and is shown.
    """
    found = _PARTS_OF_ADDRESS.match(url)
    assert found is not None, "each part of the pattern can be empty"
    scheme, server, rest = found.groups(default="")
    port = server.rpartition(":")[2] if ":" in server else ""
    # An IPv6 address has a : in its brackets
    is_ipv6 = server.rpartition("@")[2].startswith("[") and server.endswith("]")
    is_port = port.isdecimal() or is_ipv6 or ":" not in server
    if "@" in rest and ("@" in server or not is_port):
        # A password with a /, ? or # in it ends the name of the server too early
        return f"{scheme}..."
    return scheme + server.rpartition("@")[2] + re.split("[?#]", rest, maxsplit=1)[0]


def _list_secrets(headers: Mapping[str, str]) -> list[str]:
    """List what no message may show, as text and as it stands in JSON.

    The longest comes first, because one may hold another.
    """
    found: set[str] = set()
    for name, value in headers.items():
        value = value.strip()
        if not _SECRET_NAME.search(name) and not _GENERATED.fullmatch(value):
            continue
        scheme, _, rest = value.partition(" ")
        parts = [value, rest.strip()]
        if scheme.lower() == "basic":
            parts += _read_basic(rest)
        if name.lower() == "cookie":
            parts += [one.partition("=")[2].strip() for one in value.split(";")]
        for part in parts:
            if len(part) >= _SHORTEST_SECRET:
                found |= {part, json.dumps(part)[1:-1]}
    return sorted(found, key=len, reverse=True)


def _read_basic(text: str) -> list[str]:
    """Return the `user:password` of a Basic authorization, and the password alone."""
    try:
        login = base64.b64decode(text).decode("utf-8", "replace")
    except ValueError:
        return []
    return [login, login.partition(":")[2]]


async def process_events(
    values: AsyncIterator[Any], warn: Warn
) -> AsyncIterator[BaseEvent]:
    """Turn the JSON values of a stream into checked events.

    Args:
        values: The parsed JSON of each event.
        warn: Called with a sentence for each part that is left out.

    Yields:
        The events that AG-UI describes, with chunks expanded.

    Raises:
        StreamError: An event is malformed or out of order, or the stream ends before a run
            does.
    """
    expander = ChunkExpander()
    verifier = Verifier()
    async for value in values:
        event = parse_event(value, warn)
        if event is None:
            continue
        for expanded in expander.expand(event):
            verifier.check(expanded)
            yield expanded
    if verifier.ended is None:
        raise StreamError(
            "the stream ended before the run did: no RUN_FINISHED or RUN_ERROR"
        )


def _write(run_input: RunAgentInput) -> str:
    """Write a run as JSON, also with half of a UTF-16 pair from the application."""
    try:
        return run_input.model_dump_json(by_alias=True)
    except PydanticSerializationError:
        values = replace_halves(run_input.model_dump(by_alias=True))
        return RunAgentInput.model_validate(values).model_dump_json(by_alias=True)
