"""The files for contributors and assistants name only files that exist.

`README.md`, `CLAUDE.md`, `CONTRIBUTING.md` and `ARCHITECTURE.md` name files in backticks, often as a bare
name inside a folder's row of the code map. A file moved or renamed without these docs
leaves the name stale, so every name that looks like a path must be the end of a
path in the repository.
"""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_DOCS = ["README.md", "CLAUDE.md", "CONTRIBUTING.md", "ARCHITECTURE.md"]
# Names of files a reader or a command creates, not files in the repository.
_NOT_FILES = {"llms.txt"}
_SUFFIXES = (
    ".py",
    ".md",
    ".yml",
    ".yaml",
    ".json",
    ".txt",
    ".toml",
    ".sh",
    ".drawio",
    ".csv",
)


def _repository_paths() -> set[str]:
    # A new file counts before its first commit, and a file that git ignores never does
    listing = ["ls-files", "--cached", "--others", "--exclude-standard"]
    listed = subprocess.run(
        ["git", "-C", str(ROOT), *listing], capture_output=True, text=True, check=True
    )
    paths = set()
    for line in listed.stdout.splitlines():
        # Git lists a moved file until the move is staged
        if not (ROOT / line).exists():
            continue
        parts = line.split("/")
        for start in range(len(parts)):
            for end in range(start + 1, len(parts) + 1):
                paths.add("/".join(parts[start:end]))
    return paths


def _named_paths(text: str) -> set[str]:
    names = set()
    for name in re.findall(r"`([^`\s]+)`", text):
        if (
            re.search(r"[<>*{}$~:=()]|^-|^\.|^http|^ghcr\.io/|^/", name)
            or name in _NOT_FILES
        ):
            continue
        if "/" in name or name.endswith(_SUFFIXES):
            names.add(name.rstrip("/"))
    return names


def test_named_paths_exist():
    paths = _repository_paths()
    missing = [
        f"{doc}: {name}"
        for doc in _DOCS
        for name in sorted(_named_paths((ROOT / doc).read_text()))
        if name not in paths
    ]
    assert missing == []
