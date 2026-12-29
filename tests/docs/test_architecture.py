"""The text diagrams of `ARCHITECTURE.md` match the import contract and the modules.

The Modules diagram lists the layers of the contract in `pyproject.toml`, from the top
down, one on each row. Each line marked `✗` under it is an ignored import of the contract.
The Inside Client diagram names every module of `client`.
"""

import re
import tomllib

from docs_helpers import REPO


def _contract():
    data = tomllib.loads((REPO / "pyproject.toml").read_text())
    return data["tool"]["importlinter"]["contracts"][0]


def _diagram(heading):
    """The lines of the first code block after a heading of `ARCHITECTURE.md`."""
    text = (REPO / "ARCHITECTURE.md").read_text()
    section = text.split(f"\n## {heading}\n", 1)[1]
    return section.split("```\n", 1)[1].split("\n```", 1)[0].splitlines()


def _short(name):
    return name.strip().removeprefix("ag_ui_kit.")


def test_the_modules_diagram_draws_the_layers_of_the_contract():
    """Each layer is one row, in the contract's order."""
    lines = _diagram("Modules")
    drawing = lines[: lines.index("")]
    drawn = [names for line in drawing if (names := re.findall(r"[a-z_]+", line))]
    assert drawn == [
        [_short(name) for name in layer.split("|")] for layer in _contract()["layers"]
    ]


def test_each_crossing_line_is_an_ignored_import_of_the_contract():
    """An exception in the contract is drawn, and no other one is."""
    crossings = re.findall(r"✗ (\S+) ──► (\S+)", "\n".join(_diagram("Modules")))
    assert crossings == [
        tuple(_short(name) for name in entry.split("->"))
        for entry in _contract()["ignored_imports"]
    ]


def test_the_client_diagram_names_every_module():
    """A new module of the client gets its line."""
    folder = REPO / "src" / "ag_ui_kit" / "client"
    modules = {path.stem for path in folder.glob("*.py")} - {"__init__"}
    first = {line.split()[0] for line in _diagram("Inside Client") if line.strip()}
    assert modules <= first
