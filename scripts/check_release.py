"""Check that a release tag, the version and the Changelog belong together.

A version on PyPI cannot be replaced, so `publish.yml` runs this before it builds anything:

    python scripts/check_release.py v0.1.0

The tag must be `v` and the version in `pyproject.toml`. Each plugin manifest must carry the
same version, or the plugin's users are not offered the update. The Changelog must have a
section for it, which is the text of the GitHub release. The Compose files of the docs must
start the image of it. The script prints every mistake and exits with 1 when there is one.
It needs only the standard library.

Usage: python scripts/check_release.py <tag>
"""

import json
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_notes import section

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = (
    "plugin/.claude-plugin/plugin.json",
    "plugin/.codex-plugin/plugin.json",
    "plugin/.antigravity-plugin/plugin.json",
)

COMPOSE = (
    "docs/snippets/run-in-docker/compose.yaml",
    "docs/snippets/gallery/compose.yaml",
)


def mistakes(tag: str, root: Path = ROOT) -> list[str]:
    """Compare a tag with the files of the repository.

    Args:
        tag (str): The tag of the release, such as `v0.1.0`.
        root (Path): The repository.

    Returns:
        list[str]: One sentence for each mistake, or an empty list.
    """
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    version = project["project"]["version"]
    found = []
    if tag != f"v{version}":
        found.append(
            f"the tag is {tag}, and pyproject.toml has the version {version}: "
            f"use the tag v{version}, or change the version"
        )
    for name in MANIFESTS:
        given = json.loads((root / name).read_text(encoding="utf-8"))["version"]
        if given != version:
            found.append(
                f"{name} has the version {given}, and pyproject.toml has {version}: "
                "run scripts/gen_skill.py"
            )
    for name in COMPOSE:
        compose = (root / name).read_text(encoding="utf-8")
        if set(re.findall(r"ag-ui-kit:(\S+)", compose)) != {version}:
            found.append(
                f"{name} does not start the image {version}: change it there and on its "
                "page"
            )
    changelog = root / "docs" / "about" / "changelog.md"
    try:
        empty = not section(version, changelog.read_text(encoding="utf-8")).strip()
    except ValueError as error:
        found.append(str(error))
    else:
        if empty:
            found.append(f"the section {version} of the Changelog is empty")
    return found


def main() -> None:
    """Check the tag given on the command line."""
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    found = mistakes(sys.argv[1])
    if found:
        sys.exit("\n".join(found))
    print(f"{sys.argv[1]} matches the version, the plugin and the Changelog")


if __name__ == "__main__":
    main()
