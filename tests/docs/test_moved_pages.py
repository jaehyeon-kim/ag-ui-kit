"""Every address of an earlier release leads to the page that took its place."""

import json
import posixpath
import re

import markdown
import pytest
from docs_helpers import REPO, load, pages

DOCS = REPO / "docs"
# The script imports it by its name
widget_pages = load("widget_pages", REPO / "scripts" / "widget_pages.py")
moved_pages = load("moved_pages", REPO / "scripts" / "moved_pages.py")


@pytest.fixture(scope="module")
def site() -> dict[str, str]:
    """The Markdown of each page of the site, by its address."""
    written = {p.relative_to(DOCS).as_posix(): p.read_text("utf-8") for p in pages()}
    written |= widget_pages.pages()
    written |= load("gen_pages", REPO / "scripts" / "gen_pages.py").command_pages()
    return {
        path.removesuffix("index.md").removesuffix(".md").rstrip("/"): text
        for path, text in written.items()
    }


def _ids(text: str) -> set[str]:
    """What an address of a page can name after its `#`."""
    extensions = ["toc", "attr_list", "tables", "pymdownx.superfences"]
    html = markdown.markdown(text, extensions=extensions)
    entries = re.findall(r"^::: (\S+)$", text, re.MULTILINE)
    return {*re.findall(r' id="([^"]+)"', html), *entries}


def _opened(page: str, heading: str) -> tuple[str, str]:
    """The page and the heading that a browser opens for a former address."""
    html = moved_pages.redirect(page, moved_pages.moves()[page])
    (moved,) = re.findall(r"var moved = (\{.*?\}); var", html)
    (target,) = re.findall(r'<a href="([^"]+)">', html)
    others = json.loads(moved)
    way = others.get(heading, f"{target}#{heading}")
    path, _, name = way.partition("#")
    return posixpath.normpath(posixpath.join(page, path)).removeprefix("."), name


def test_each_address_of_the_release_0_5_0_opens(site):
    """The file holds each page and heading that the site of 0.5.0 had. The title of a page
    that has another name now is not in it, because the address opens the top of the page."""
    addresses = json.loads(
        (REPO / "tests" / "docs" / "addresses-0.5.0.json").read_text("utf-8")
    )
    moves = moved_pages.moves()
    ids = {}
    lost = []
    for page, headings in addresses.items():
        for heading in ["", *headings]:
            new, name = _opened(page, heading) if page in moves else (page, heading)
            if new not in site:
                lost.append(f"{page}#{heading}: no page {new}")
                continue
            if new not in ids:
                ids[new] = _ids(site[new])
            if name and name not in ids[new]:
                lost.append(f"{page}#{heading}: no heading {new}#{name}")
    assert lost == []


def test_a_former_address_leads_straight_to_a_page(site):
    moves = moved_pages.moves()
    for old, new in moves.items():
        assert old not in site, old
        assert new in site, f"{old} opens {new}"
    for old, headings in moved_pages.MOVED_HEADINGS.items():
        assert old in moves
        for name, to in headings.items():
            page, _, heading = to.partition("#")
            assert page in site, f"{old}#{name}"
            assert not heading or heading in _ids(site[page]), f"{old}#{name}"


def test_a_moved_page_keeps_the_heading_of_the_address():
    """A browser runs the script, and one without scripts opens the page itself."""
    html = moved_pages.redirect("getting-started", "get-started/first-chat")
    assert '"../get-started/first-chat/" + location.hash' in html
    assert '"install": "../get-started/installation/#install"' in html
    assert 'content="0; url=../get-started/first-chat/"' in html
    api = moved_pages.redirect("api", "reference/api")
    assert '"../reference/api/client/#ag_ui_kit.ChatSession"' in api


def test_each_moved_page_is_written():
    written = moved_pages.pages()
    assert set(written) == {f"{old}/index.html" for old in moved_pages.moves()}
