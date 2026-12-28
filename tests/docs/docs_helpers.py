"""Helpers the docs tests share: the repository root, loading a script as a module, and
the titled code blocks of the pages."""

import importlib.util
import re
import sys
import textwrap
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

REPO = Path(__file__).resolve().parents[2]

FENCE = re.compile(r"^```(\w+)([^\n]*)\n(.*?)^```", re.DOTALL | re.MULTILINE)
TITLE = re.compile(r'title="([^"]+)"')


def load(name: str, path: Path) -> ModuleType:
    """Import the script at `path` as a module named `name`."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    # inspect finds a class only in a module that is registered
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def section(path: Path, name: str) -> str:
    """The lines between `--8<-- [start:name]` and `[end:name]` in `path`."""
    lines: list[str] = []
    inside = False
    for line in path.read_text().splitlines():
        if f"--8<-- [start:{name}]" in line:
            inside = True
        elif f"--8<-- [end:{name}]" in line:
            return textwrap.dedent("\n".join(lines)).strip("\n")
        elif inside and "--8<-- [" not in line:
            lines.append(line)
    raise AssertionError(f"no section {name} in {path.relative_to(REPO)}")


def pages() -> list[Path]:
    """The Markdown pages that are kept in the repository."""
    docs = REPO / "docs"
    return [p for p in sorted(docs.rglob("*.md")) if "snippets" not in p.parts]


def _outside_tabs(text: str) -> str:
    """The text of a page with the content of its tabs at the left edge."""
    lines, inside = [], False
    for line in text.splitlines():
        if line.startswith('=== "'):
            inside = True
        elif line and not line.startswith("    "):
            inside = False
        lines.append(line.removeprefix("    ") if inside else line)
    return "\n".join(lines) + "\n"


def titled_blocks() -> Iterator[tuple[Path, str, str]]:
    """Each code block with a title, as (page, title, body)."""
    for page in pages():
        for _, info, body in FENCE.findall(_outside_tabs(page.read_text())):
            if title := TITLE.search(info):
                yield page, title.group(1), body
