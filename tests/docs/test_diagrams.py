"""Every diagram source has its exported image, and every image is on a page.

The sources are draw.io files under docs/assets/diagrams/, exported by
scripts/diagrams.py to a PNG beside them. Files whose name starts with an underscore
hold the shared shapes and are not exported.
"""

from docs_helpers import REPO

DOCS = REPO / "docs"
DIAGRAMS = DOCS / "assets" / "diagrams"


def test_every_diagram_has_its_image():
    missing = [
        source.name
        for source in sorted(DIAGRAMS.glob("*.drawio"))
        if not source.name.startswith("_") and not source.with_suffix(".png").exists()
    ]
    assert not missing, f"Run scripts/diagrams.py to export: {missing}"


def test_every_image_is_used_on_a_page():
    pages = "\n".join(p.read_text() for p in DOCS.rglob("*.md"))
    unused = [
        image.name
        for folder in ("images", "diagrams")
        for image in sorted((DOCS / "assets" / folder).glob("*"))
        if image.suffix in {".png", ".svg", ".gif"}
        and f"{folder}/{image.name}" not in pages
    ]
    assert not unused, f"No page uses these images: {unused}"
