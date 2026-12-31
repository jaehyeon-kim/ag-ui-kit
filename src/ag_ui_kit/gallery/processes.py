"""The programs that the gallery starts, and the way of a chat to its agent."""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import signal
import socket
import subprocess
import sys
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from ag_ui_kit.gallery.variables import Censor

LINES = 200
"""So many of the last lines of a program are kept."""
STOP_SECONDS = 10
"""A program that has not ended by then is killed."""
_LONGEST_LINE = 2000
# The colours of a terminal, its other commands, and the single characters that steer it
_STEERS = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?|[\x00-\x08\x0b-\x1f\x7f-\x9f]"
)
_READ = 64 * 1024


class Program:
    """One program of an app, with the last lines that it has written."""

    def __init__(self, process: asyncio.subprocess.Process, lines: deque[str]) -> None:
        """Hold a process. `start` makes it.

        Args:
            process: The process.
            lines: Gets each line of its output.
        """
        self._process = process
        self.lines = lines
        self._reading: asyncio.Task[None] | None = None

    @classmethod
    async def start(
        cls,
        command: Sequence[str | Path],
        *,
        folder: Path,
        variables: Mapping[str, str],
        lines: deque[str],
        tell: Callable[[str], None],
    ) -> Program:
        """Start a program in a group of its own, so that what it starts ends with it.

        Args:
            command: The program and its arguments.
            folder: The folder in which it runs.
            variables: All of its environment variables.
            lines: Gets each line of its output.
            tell: Called with each line too.

        Returns:
            The running program.

        Raises:
            OSError: It cannot be started.
        """
        process = await asyncio.create_subprocess_exec(
            *command,
            cwd=folder,
            env=dict(variables),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=sys.platform != "win32",
        )
        made = cls(process, lines)
        made._reading = asyncio.create_task(made._read(Censor(variables), tell))
        return made

    @property
    def is_running(self) -> bool:
        """Whether the program has not ended."""
        return self._process.returncode is None

    @property
    def code(self) -> int | None:
        """The exit code of a program that has ended."""
        return self._process.returncode

    async def wait(self) -> int:
        """Wait until the program has ended and its last line is read.

        Returns:
            The exit code.
        """
        code = await self._process.wait()
        if self._reading is not None:
            # A program that it left behind may hold the output open
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._reading, 2)
        return code

    async def stop(self) -> None:
        """Ask the program to end, and kill it when it does not, with what it started."""
        if self.is_running:
            self._send(signal.SIGTERM)
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._process.wait(), STOP_SECONDS)
        # Also after the program has ended by itself, because what it started may still run
        self._send(getattr(signal, "SIGKILL", signal.SIGTERM))
        await self._process.wait()
        if self._reading is not None:
            self._reading.cancel()

    def _send(self, number: int) -> None:
        """Send a signal to the program and to what it has started."""
        # Its id is that of its group, and no other process gets it while the group has one
        with contextlib.suppress(ProcessLookupError, PermissionError):
            if sys.platform == "win32":
                self._process.terminate()
            else:
                os.killpg(self._process.pid, number)

    async def _read(self, censor: Censor, tell: Callable[[str], None]) -> None:
        """Read the output, also of a program that writes a very long line."""
        assert self._process.stdout is not None
        rest = b""
        while chunk := await self._process.stdout.read(_READ):
            *whole, rest = (rest + chunk).split(b"\n")
            if len(rest) > _READ:
                whole, rest = [*whole, rest], b""
            for line in whole:
                self._note(line, censor, tell)
        if rest:
            self._note(rest, censor, tell)

    def _note(self, line: bytes, censor: Censor, tell: Callable[[str], None]) -> None:
        # A line of somebody else must not steer the terminal that shows the log
        plain = _STEERS.sub("", line.decode("utf-8", "replace")).rstrip()
        # Cleaned before it is cut, or a half of a key would stay
        text = censor.clean(plain)[:_LONGEST_LINE]
        if text:
            self.lines.append(text)
            tell(text)


class Relay:
    """Passes the connections of a chat on to its agent, and knows how many are open.

    An open connection is a run, so the gallery does not stop an agent that still works after
    the user has closed the page.
    """

    def __init__(self, server: asyncio.Server, port: int) -> None:
        """Hold a server. `open` makes it.

        Args:
            server: The server.
            port: Its port on this computer.
        """
        self._server = server
        self.port = port
        self._open: set[asyncio.Task[None]] = set()

    @classmethod
    async def open(cls, agent_port: int) -> Relay:
        """Listen on a free port.

        Args:
            agent_port: The port of the agent on this computer.

        Returns:
            The relay.
        """
        works: set[asyncio.Task[None]] = set()

        async def take(
            reader: asyncio.StreamReader, writer: asyncio.StreamWriter
        ) -> None:
            task = asyncio.current_task()
            assert task is not None
            works.add(task)
            try:
                await _join(reader, writer, agent_port)
            finally:
                works.discard(task)
                writer.close()

        server = await asyncio.start_server(take, "127.0.0.1", 0)
        made = cls(server, server.sockets[0].getsockname()[1])
        made._open = works
        return made

    @property
    def is_busy(self) -> bool:
        """Whether the agent works."""
        return bool(self._open)

    async def close(self) -> None:
        """Stop listening, and end the open connections."""
        self._server.close()
        for task in list(self._open):
            task.cancel()


async def _join(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter, port: int
) -> None:
    """Copy both directions until one side has ended."""
    try:
        from_agent, to_agent = await asyncio.open_connection("127.0.0.1", port)
    except OSError:
        return

    async def copy(source: asyncio.StreamReader, target: asyncio.StreamWriter) -> None:
        with contextlib.suppress(ConnectionError):
            while chunk := await source.read(_READ):
                target.write(chunk)
                await target.drain()

    works = [
        asyncio.create_task(copy(reader, to_agent)),
        asyncio.create_task(copy(from_agent, writer)),
    ]
    try:
        await asyncio.wait(works, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for work in works:
            work.cancel()
        to_agent.close()


def free_port() -> int:
    """Return a port of this computer on which nothing listens.

    Returns:
        The port.
    """
    with socket.socket() as found:
        found.bind(("127.0.0.1", 0))
        port: int = found.getsockname()[1]
        return port
