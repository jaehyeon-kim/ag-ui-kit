"""The apps on the disk: the examples of the image, and what users have uploaded."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from ag_ui_kit.gallery.archive import unpack, without_gallery
from ag_ui_kit.gallery.spec import SPEC, AppError, AppSpec, folder_name, read_app

Status = Literal["installing", "ready", "starting", "running", "failed"]
_NOTE = "app.json"
_IN_USE_SECONDS = 5.0
_PYTHON = f"{sys.version_info.major}.{sys.version_info.minor}"


@dataclass
class App:
    """One app of the gallery, and how it is."""

    name: str
    """The name of its folder, and of its path in the gallery."""
    spec: AppSpec
    folder: Path
    """Its code, in which its programs run."""
    python: Path
    """The Python with its packages."""
    uploaded: datetime | None = None
    """When a user has uploaded it, or None for an example."""
    status: Status = "ready"
    reason: str = ""
    """What the user can do, or what is going on."""
    lines: list[str] = field(default_factory=list)
    """The last lines of a program that failed."""
    is_named: bool = False
    """Whether AG_UI_KIT_AGENT names its agent, and nobody has uploaded it."""

    @property
    def is_served(self) -> bool:
        """Whether the gallery makes its chat, for an agent that runs elsewhere."""
        return self.is_named or not self.spec.has_own_chat

    @property
    def is_example(self) -> bool:
        """Whether the app is one of the examples of the image."""
        return self.uploaded is None and not self.is_named

    @property
    def can_be_deleted(self) -> bool:
        """Whether a user has uploaded the app."""
        return self.uploaded is not None


class Library:
    """The folders of the apps."""

    def __init__(self, root: Path, examples: Path | None = None) -> None:
        """Make the folder for what users upload.

        Args:
            root: The folder that the gallery writes to.
            examples: The folder with the examples, or None.

        Raises:
            AppError: The folder cannot be written.
        """
        self._apps = root / "apps"
        self._state = root / "state"
        self._examples = examples
        self.cache = root / "cache"
        self._naming = threading.Lock()
        try:
            for folder in (self._apps, self._state, self.cache):
                folder.mkdir(parents=True, exist_ok=True)
            tempfile.TemporaryFile(dir=root).close()
        except OSError as error:
            raise AppError(f"{root} cannot be written: {error.strerror}") from None

    def read(self) -> dict[str, App]:
        """Read every app, the examples first and then the newest upload.

        Returns:
            The apps by name. One that cannot be read has the status `failed`.
        """
        found: dict[str, App] = {}
        examples = self._examples
        for folder in sorted(examples.iterdir()) if examples else []:
            if (folder / SPEC).is_file():
                spec = read_app(folder)
                name = folder_name(spec.title, found)
                found[name] = App(name, spec, folder, Path(sys.executable))
        uploads = []
        for place in self._apps.iterdir():
            if place.name.startswith("."):
                # An upload that a stop of the gallery has cut off
                shutil.rmtree(place, ignore_errors=True)
            elif place.is_dir():
                uploads.append(self._read_upload(place))
        for app in [app for app in uploads if app.name in found]:
            # It came before the example that has its name now
            uploads.remove(app)
            uploads.append(self._rename(app, {*found, *(one.name for one in uploads)}))
        uploads.sort(key=lambda app: str(app.uploaded), reverse=True)
        return found | {app.name: app for app in uploads}

    def add(self, file: Path, taken: set[str]) -> App:
        """Unpack an upload into a folder of its own.

        Args:
            file: The zip file.
            taken: The names of the apps that are there.

        Returns:
            The app, whose packages are not installed yet.

        Raises:
            AppError: The zip file or its `app.yaml` is wrong, or the disk is full.
        """
        try:
            return self._add(file, taken)
        except OSError as error:
            raise AppError(f"the app cannot be stored: {error.strerror}") from None

    def _add(self, file: Path, taken: set[str]) -> App:
        with tempfile.TemporaryDirectory(dir=self._apps, prefix=".new-") as place:
            whole = Path(place) / "app"
            whole.mkdir()
            unpack(file, whole / "code")
            spec = read_app(whole / "code")
            if spec.gallery is not None:
                # A zip file that `ag-ui-kit apps upload` has not made
                file = whole / "code" / SPEC
                file.write_text(without_gallery(file.read_text("utf-8-sig")), "utf-8")
            uploaded = datetime.now(UTC)
            _write_note(whole, uploaded, python=None)
            # Two uploads at once would choose the same name
            with self._naming:
                there = {one.name for one in self._apps.iterdir()}
                name = folder_name(spec.title, taken | there)
                whole.rename(self._apps / name)
        status: Status = "installing" if spec.has_own_chat else "ready"
        return self._app_of(name, spec, uploaded, status)

    def installed(self, app: App) -> None:
        """Note that the packages of an app are installed, for this version of Python.

        Args:
            app: The app.
        """
        assert app.uploaded is not None
        _write_note(self._apps / app.name, app.uploaded, python=_PYTHON)

    def delete(self, app: App) -> None:
        """Remove the code, the packages and the state of an upload.

        Args:
            app: The app, which does not run.

        Raises:
            AppError: A file cannot be removed.
        """
        try:
            for folder in (self._apps / app.name, self.state_of(app)):
                _remove(folder)
        except OSError as error:
            raise AppError(
                f"{error.filename} cannot be removed: {error.strerror}"
            ) from None

    def environment_of(self, app: App) -> Path:
        """Return the folder with the virtual environment of an upload.

        Args:
            app: The app.

        Returns:
            The folder.
        """
        return self._apps / app.name / "env"

    def state_of(self, app: App) -> Path:
        """Return the folder in which NiceGUI keeps what an app stores for its users.

        Args:
            app: The app.

        Returns:
            The folder.
        """
        return self._state / app.name

    def _read_upload(self, place: Path) -> App:
        """Read an upload, whose packages may be those of another Python."""
        try:
            note = json.loads((place / _NOTE).read_text(encoding="utf-8"))
            uploaded = datetime.fromisoformat(note["uploaded"])
        except (OSError, ValueError, KeyError, TypeError):
            note = {}
            changed = place.stat().st_mtime
            uploaded = datetime.fromtimestamp(changed, UTC)
        try:
            spec = read_app(place / "code")
        except AppError as error:
            unknown = AppSpec(title=place.name)
            app = self._app_of(place.name, unknown, uploaded, "failed")
            # Such as the format of an earlier release
            wrong = ". ".join(str(error).splitlines())
            app.reason = (
                f"{wrong}. Correct it, upload the app again, and delete this one."
            )
            return app
        app = self._app_of(place.name, spec, uploaded, "ready")
        if app.is_served:
            return app
        if note.get("python") != _PYTHON or not app.python.exists():
            app.status = "installing"
        return app

    def _rename(self, app: App, taken: set[str]) -> App:
        """Give an upload the next free name. Its packages are installed again."""
        assert app.uploaded is not None
        name = folder_name(app.name, taken)
        try:
            (self._apps / app.name).rename(self._apps / name)
            if self.state_of(app).exists():
                self.state_of(app).rename(self._state / name)
            _write_note(self._apps / name, app.uploaded, python=None)
        except OSError as error:
            raise AppError(
                f"{app.name} cannot be renamed to {name}: {error.strerror}"
            ) from None
        return self._read_upload(self._apps / name)

    def _app_of(
        self, name: str, spec: AppSpec, uploaded: datetime, status: Status
    ) -> App:
        place = self._apps / name
        inside = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
        # The chat that the gallery makes needs no packages of its own
        own = place / "env" / inside
        python = own if spec.has_own_chat else Path(sys.executable)
        return App(name, spec, place / "code", python, uploaded, status)


def _write_note(place: Path, uploaded: datetime, *, python: str | None) -> None:
    """Write what the folder itself does not tell."""
    note = {"uploaded": uploaded.isoformat(), "python": python}
    (place / _NOTE).write_text(json.dumps(note), encoding="utf-8")


def _remove(folder: Path) -> None:
    """Remove a folder, and wait for a program that still uses a file of it.

    In Windows the Python of a virtual environment starts a second process, which ends a
    moment after the first one.
    """
    until = time.monotonic() + _IN_USE_SECONDS
    while folder.exists():
        try:
            shutil.rmtree(folder)
        except PermissionError:
            if time.monotonic() > until:
                raise
            time.sleep(0.1)
