"""Helpers the docs tests share: the repository root, loading a script as a module, and
the titled code blocks of the pages."""

import importlib
import importlib.util
import os
import re
import sys
import textwrap
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from pathlib import Path
from types import ModuleType, SimpleNamespace

import scripted_model

REPO = Path(__file__).resolve().parents[2]

# The agents of the examples take their model from it. No test calls the model
os.environ["LLM_MODEL"] = "ollama:qwen3.5:4b"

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


@contextmanager
def app_folder(folder: Path) -> Iterator[None]:
    """Import from `folder` as a script in it does. Another example has files of the same
    names, so the modules are forgotten at the end."""
    names = {path.stem for path in folder.glob("*.py")}
    before = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    sys.path.insert(0, str(folder))
    try:
        yield
    finally:
        sys.path.remove(str(folder))
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(before)


@cache
def example_app(name: str) -> SimpleNamespace:
    """The modules of the folder `name` in `examples`, without its two chats. Its agents
    answer from the script of the same name, because no test calls a language model."""
    folder = REPO / "examples" / name
    names = {path.stem for path in folder.glob("*.py")} - {"web", "terminal"}
    with app_folder(folder):
        app = SimpleNamespace(**{n: importlib.import_module(n) for n in sorted(names)})
        script = Path(__file__).parent / "scripts" / f"{name}.py"
        app.scripted = load(f"script_of_{name}", script)
    app.scripted_model = scripted_model
    for agent, answers in app.scripted.SCRIPTS.items():
        getattr(app.agent, agent).model = scripted_model.scripted_model(answers)
    return app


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


def guide(name: str) -> str:
    """The path of a guide in `docs/`, whatever its group in the menu is."""
    docs = REPO / "docs"
    (page,) = (docs / "guides").glob(f"*/{name}.md")
    return page.relative_to(docs).as_posix()


def _outside_tabs(text: str) -> str:
    """The text of a page with the content of its tabs and folds at the left edge. A tab
    can hold another set of tabs."""
    while re.search(r'^(?:===|\?\?\?) .*"$', text, re.MULTILINE):
        lines, inside = [], False
        for line in text.splitlines():
            if re.match(r'(?:===|\?\?\?) .*"$', line):
                inside = True
                continue
            if line and not line.startswith("    "):
                inside = False
            lines.append(line.removeprefix("    ") if inside else line)
        text = "\n".join(lines) + "\n"
    return text


def titled_blocks() -> Iterator[tuple[Path, str, str]]:
    """Each code block with a title, as (page, title, body)."""
    for page in pages():
        for _, info, body in FENCE.findall(_outside_tabs(page.read_text())):
            if title := TITLE.search(info):
                yield page, title.group(1), body
