"""The public API is pinned by tests/unit/public_api.txt, which scripts/public_api.py writes."""

import ast
import difflib
import importlib.util
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src" / "ag_ui_kit"
_spec = importlib.util.spec_from_file_location(
    "public_api", ROOT / "scripts" / "public_api.py"
)
assert _spec is not None and _spec.loader is not None
public_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(public_api)

# The packages whose import name is not the name on PyPI
_IMPORT_NAMES = {"ag-ui-protocol": "ag_ui", "pyyaml": "yaml"}


def test_public_api_matches_the_snapshot() -> None:
    """A release cannot change the API without a decision."""
    expected = public_api.SNAPSHOT.read_text(encoding="utf-8")
    difference = "\n".join(
        difflib.unified_diff(
            expected.splitlines(), public_api.snapshot().splitlines(), lineterm="", n=0
        )
    )
    assert difference == "", (
        f"\n{difference}\nIf the change is intended, run `uv run --all-extras python "
        "scripts/public_api.py` and name it in the Changelog."
    )


def test_every_dependency_is_imported() -> None:
    """A package that nothing imports is not a dependency."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    extras = project["optional-dependencies"]
    declared = [
        *project["dependencies"],
        *(d for each in extras.values() for d in each),
    ]
    imported: set[str] = set()
    for file in SOURCE.rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
    for requirement in declared:
        found = re.match(r"[A-Za-z0-9-]+", requirement)
        assert found is not None
        name = found[0]
        if name != "ag-ui-kit":
            assert _IMPORT_NAMES.get(name, name.replace("-", "_")) in imported, name


def test_only_a_command_ends_the_process() -> None:
    """A library that ends the process cannot be called from a test or a notebook."""
    ending = []
    for file in SOURCE.rglob("*.py"):
        text = file.read_text(encoding="utf-8")
        if re.search(r"\bsys\.exit\b|\bos\._exit\b|\bSystemExit\b", text):
            ending.append(file.name)
        if "typer.Exit" in text and "cli" not in file.parts:
            ending.append(file.name)
    assert ending == []
