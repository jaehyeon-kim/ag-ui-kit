"""Check the built wheel and source archive before they go to PyPI.

    uv build
    python scripts/check_package.py dist

Both archives must hold the LICENSE and every file of `src/ag_ui_kit`, the styles of the
terminal and `py.typed` included, and nothing else from the package's folder. The README is
the page on PyPI, where a link relative to the repository leads nowhere, so each one must be
a full address. The script prints every mistake and exits with 1 when there is one. It
needs only the standard library.

Usage: python scripts/check_package.py <folder>
"""

import re
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_LINK = re.compile(
    r"\]\(([^)\s]+)|(?:src|href)=\"([^\"]+)\"|^ {0,3}\[[^\]]+\]:\s*<?([^\s>]+)",
    re.MULTILINE,
)
_FULL_ADDRESS = re.compile(r"[A-Za-z][A-Za-z0-9+.-]+:|#")


def sources(root: Path = ROOT) -> set[str]:
    """List the files that the package consists of.

    Args:
        root (Path): The repository.

    Returns:
        set[str]: Each path from `src/`.
    """
    folder = root / "src"
    return {
        path.relative_to(folder).as_posix()
        for path in (folder / "ag_ui_kit").rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.name != ".DS_Store"
    }


def relative_links(readme: str) -> list[str]:
    """Find the links and pictures of a README that work only in the repository.

    Args:
        readme (str): The Markdown.

    Returns:
        list[str]: Each target that is no full address and no anchor of the page.
    """
    text = re.sub(r"^```.*?^```", "", readme, flags=re.DOTALL | re.MULTILINE)
    targets = ["".join(found) for found in _LINK.findall(text)]
    return [target for target in targets if not _FULL_ADDRESS.match(target)]


def mistakes(names: set[str], prefix: str, licence: str, wanted: set[str]) -> list[str]:
    """Compare the files of an archive with those of the package.

    Args:
        names (set[str]): The files of the archive.
        prefix (str): The folder of the archive that stands for `src/`.
        licence (str): Where the archive holds the LICENSE.
        wanted (set[str]): The files of the package, from `src/`.

    Returns:
        list[str]: One sentence for each file that is missing or does not belong.
    """
    held = {
        n.removeprefix(prefix) for n in names if n.startswith(f"{prefix}ag_ui_kit/")
    }
    found = [f"{name} is missing" for name in sorted(wanted - held)]
    found += [f"{name} does not belong" for name in sorted(held - wanted)]
    if licence not in names:
        found.append(f"{licence} is missing")
    return found


def main() -> None:
    """Check the archives in the folder given on the command line."""
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    wheels, archives = list(folder.glob("*.whl")), list(folder.glob("*.tar.gz"))
    if len(wheels) != 1 or len(archives) != 1:
        sys.exit(f"{folder} must hold one wheel and one source archive, of one build")
    release = "-".join(wheels[0].name.split("-")[:2])
    if archives[0].name != f"{release}.tar.gz":
        sys.exit(f"{wheels[0].name} and {archives[0].name} are not of one build")
    wanted, found = sources(), []
    with zipfile.ZipFile(wheels[0]) as wheel:
        names = {name for name in wheel.namelist() if not name.endswith("/")}
        info = f"{release}.dist-info"
        for text in mistakes(names, "", f"{info}/licenses/LICENSE", wanted):
            found.append(f"{wheels[0].name}: {text}")
        readme = wheel.read(f"{info}/METADATA").decode()
    with tarfile.open(archives[0]) as archive:
        names = {member.name for member in archive.getmembers() if member.isfile()}
        base = archives[0].name.removesuffix(".tar.gz")
        for text in mistakes(names, f"{base}/src/", f"{base}/LICENSE", wanted):
            found.append(f"{archives[0].name}: {text}")
    found += [f"README.md: {link} is relative" for link in relative_links(readme)]
    if found:
        sys.exit("\n".join(found))
    print(
        f"{wheels[0].name} and {archives[0].name} hold {len(wanted)} files and LICENSE"
    )


if __name__ == "__main__":
    main()
