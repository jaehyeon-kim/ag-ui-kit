"""Tests of `ag-ui-kit examples`, on the files of the repository in place of GitHub."""

import re
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from ag_ui_kit.cli import app, examples

ROOT = Path(__file__).resolve().parents[2]
_CLIENT = httpx.Client


def _run(*arguments: str | Path) -> Any:
    """Run `ag-ui-kit examples` as the shell would."""
    return CliRunner().invoke(app, ["examples", *map(str, arguments)])


def _serve(
    monkeypatch: pytest.MonkeyPatch, answer: Callable[[httpx.Request], httpx.Response]
) -> None:
    """Answer the downloads with a function."""
    transport = httpx.MockTransport(answer)
    monkeypatch.setattr(
        examples.httpx, "Client", lambda timeout: _CLIENT(transport=transport)
    )


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Serve the files of the repository, and keep the tag of each request."""
    asked: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        _, owner, name, ref, path = request.url.path.split("/", 4)
        assert (owner, name) == ("jaehyeon-kim", "ag-ui-kit")
        asked.append(ref)
        return httpx.Response(200, content=(ROOT / path).read_bytes())

    _serve(monkeypatch, answer)
    return asked


def _files(folder: Path) -> set[str]:
    """List the files of an example, without those of a run."""
    found = (path.relative_to(folder) for path in folder.rglob("*") if path.is_file())
    return {
        path.as_posix()
        for path in found
        if path.suffix not in {".db", ".pyc"} and not path.parts[0].startswith(".")
    }


def test_the_list_names_every_example() -> None:
    """A folder without an entry could not be downloaded."""
    folders = {
        path.parent.name.replace("_", "-") for path in ROOT.glob("examples/*/agent.py")
    }
    assert set(examples.EXAMPLES) == folders
    for shown in (_run(), _run("list")):
        assert shown.exit_code == 0
        assert {line.split()[0] for line in shown.stdout.splitlines()[:3]} == folders


@pytest.mark.parametrize("name", examples.EXAMPLES)
def test_get_downloads_a_whole_example(
    name: str, github: list[str], tmp_path: Path
) -> None:
    """Every file of the folder arrives unchanged, from the tag of the installed release."""
    done = _run("get", name, "--dest", tmp_path)
    assert done.exit_code == 0, done.output
    source = ROOT / "examples" / name.replace("-", "_")
    assert _files(tmp_path / name) == _files(source)
    for file in _files(source):
        assert (tmp_path / name / file).read_bytes() == (source / file).read_bytes()
    assert set(github) == {f"v{version('ag-ui-kit')}"}
    steps = [
        "pip install -r requirements.txt",
        "odctl up desflow-lite",
        "python load.py",
        "python agent.py",
    ]
    shown = [line.strip() for line in done.stdout.splitlines()]
    first = shown.index(steps[0])
    assert shown[first : first + len(steps)] == steps


@pytest.mark.parametrize("name", examples.EXAMPLES)
def test_an_example_imports_no_other(name: str) -> None:
    """It runs without the repository, so its `model.py` is a copy that must not differ."""
    folder = ROOT / "examples" / name.replace("-", "_")
    for path in folder.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import) examples", text, re.MULTILINE), path
    first = ROOT / "examples" / "support_desk" / "model.py"
    assert (folder / "model.py").read_bytes() == first.read_bytes()


def test_get_keeps_changed_files(github: list[str], tmp_path: Path) -> None:
    """Only --force replaces what the user may have edited."""
    file = tmp_path / "support-desk" / "agent.py"
    file.parent.mkdir()
    file.write_text("mine")
    refused = _run("get", "support-desk", "--dest", tmp_path)
    assert refused.exit_code == 2
    assert "--force" in refused.stderr
    assert file.read_text() == "mine"
    assert github == []
    done = _run("get", "support-desk", "--dest", tmp_path, "--force", "--ref", "main")
    assert done.exit_code == 0
    assert file.read_text() != "mine"
    assert set(github) == {"main"}


def test_a_failed_download_writes_nothing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The message names the file, and what to try."""

    def missing(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404 if request.url.path.endswith("web.py") else 200)

    def busy(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    def offline(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route")

    for answer, said in (
        (missing, "web.py does not exist. Try --ref main"),
        (busy, "answered with 503"),
        (offline, "cannot be reached: no route"),
    ):
        _serve(monkeypatch, answer)
        failed = _run("get", "support-desk", "--dest", tmp_path)
        assert failed.exit_code == 2
        assert said in failed.stderr
        assert list(tmp_path.iterdir()) == []
    unknown = _run("get", "shop")
    assert unknown.exit_code == 2
    assert "support-desk" in unknown.stderr
