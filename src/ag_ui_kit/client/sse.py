"""Reads the JSON objects of a Server-Sent Events stream, with limits on size and nesting."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator, Iterator
from typing import Any, cast

import httpx
from httpx_sse import EventSource, SSEError

from ag_ui_kit.client.errors import StreamError
from ag_ui_kit.client.inspector import seen
from ag_ui_kit.client.json_text import is_too_deep, load_json
from ag_ui_kit.config import MAX_EVENT_SIZE, MAX_JSON_DEPTH

# An empty line ends an event. A line ends with LF, CRLF or CR.
_EVENT_END = re.compile(r"(\r\n|\n|\r(?!\n))(\r\n|\n|\r)")


async def read_events(
    chunks: AsyncIterator[str],
    *,
    content_type: str = "text/event-stream",
    sent: int = 0,
) -> AsyncIterator[Any]:
    """Read the JSON value of each event of a stream.

    Args:
        chunks: The text of the stream, split anywhere.
        content_type: The Content-Type the agent answered with.
        sent: Characters of the run that the agent got. It may send them back in one event,
            with the files of the user, so the limit on an event grows by them.

    Yields:
        The parsed `data` of each event. Comments and events without data are skipped.

    Raises:
        StreamError: The answer is not an event stream, an event is not JSON, or it passes the
            limits of `ag_ui_kit.config`.
    """
    source = EventSource(cast(httpx.Response, _BoundedText(chunks, content_type, sent)))
    try:
        async for event in source.aiter_sse():
            if event.data:
                seen(event.data)
                yield parse_data(event.data)
    except SSEError as error:
        raise StreamError(
            f"the agent answered with {content_type or 'no content type'}, not with an event "
            "stream (text/event-stream). Check that the address is the agent's AG-UI endpoint"
        ) from error


def split_events(text: str) -> Iterator[str]:
    """Split a saved stream into the data of its events.

    Args:
        text: The Server-Sent Events, with any kind of line end.

    Yields:
        The data of each event that has some.
    """
    # The empty line at the end closes an event the file ends within
    response = httpx.Response(
        200,
        headers={"content-type": "text/event-stream; charset=utf-8"},
        content=f"{text}\n\n".encode(),
    )
    for event in EventSource(response).iter_sse():
        if event.data:
            yield event.data


class _BoundedText:
    """The two members of a response that httpx-sse reads, with a limit on each event.

    httpx-sse joins the lines of an event without a limit, so an agent that never ends one
    would fill the memory. This class stands in front of it and counts.
    """

    def __init__(
        self, chunks: AsyncIterator[str], content_type: str, sent: int
    ) -> None:
        self.headers = {"content-type": content_type}
        self._limit = MAX_EVENT_SIZE + sent
        self._chunks = chunks

    async def aiter_text(self) -> AsyncIterator[str]:
        """Yield the chunks, then an empty line that ends an event the agent left open.

        Raises:
            StreamError: An event passes the limit on its size.
        """
        size = 0
        tail = ""
        async for chunk in self._chunks:
            if not chunk:
                continue
            # The end of an event may be split over two chunks, so the last characters of the
            # chunk before are looked at again.
            seen = tail + chunk
            ends = [match.end() for match in _EVENT_END.finditer(seen)]
            # The events that end in this chunk, the first with what came of it before
            starts = [len(tail) - size, *ends]
            sizes = [end - start for start, end in zip(starts, [*ends, len(seen)])]
            size = sizes[-1]
            if max(sizes) > self._limit:
                raise StreamError(
                    f"one event is larger than {self._limit} characters, the limit for "
                    "an event"
                )
            tail = seen[-3:]
            yield chunk
        yield "\n\n"


def parse_data(data: str) -> Any:
    """Parse the data of one event as JSON.

    Args:
        data: The data, without the `data:` of its lines.

    Returns:
        The JSON value.

    Raises:
        StreamError: The data is not JSON or is nested too deep.
    """
    if is_too_deep(data):
        raise StreamError(f"an event is nested deeper than {MAX_JSON_DEPTH} levels")
    try:
        return load_json(data)
    except ValueError as error:
        shown = data if len(data) <= 80 else f"{data[:80]}..."
        raise StreamError(f"an event is not JSON ({error}): {shown}") from error
