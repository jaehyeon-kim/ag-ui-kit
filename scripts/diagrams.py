"""Export the draw.io diagrams under docs/assets/diagrams/ to the PNGs the docs use.

Each `<name>.drawio` becomes `<name>.png` beside it. Files whose name starts with an
underscore, such as `_legend.drawio`, hold the shared shapes and are not exported.

The images are committed, so the docs build does not need the draw.io desktop app
(`drawio` on the PATH), which this script uses.

Usage: python scripts/diagrams.py [name ...]
"""

import shutil
import subprocess
import sys
from pathlib import Path

_DIAGRAMS = Path(__file__).resolve().parent.parent / "docs" / "assets" / "diagrams"
_SCALE = "1.5"
_BORDER = "10"


def main(names: list[str]) -> None:
    """
    Export the named diagrams, or every diagram when none is named.

    Args:
        names (list[str]): The diagram names without `.drawio`; empty for all of them.
    """
    if shutil.which("drawio") is None:
        sys.exit("drawio is needed to export diagrams and was not found")
    for source in sorted(_DIAGRAMS.glob("*.drawio")):
        if source.name.startswith("_") or (names and source.stem not in names):
            continue
        out = source.with_suffix(".png")
        command = ["drawio", "-x", "-f", "png", "-s", _SCALE, "-b", _BORDER]
        subprocess.run([*command, "-o", str(out), str(source)], check=True)
        print(f"{source.name} -> {out.name}")


if __name__ == "__main__":
    main(sys.argv[1:])
