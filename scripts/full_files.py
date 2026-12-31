"""Writes the section Full Files at the end of each page that shows parts of files.

    uv run python scripts/full_files.py

A page shows the sections of a file that it explains. Full Files is its last section and
holds each of these files complete, in a fold, with the files that they import or read. The
page of an example holds every file of the example. The script finds the files from the
titles of the code blocks above, so nobody copies one by hand. Text between the heading and
the first fold is written by hand and stays.

`tests/docs/test_full_files.py` fails when a page is not what this script writes.
"""

import re
from collections.abc import Iterator
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"
HEADING = "\n## Full Files\n"

EXAMPLES = {
    "examples/support-desk.md": "support_desk",
    "examples/warehouse-operations.md": "warehouse_operations",
    "examples/delivery-dispatch.md": "delivery_dispatch",
}
"""The folder in `examples/` of each page that explains an example."""

LANGUAGES = {
    ".css": "css",
    ".html": "html",
    ".json": "json",
    ".py": "python",
    ".sse": "text",
    ".svg": "xml",
    ".txt": "text",
    ".yaml": "yaml",
}
"""The language of a block by the ending of its file. A file with another ending, such as a
picture, has no fold."""

_TITLE = re.compile(r'(?m)^ *```.*title="([^":]+)')
_MARK = re.compile(r"(?m)(?P<before>(?:^\n)*)(?:^.*--8<-- \[.*\n)+(?P<after>(?:^\n)*)")
_IMPORT = re.compile(r"(?m)^\s*(?:from|import) (\w+)")
_NAME = re.compile(r"[\"'/]([\w-]+\.\w+)[\"'?]")


def pages() -> list[str]:
    """
    Name the pages that have to hold their files.

    Home shows one function, and Chat and the pages of AI Assistants show short files that
    each run alone, so they have no such section.

    Returns:
        list[str]: The paths in `docs/`.
    """
    guides = [
        path.relative_to(DOCS).as_posix()
        for path in sorted((DOCS / "guides").rglob("*.md"))
        if path.name != "index.md"
    ]
    others = [
        "get-started/first-chat.md",
        "how-it-works.md",
        "configuration/theme-and-icons.md",
        "server/docker.md",
        "server/gallery.md",
    ]
    return [*others, *guides, *EXAMPLES]


def _read_by(path: Path) -> Iterator[Path]:
    """Find the files beside `path` that it imports or names."""
    text = path.read_text(encoding="utf-8")
    names = [f"{name}.py" for name in _IMPORT.findall(text)] + _NAME.findall(text)
    for name in dict.fromkeys(names):
        beside = path.parent / name
        if beside != path and beside.is_file() and beside.suffix in LANGUAGES:
            yield beside


def files_of(page: str, text: str) -> list[Path]:
    """
    Find the files that a page has to hold.

    Args:
        page (str): The path of the page in `docs/`.
        text (str): The page above the section Full Files.

    Returns:
        list[Path]: Each file once, in the order in which the page shows them.
    """
    found: list[Path] = []

    def add(path: Path) -> None:
        if path not in found:
            found.append(path)
            for other in _read_by(path):
                add(other)

    for title in _TITLE.findall(text):
        add(REPO / title)
    if page in EXAMPLES:
        for path in sorted((REPO / "examples" / EXAMPLES[page]).iterdir()):
            if path.suffix in LANGUAGES:
                add(path)
    return found


def _fold(name: str, path: Path) -> str:
    """Write one file in a fold, without the lines that mark its sections."""
    title = path.relative_to(REPO).as_posix()
    # A mark between two groups of empty lines leaves the longer group
    text = _MARK.sub(
        lambda mark: max(mark["before"], mark["after"], key=len),
        path.read_text(encoding="utf-8"),
    )
    body = [f"    {line}".rstrip() for line in text.strip("\n").splitlines()]
    language = LANGUAGES.get(path.suffix, "text")
    lines = [f'??? example "{name}"', "", f'    ```{language} title="{title}"']
    return "\n".join([*lines, *body, "    ```"]) + "\n"


def filled(page: str, text: str) -> str:
    """
    Write the section Full Files of a page again.

    Args:
        page (str): The path of the page in `docs/`.
        text (str): The Markdown of the page.

    Returns:
        str: The Markdown with the section as its end.
    """
    above, _, section = text.partition(HEADING)
    if not section:
        above = above.rstrip("\n") + "\n\n---\n"
    words = section.partition("??? example")[0].strip()
    files = files_of(page, above)
    one = len(files) == 1
    folds = [_fold("Full files" if one else path.name, path) for path in files]
    return "\n".join([above + HEADING, *([f"{words}\n"] if words else []), *folds])


def main() -> None:
    """Write the section on every page, and name the pages that changed."""
    for page in pages():
        path = DOCS / page
        old = path.read_text(encoding="utf-8")
        new = filled(page, old)
        if new != old:
            path.write_text(new, encoding="utf-8", newline="\n")
            print(f"Wrote Full Files of docs/{page}")


if __name__ == "__main__":
    main()
