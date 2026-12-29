"""`publish.yml` stops before the upload when an archive lacks a file."""

import subprocess
import sys
import tarfile
import zipfile

import pytest
from docs_helpers import REPO, load

check_package = load("check_package", REPO / "scripts" / "check_package.py")


def _build(folder, names, readme="[Docs](https://example.com)"):
    """Write archives with these files of the package, and the LICENSE."""
    with zipfile.ZipFile(folder / "ag_ui_kit-0.1.0-py3-none-any.whl", "w") as wheel:
        for name in names:
            wheel.writestr(name, "")
        wheel.writestr("ag_ui_kit-0.1.0.dist-info/licenses/LICENSE", "MIT")
        wheel.writestr("ag_ui_kit-0.1.0.dist-info/METADATA", f"Name: x\n\n{readme}")
    empty = folder / "empty"
    empty.write_text("")
    with tarfile.open(folder / "ag_ui_kit-0.1.0.tar.gz", "w:gz") as archive:
        for name in [*(f"src/{name}" for name in names), "LICENSE"]:
            archive.add(empty, f"ag_ui_kit-0.1.0/{name}")


def _run(folder):
    command = [sys.executable, "scripts/check_package.py", str(folder)]
    return subprocess.run(
        command, check=False, cwd=REPO, capture_output=True, text=True
    )


def test_whole_archives(tmp_path):
    """The data files are among the files that the archives must hold."""
    wanted = check_package.sources()
    assert {"ag_ui_kit/py.typed", "ag_ui_kit/terminal/chat.tcss"} <= wanted
    _build(tmp_path, wanted)
    done = _run(tmp_path)
    assert (done.returncode, done.stderr) == (0, "")


def test_a_missing_and_a_foreign_file(tmp_path):
    """Both archives name both files."""
    wanted = check_package.sources() - {"ag_ui_kit/terminal/chat.tcss"}
    _build(tmp_path, wanted | {"ag_ui_kit/notes.txt"})
    done = _run(tmp_path)
    assert done.returncode == 1
    assert done.stderr.count("ag_ui_kit/terminal/chat.tcss is missing") == 2
    assert done.stderr.count("ag_ui_kit/notes.txt does not belong") == 2


def test_a_folder_with_an_old_build(tmp_path):
    """The upload takes every file of the folder, so an old one must not be there."""
    _build(tmp_path, check_package.sources())
    (tmp_path / "ag_ui_kit-0.0.9.tar.gz").write_text("")
    done = _run(tmp_path)
    assert done.returncode == 1
    assert "must hold one wheel and one source archive" in done.stderr


def test_archives_of_two_builds(tmp_path):
    """A wheel must not go to PyPI with the source of another version."""
    _build(tmp_path, check_package.sources())
    (tmp_path / "ag_ui_kit-0.1.0.tar.gz").rename(tmp_path / "ag_ui_kit-0.2.0.tar.gz")
    done = _run(tmp_path)
    assert done.returncode == 1
    assert "are not of one build" in done.stderr


@pytest.mark.parametrize(
    ("text", "links"),
    [
        ("[License](LICENSE) and ![x](docs/x.png)", ["LICENSE", "docs/x.png"]),
        ('<img src="docs/x.png"> [here](#install)', ["docs/x.png"]),
        ("```md\n[in code](a.md)\n```\n[Docs](https://example.com)", []),
        ("[Write](mailto:a@example.com)", []),
        ("[Guide][g]\n\n[g]: docs/a.md\n[h]: <https://x.org>", ["docs/a.md"]),
    ],
)
def test_relative_links(text, links):
    """PyPI shows the README without the repository around it."""
    assert check_package.relative_links(text) == links


def test_the_readme_has_only_full_addresses():
    """The mistake is found before the build."""
    assert check_package.relative_links((REPO / "README.md").read_text()) == []
