"""The background work of the gallery: installs, loads data, starts, watches and stops apps."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sys
import time
from collections import deque
from collections.abc import Callable, Coroutine, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from ag_ui_kit.config import KEEP_RUNNING
from ag_ui_kit.gallery.library import App, Library, Status
from ag_ui_kit.gallery.processes import LINES, Program, Relay, free_port
from ag_ui_kit.gallery.spec import AppError, AppSpec, folder_name
from ag_ui_kit.gallery.variables import (
    needs_key,
    ollama_address,
    plain_variables,
    provider_of,
    variables_of,
    variables_of_chat,
    variables_of_made_chat,
    without_login,
)

START_SECONDS = 120
"""An app that does not answer by then has failed."""
IDLE_SECONDS = 15 * 60
"""An app stops after this time without a page and without a run of its agent."""
MAX_RESTARTS = 3
"""So often in a row an app starts again after it has ended by itself."""
STEADY_SECONDS = 5 * 60
"""An app that has run for this time is healthy, and its restarts count from 0 again."""
_LOOK_SECONDS = 1.0
_LOAD_AGAIN_SECONDS = 5.0
_ASK_OLLAMA_SECONDS = 15.0
_SHOWN_LINES = 20

_log = logging.getLogger(__name__)


@dataclass
class _Run:
    """The programs of an app that is starting or running."""

    port: int
    programs: list[Program] = field(default_factory=list)
    relay: Relay | None = None
    pages: int = 0
    """The open requests and websockets of browsers."""
    last_used: float = field(default_factory=time.monotonic)
    since: float = field(default_factory=time.monotonic)


class Keeper:
    """Keeps the list of the apps, and everything that runs for them."""

    def __init__(
        self,
        library: Library,
        variables: Mapping[str, str],
        *,
        idle_seconds: float = IDLE_SECONDS,
        agent: str | None = None,
        has_login: bool = False,
    ) -> None:
        """Read the apps. Nothing starts before `open`.

        Args:
            library: The folders of the apps.
            variables: The environment variables of the gallery.
            idle_seconds: How long an app runs without a page.
            agent: The address of an agent that gets the chat of `ag-ui-kit serve`.
            has_login: Whether the gallery asks for a login.

        Raises:
            AppError: An example cannot be read.
        """
        self._library = library
        self._variables = dict(variables)
        self._idle_seconds = idle_seconds
        self._has_login = has_login
        self.apps = library.read()
        if agent is not None:
            spec = AppSpec(
                title=variables.get("AG_UI_KIT_TITLE") or "Agent",
                description="The agent that AG_UI_KIT_AGENT names",
                agent=agent,
            )
            name = folder_name(spec.title, self.apps)
            python = Path(sys.executable)
            self.apps[name] = App(name, spec, Path.cwd(), python, is_named=True)
        self.notes: dict[str, str] = {}
        """What the user has to do for the model of an app, by the name of the app."""
        self.notice = ""
        """What the user has to do for all apps with a model of Ollama."""
        self._runs: dict[str, _Run] = {}
        self._restarts: dict[str, int] = {}
        self._waits_for_data = {
            name for name, app in self.apps.items() if app.is_example and app.spec.data
        }
        self._without_packages: set[str] = set()
        self._unreadable = {
            name for name, app in self.apps.items() if app.status == "failed"
        }
        self._leaving: set[str] = set()
        """The apps that are being deleted, which nobody can start."""
        self._works: dict[str, asyncio.Task[None]] = {}
        self._loops: list[asyncio.Task[None]] = []
        self._changes: list[Callable[[], None]] = []

    # The list

    def on_change(self, tell: Callable[[], None]) -> Callable[[], None]:
        """Call a function after each change of the list.

        Args:
            tell: The function.

        Returns:
            Ends the calls.
        """
        self._changes.append(tell)

        def end() -> None:
            with contextlib.suppress(ValueError):
                self._changes.remove(tell)

        return end

    def find(self, name: str) -> App:
        """Return an app.

        Args:
            name: The name of its folder.

        Returns:
            The app.

        Raises:
            AppError: There is no such app.
        """
        if (app := self.apps.get(name)) is None:
            raise AppError(f"there is no app {name}")
        return app

    def hint(self, app: App) -> str:
        """Return what is going on with an app, or what the user has to do for it.

        Args:
            app: The app.

        Returns:
            A sentence, or an empty text.
        """
        if app.reason:
            return app.reason
        if needs_key(app.spec):
            return (
                f"{app.spec.model} needs a key. Write it in app.yaml under env, as "
                "llm_api_key, and upload the app again."
            )
        return self.notes.get(app.name, "")

    def port_of(self, name: str) -> int | None:
        """Return the port of the page of an app that runs, or None.

        Args:
            name: The name of the app.
        """
        app, run = self.apps.get(name), self._runs.get(name)
        return run.port if app and run and app.status == "running" else None

    @contextlib.contextmanager
    def used(self, name: str) -> Iterator[None]:
        """Keep an app running while a browser has a request or a websocket open.

        Args:
            name: The name of the app.
        """
        run = self._runs.get(name)
        if run is not None:
            run.pages += 1
        try:
            yield
        finally:
            if run is not None:
                run.pages -= 1
                run.last_used = time.monotonic()

    # Start and stop of the gallery

    def open(self) -> None:
        """Start the background work, in the running event loop."""
        for app in self.apps.values():
            if app.status == "installing":
                self._begin(app, self._install(app))
        for name in self._waits_for_data:
            self._begin(self.apps[name], self._load(self.apps[name]))
        self._loops = [
            asyncio.create_task(self._watch(), name="gallery watch"),
            asyncio.create_task(self._ask_ollama(), name="gallery ollama"),
        ]

    async def close(self) -> None:
        """End the background work and every program."""
        tasks = [*self._loops, *self._works.values()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await asyncio.gather(*(self._end(name) for name in list(self._runs)))

    # What a user does

    def start(self, name: str) -> App:
        """Start an app that a user has opened, unless it runs or starts already.

        Args:
            name: The name of the app.

        Returns:
            The app. `reason` says why it does not start.

        Raises:
            AppError: There is no such app.
        """
        app = self.find(name)
        is_at_work = app.status in ("installing", "starting", "running")
        cannot = name in self._works or name in self._leaving | self._unreadable
        if is_at_work or cannot:
            return app
        if name in self._without_packages:
            self._begin(app, self._install(app))
            self._set(app, "installing", "")
            return app
        if not self._may_start(app):
            return app
        self._restarts.pop(name, None)
        self._begin(app, self._run(app))
        # At once, so that a page does not see the status before
        self._set(app, "starting", "")
        return app

    async def add(self, file: Path) -> App:
        """Take the zip file of an app, and install its packages in the background.

        Args:
            file: The zip file.

        Returns:
            The app, with the status `installing`.

        Raises:
            AppError: The zip file or its `app.yaml` is wrong.
        """
        app = await asyncio.to_thread(self._library.add, file, set(self.apps))
        examples = {name: one for name, one in self.apps.items() if one.is_example}
        others = {name: one for name, one in self.apps.items() if not one.is_example}
        # The newest upload is the first one
        self.apps = {**examples, app.name: app, **others}
        if app.status == "installing":
            self._begin(app, self._install(app))
        self._tell()
        return app

    async def delete(self, name: str) -> None:
        """Stop an app of a user, and remove everything of it from the disk.

        Args:
            name: The name of the app.

        Raises:
            AppError: There is no such app, it is an example, or a file cannot be removed.
        """
        app = self.find(name)
        if app.is_example:
            raise AppError(f"{app.spec.title} is an example, which cannot be deleted")
        if not app.can_be_deleted:
            raise AppError(
                f"{app.spec.title} is there as long as AG_UI_KIT_AGENT names it"
            )
        if name in self._leaving:
            raise AppError(f"{app.spec.title} is being deleted already")
        # An open page would start it again
        self._leaving.add(name)
        try:
            if (work := self._works.get(name)) is not None:
                work.cancel()
                await asyncio.gather(work, return_exceptions=True)
            await self._end(name)
            await asyncio.to_thread(self._library.delete, app)
            self.apps.pop(name, None)
            self.notes.pop(name, None)
            self._without_packages.discard(name)
            self._unreadable.discard(name)
        except AppError as error:
            self._set(app, "failed", str(error))
            raise
        finally:
            self._leaving.discard(name)
        self._tell()

    # The work for one app

    def _begin(self, app: App, work: Coroutine[Any, Any, None]) -> None:
        """Run the work for an app. There is one at a time."""

        async def whole() -> None:
            try:
                await work
            except AppError as error:
                self._set(app, "failed", str(error))
            except Exception as error:  # noqa: BLE001
                _log.exception("the work for %s failed", app.name)
                self._set(app, "failed", f"{type(error).__name__}: {error}")
            finally:
                self._works.pop(app.name, None)
                # An open page can start the app now
                self._tell()

        self._works[app.name] = asyncio.create_task(whole(), name=f"app {app.name}")

    def _may_start(self, app: App) -> bool:
        """Refuse an app whose key is missing, and say where to write it."""
        if not needs_key(app.spec):
            return True
        app.reason, app.lines = "", []
        self._set(app, "failed", self.hint(app))
        return False

    async def _install(self, app: App) -> None:
        """Make the virtual environment of an upload."""
        self._without_packages.add(app.name)
        app.lines = []
        self._set(app, "installing", "")
        try:
            from uv import find_uv_bin

            uv = find_uv_bin()
        except (ImportError, FileNotFoundError):
            raise AppError(
                "uv, which installs the packages, is missing. Install it with "
                "pip install 'ag-ui-kit[gallery]'"
            ) from None
        place = self._library.environment_of(app)
        command = [uv, "pip", "install", "--python", place, "-r", "requirements.txt"]
        if (app.folder / "wheels").is_dir():
            command += ["--no-index", "--find-links", "wheels"]
        variables = plain_variables(self._variables) | {
            name: value
            for name, value in self._variables.items()
            if name.startswith("UV_")
        }
        variables["UV_CACHE_DIR"] = str(self._library.cache)
        lines: deque[str] = deque(maxlen=LINES)
        for step in (
            [uv, "venv", "--clear", "--python", sys.executable, place],
            command,
        ):
            code = await self._run_once(app, step, variables, lines, shows=True)
            if code != 0:
                app.lines = list(lines)[-_SHOWN_LINES:]
                raise AppError("The packages in requirements.txt cannot be installed.")
        await asyncio.to_thread(self._library.installed, app)
        self._without_packages.discard(app.name)
        self._set(app, "ready", "")

    async def _load(self, app: App) -> None:
        """Load the data of an example, again and again until its services answer."""
        assert app.spec.data is not None
        self._set(app, "starting", "Loading the data")
        while True:
            lines: deque[str] = deque(maxlen=LINES)
            command = [app.python, app.spec.data]
            code = await self._run_once(app, command, self._variables_of(app), lines)
            if code == 0:
                break
            # The program says which service is missing, and how to start it
            text = lines[0] if lines else f"{app.spec.data} ended with {code}"
            app.lines = list(lines)[-_SHOWN_LINES:]
            self._set(app, "starting", text)
            await asyncio.sleep(_LOAD_AGAIN_SECONDS)
        self._waits_for_data.discard(app.name)
        app.lines = []
        self._set(app, "ready", "")

    async def _run_once(
        self,
        app: App,
        command: list[Any],
        variables: Mapping[str, str],
        lines: deque[str],
        *,
        shows: bool = False,
    ) -> int:
        """Run a program to its end, which a cancel of the work brings too."""

        def tell(line: str) -> None:
            _log.info("[%s] %s", app.name, line)
            if shows:
                self._set(app, app.status, line)

        try:
            program = await Program.start(
                command, folder=app.folder, variables=variables, lines=lines, tell=tell
            )
        except OSError as error:
            raise AppError(
                f"{command[0]} cannot be started: {error.strerror}"
            ) from None
        try:
            return await program.wait()
        finally:
            await program.stop()

    async def _run(self, app: App) -> None:
        """Start the programs of an app, and wait until its page answers."""
        self._set(app, "starting", "")
        app.lines = []
        lines: deque[str] = deque(maxlen=LINES)
        run = self._runs[app.name] = _Run(free_port())
        variables = self._variables_of(app) | {"WEB_PORT": str(run.port)}
        programs = [[app.spec.web or "web.py"]]
        try:
            if app.is_served:
                variables["AG_UI_KIT_PORT"] = str(run.port)
                programs = [["-m", "ag_ui_kit", "serve"]]
            elif app.spec.is_agent_elsewhere:
                variables["AGENT_URL"] = app.spec.agent
            else:
                agent_port = free_port()
                run.relay = await Relay.open(agent_port)
                variables["AGENT_PORT"] = str(agent_port)
                variables["AGENT_URL"] = f"http://127.0.0.1:{run.relay.port}"
                programs.insert(0, [app.spec.agent])
            for arguments in programs:
                run.programs.append(
                    await Program.start(
                        [app.python, *arguments],
                        folder=app.folder,
                        variables=variables,
                        lines=lines,
                        tell=lambda line: _log.info("[%s] %s", app.name, line),
                    )
                )
            await self._until_it_answers(run, variables.get("AGENT_PORT"))
        except OSError as error:
            await self._fail(app, lines, f"{app.python} cannot be started: {error}")
        except AppError as error:
            await self._fail(app, lines, str(error))
        except BaseException:
            await self._end(app.name)
            raise
        else:
            run.since = run.last_used = time.monotonic()
            self._set(app, "running", "")

    async def _until_it_answers(self, run: _Run, agent_port: str | None) -> None:
        """Wait until the agent takes a connection and the page answers."""
        end = time.monotonic() + START_SECONDS
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            while True:
                for program in run.programs:
                    if not program.is_running:
                        await program.wait()
                        raise AppError(f"A program ended with {program.code}.")
                with contextlib.suppress(OSError, httpx.HTTPError):
                    if agent_port is not None:
                        opened = asyncio.open_connection("127.0.0.1", int(agent_port))
                        _, writer = await opened
                        writer.close()
                    await client.get(f"http://127.0.0.1:{run.port}/")
                    return
                if time.monotonic() > end:
                    raise AppError(
                        f"The app did not answer within {START_SECONDS} seconds. Its web "
                        "page has to listen on WEB_PORT, and its agent on AGENT_PORT."
                    )
                await asyncio.sleep(0.1)

    async def _fail(self, app: App, lines: deque[str], reason: str) -> None:
        """Stop what still runs of an app, and show the end of its log."""
        await self._end(app.name)
        app.lines = list(lines)[-_SHOWN_LINES:]
        self._set(app, "failed", reason)

    async def _end(self, name: str) -> None:
        """Stop the programs of an app."""
        if (run := self._runs.get(name)) is None:
            return
        if run.relay is not None:
            await run.relay.close()
        await asyncio.gather(*(program.stop() for program in run.programs))
        # Only now, so that `close` finds the programs again after a cancel of this stop
        if self._runs.get(name) is run:
            del self._runs[name]

    def _idle_limit(self, app: App) -> float:
        """Return how long an app runs without a page.

        Nobody here sees whether an agent elsewhere works. After the page is closed, its run
        can go on as long as the chat lets it.
        """
        if not app.spec.is_agent_elsewhere:
            return self._idle_seconds
        longest = KEEP_RUNNING
        if app.is_named:
            with contextlib.suppress(ValueError):
                longest = float(
                    self._variables.get("AG_UI_KIT_KEEP_RUNNING") or longest
                )
        return max(self._idle_seconds, longest)

    def _variables_of(self, app: App) -> dict[str, str]:
        if app.is_named:
            found = variables_of_chat(
                app.spec.agent, self._variables, has_login=self._has_login
            )
        elif app.is_served:
            found = variables_of_made_chat(
                app.spec, self._variables, has_login=self._has_login
            )
        else:
            found = variables_of(app.spec, self._variables, is_example=app.is_example)
        # NiceGUI would write it into the code, which nobody may write in the image
        found["NICEGUI_STORAGE_PATH"] = str(self._library.state_of(app))
        return found

    # The background loops

    async def _watch(self) -> None:
        """Start an app again that has ended, and stop one that nobody uses."""
        while True:
            await asyncio.sleep(_LOOK_SECONDS)
            now = time.monotonic()
            for name, run in list(self._runs.items()):
                app = self.apps.get(name)
                if app is None or app.status != "running" or name in self._works:
                    continue
                if any(not program.is_running for program in run.programs):
                    self._begin(app, self._restart(app, run))
                    continue
                if now - run.since > STEADY_SECONDS:
                    self._restarts.pop(name, None)
                is_used = run.pages or (run.relay and run.relay.is_busy)
                if is_used:
                    run.last_used = now
                elif now - run.last_used > self._idle_limit(app):
                    self._begin(app, self._rest(app))

    async def _rest(self, app: App) -> None:
        """Stop an app until somebody opens it again."""
        # First the status, so that no request goes to a program that ends
        self._set(app, "ready", "")
        await self._end(app.name)

    async def _restart(self, app: App, run: _Run) -> None:
        """Start an app again, unless it has ended too often."""
        count = self._restarts[app.name] = self._restarts.get(app.name, 0) + 1
        ended = next(one for one in run.programs if not one.is_running)
        await ended.wait()
        if count > MAX_RESTARTS:
            text = (
                f"The app has ended {count} times. The last exit code is {ended.code}."
            )
            await self._fail(app, ended.lines, text)
            return
        _log.warning("%s has ended with %s and starts again", app.name, ended.code)
        await self._end(app.name)
        await self._run(app)

    async def _ask_ollama(self) -> None:
        """Say what to do when Ollama does not answer, or has not the model of an app."""
        own = ollama_address(self._variables)
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            while True:
                # An app can name another Ollama, or a key for it
                asked: dict[tuple[str, str | None], dict[str, str]] = {}
                for name, app in self.apps.items():
                    if app.spec.model and provider_of(app.spec.model) == "ollama":
                        address = ollama_address(self._variables, app.spec)
                        model = app.spec.model.partition(":")[2]
                        asked.setdefault((address, app.spec.api_key), {})[name] = model
                notice = ""
                notes: dict[str, str] = {}
                for (address, key), wanted in asked.items():
                    text, found = await _notes_on(client, address, key, wanted)
                    notes |= found
                    if address == own:
                        notice = notice or text
                if (notice, notes) != (self.notice, self.notes):
                    self.notice, self.notes = notice, notes
                    self._tell()
                await asyncio.sleep(_ASK_OLLAMA_SECONDS)

    # Changes

    def _set(self, app: App, status: Status, reason: str) -> None:
        """Change the status of an app, and tell the open pages."""
        if (app.status, app.reason) != (status, reason):
            app.status, app.reason = status, reason
            self._tell()

    def _tell(self) -> None:
        for tell in list(self._changes):
            try:
                tell()
            except Exception:  # noqa: BLE001
                _log.exception("a page of the gallery did not take a change")


async def _notes_on(
    client: httpx.AsyncClient, address: str, key: str | None, wanted: Mapping[str, str]
) -> tuple[str, dict[str, str]]:
    """Ask Ollama for its models. Return a notice, and a sentence for each app without one."""
    try:
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        answer = await client.get(f"{address.rstrip('/')}/models", headers=headers)
        answer.raise_for_status()
        there = {str(one["id"]) for one in answer.json()["data"] or []}
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError):
        short = f"Ollama does not answer at {without_login(address)}"
        text = (
            f"{short}. Start it. On Linux it also has to listen for containers: "
            "OLLAMA_HOST=0.0.0.0 ollama serve"
        )
        return text, dict.fromkeys(wanted, short)
    return "", {
        name: f"Ollama does not have this model yet: ollama pull {model}"
        for name, model in wanted.items()
        if model not in there and f"{model}:latest" not in there
    }
