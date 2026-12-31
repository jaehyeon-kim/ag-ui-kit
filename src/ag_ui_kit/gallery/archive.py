"""The zip file of an app: made by `ag-ui-kit apps upload`, and unpacked by the gallery."""

from __future__ import annotations

import lzma
import shutil
import stat
import tempfile
import zipfile
import zlib
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import BinaryIO

import yaml

from ag_ui_kit.gallery.spec import SPEC, AppError, parse_yaml

MEGABYTE = 1024 * 1024
MAX_ZIP = 200 * MEGABYTE
"""The bytes of a zip file."""
MAX_UNPACKED = 1024 * MEGABYTE
"""The bytes of its files after they are unpacked."""
MAX_FILES = 10_000
_CHUNK = MEGABYTE
# What a computer adds to a folder. A `.env` can hold a key, which is never in the zip file
_LEFT_OUT = {
    ".DS_Store",
    ".env",
    ".git",
    ".idea",
    ".mypy_cache",
    ".nicegui",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    ".vscode",
    "__MACOSX",
    "__pycache__",
    "node_modules",
    "venv",
}


def pack(folder: Path, target: BinaryIO) -> None:
    """Write the files of an app into a zip file, without what does not belong to it.

    Args:
        folder: The folder of the app.
        target: Where the zip file goes.
    """
    # Not strict, because a zip file cannot hold a date before 1980
    with zipfile.ZipFile(
        target, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False
    ) as made:
        for file in sorted(folder.rglob("*")):
            path = file.relative_to(folder)
            if not file.is_file() or _LEFT_OUT.intersection(path.parts):
                continue
            if path.as_posix() == SPEC:
                entry = zipfile.ZipInfo.from_file(file, SPEC, strict_timestamps=False)
                entry.compress_type = zipfile.ZIP_DEFLATED
                made.writestr(entry, without_gallery(file.read_text("utf-8-sig")))
            else:
                made.write(file, path.as_posix())


def without_gallery(text: str) -> str:
    """Take the field `gallery` out of an `app.yaml`, because it holds a password.

    Args:
        text: The content of the file, which `read_app` has accepted.

    Returns:
        The content without it. The comments stay, but for those in the field and those
            after it at the end of the file, which can hold an old password.
    """
    fields = parse_yaml(text)
    if "gallery" not in fields:
        return text
    kept: list[str] = []
    comments: list[str] = []
    is_inside = False
    for line in text.splitlines(keepends=True):
        if line.startswith("gallery:"):
            is_inside = True
        elif not is_inside:
            kept.append(line)
        elif line[0] == "#" or not line.strip():
            comments.append(line)
        elif line[0].isspace():
            # The comments before it were inside the section
            comments = []
        else:
            is_inside = False
            kept += [*comments, line]
            comments = []
    short = "".join(kept)
    del fields["gallery"]
    try:
        if parse_yaml(short) == fields:
            return short
    except yaml.YAMLError:
        pass
    # Written in another way than one line with fields below it
    return yaml.safe_dump(fields, allow_unicode=True, sort_keys=False)


def unpack(file: Path, target: Path) -> None:
    """Unpack the zip file of an app into a new folder.

    The files may lie in one folder inside the zip file, as many programs write it.

    Args:
        file: The zip file.
        target: The folder for its files, which does not exist yet.

    Raises:
        AppError: It is no zip file, it is too large, or a file in it would go outside of the
            folder.
    """
    if file.stat().st_size > MAX_ZIP:
        raise AppError(f"the zip file is larger than {MAX_ZIP // MEGABYTE} MB")
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".unpack-") as place:
        whole = Path(place) / "files"
        whole.mkdir()
        try:
            with zipfile.ZipFile(file) as given:
                _write(given, whole)
        # RuntimeError: a password. NotImplementedError: a compression that Python has not.
        # The errors of zlib and lzma, and ValueError: damaged data
        except (
            zipfile.BadZipFile,
            RuntimeError,
            NotImplementedError,
            EOFError,
            ValueError,
            lzma.LZMAError,
            zlib.error,
        ) as error:
            raise AppError(
                f"the file is not a zip file that can be read: {error}"
            ) from None
        except OSError as error:
            raise AppError(f"the zip file cannot be unpacked: {error}") from None
        inner = [one for one in whole.iterdir() if one.name not in _LEFT_OUT]
        if len(inner) == 1 and inner[0].is_dir() and (inner[0] / SPEC).is_file():
            whole = inner[0]
        if not (whole / SPEC).is_file():
            raise AppError(f"there is no {SPEC} at the top of the zip file")
        shutil.move(whole, target)


def _write(given: zipfile.ZipFile, folder: Path) -> None:
    """Write each file, and stop at the first that breaks a rule."""
    entries = given.infolist()
    if len(entries) > MAX_FILES:
        raise AppError(f"the zip file holds more than {MAX_FILES} files")
    written = 0
    for entry in entries:
        name = entry.filename
        ways = (PurePosixPath(name), PureWindowsPath(name))
        if any(way.is_absolute() or way.drive or ".." in way.parts for way in ways):
            raise AppError(f"{name!r} in the zip file lies outside of its folder")
        kind = stat.S_IFMT(entry.external_attr >> 16)
        if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise AppError(f"{name!r} in the zip file is a link, and not a file")
        if _LEFT_OUT.intersection(ways[0].parts):
            continue
        place = folder.joinpath(*ways[0].parts)
        if entry.is_dir():
            place.mkdir(parents=True, exist_ok=True)
            continue
        place.parent.mkdir(parents=True, exist_ok=True)
        with given.open(entry) as source, place.open("xb") as target:
            # Counted while it is written, because the size in the zip file may be wrong
            while chunk := source.read(_CHUNK):
                written += len(chunk)
                if written > MAX_UNPACKED:
                    limit = MAX_UNPACKED // MEGABYTE
                    raise AppError(f"the unpacked files are larger than {limit} MB")
                target.write(chunk)
