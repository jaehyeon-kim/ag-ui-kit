"""A page that shows parts of files ends with these files, complete and in folds."""

import re
import textwrap

import pytest
from docs_helpers import FENCE, REPO, TITLE, load, pages

DOCS = REPO / "docs"
full_files = load("full_files", REPO / "scripts" / "full_files.py")
WITH_FILES = full_files.pages()


def _text(page: str) -> str:
    return (DOCS / page).read_text(encoding="utf-8")


def test_a_page_that_shows_a_part_of_a_file_holds_the_file():
    """A page outside the list may show sections only when each runs alone."""
    # Each part of these pages is a file that runs, from its first import on
    whole = {"index.md", "components/chat.md", "ai/mcp-server.md", "ai/agent-skill.md"}
    parts = {
        page.relative_to(DOCS).as_posix()
        for page in pages()
        for _, info, _ in FENCE.findall(page.read_text(encoding="utf-8"))
        if (title := TITLE.search(info)) and ":" in title[1]
    }
    assert parts - whole - set(WITH_FILES) == set()


@pytest.mark.parametrize("page", WITH_FILES)
def test_the_folds_are_what_the_script_writes(page):
    text = _text(page)
    assert text.count(full_files.HEADING) == 1
    assert "\n## " not in text.partition(full_files.HEADING)[2]
    assert text == full_files.filled(page, text), "run scripts/full_files.py"


@pytest.mark.parametrize("page", WITH_FILES)
def test_each_fold_is_its_whole_file(page):
    """Compared without the script, so a mistake in it cannot hide a missing line."""
    above, _, section = _text(page).partition(full_files.HEADING)
    folds = re.findall(
        r'^\?\?\? example "([^"]+)"\n\n    ```\w+ title="([^"]+)"\n(.*?)^    ```$',
        section,
        re.DOTALL | re.MULTILINE,
    )
    assert len(folds) == section.count("??? example") > 0
    for name, path, body in folds:
        lines = (REPO / path).read_text(encoding="utf-8").splitlines()
        # The lines that mark a section go, and the empty lines beside them
        kept = [
            line.rstrip() for line in lines if line.strip() and "--8<-- [" not in line
        ]
        shown = [line for line in textwrap.dedent(body).splitlines() if line]
        assert shown == kept, path
        assert name == ("Full files" if len(folds) == 1 else path.rpartition("/")[2])
    titles = re.findall(r'(?m)^ *```.* ?title="([^":]+)', above)
    assert set(titles) <= {path for _, path, _ in folds}
