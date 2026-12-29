"""The written pages follow the page rules, and the generated ones match the code."""

import json
import re

import markdown
import pytest
import yaml
from docs_helpers import FENCE, REPO, TITLE, load, pages, section

from ag_ui_kit.models import WIDGETS, list_widgets

DOCS = REPO / "docs"
SITE = "https://jaehyeon.me/ag-ui-kit/"
# A run command that a test cannot make: an installation, a server or a window that stays open
_UNTITLED = ("pip install", "uv tool install", "uv run", "claude plugin", "claude mcp")


@pytest.fixture(scope="module")
def gen_pages():
    return load("gen_pages", REPO / "scripts" / "gen_pages.py")


def _headings(page):
    text = FENCE.sub("", page.read_text())
    return re.findall(r"^#{1,6} .+$", text, re.MULTILINE)


def test_code_blocks_are_copies_of_files():
    """Each block is a copy of a file or of one of its sections, which a test runs.
    Output shown as text and lines typed in a shell have no title."""
    wrong = []
    for page in [*pages(), REPO / "README.md"]:
        for language, info, body in FENCE.findall(page.read_text()):
            title = TITLE.search(info)
            if title is None:
                if language not in {"text", "bash", "console"}:
                    wrong.append(f"{page.name}: a {language} block has no title")
                continue
            path_text, _, name = title.group(1).partition(":")
            path = REPO / path_text
            if not path.is_file():
                wrong.append(f"{page.name}: {path_text} does not exist")
                continue
            expected = section(path, name) if name else path.read_text()
            if body.strip("\n") != expected.strip("\n"):
                wrong.append(f"{page.name}: {title.group(1)} differs from its file")
    assert not wrong, "\n".join(wrong)


def test_pages_keep_within_the_heading_limits():
    """At most 10 `##` headings and 15 below the title. The Changelog lists every release."""
    over = []
    for page in pages():
        if page.name == "changelog.md":
            continue
        below = [h for h in _headings(page) if not h.startswith("# ")]
        second = [h for h in below if h.startswith("## ")]
        if len(second) > 10 or len(below) > 15:
            over.append(f"{page.name}: {len(second)} of ##, {len(below)} in all")
    assert not over, over


def test_no_heading_starts_with_a_number_or_an_article():
    wrong = [
        f"{page.name}: {heading}"
        for page in [*pages(), REPO / "README.md"]
        for heading in _headings(page)
        if re.match(r"#+ +(\d|The\b)", heading) and page.name != "changelog.md"
    ]
    assert not wrong, wrong


def _nav_titles(items):
    for item in items:
        if isinstance(item, dict):
            for title, value in item.items():
                yield title
                if isinstance(value, list):
                    yield from _nav_titles(value)


def test_sidebar_titles_are_short():
    text = (REPO / "mkdocs.yml").read_text().replace("!!python/name:", "")
    titles = _nav_titles(yaml.safe_load(text)["nav"])
    assert [title for title in titles if len(title) > 24] == []


def test_cli_reference_covers_every_visible_command(gen_pages):
    reference = gen_pages.cli_reference()
    commands = gen_pages.visible_commands()
    assert {"run", "check", "validate", "widgets", "mcp"} <= set(commands)
    for name in commands:
        assert f"\n## ag-ui-kit {name}\n" in reference
        assert f"Usage: ag-ui-kit {name} " in reference
    # Help is captured as plain text, so no terminal colour codes reach the page
    assert "\x1b" not in reference


def test_widgets_page_covers_every_widget_and_field(gen_pages):
    reference = gen_pages.widgets_reference(pictures=True)
    for widget in WIDGETS:
        name = widget.model_fields["type"].default
        start = reference.index(f"\n## {widget.__name__}\n")
        part = reference[start:].split("\n## ", 2)[1]
        for field in set(widget.model_fields) - {"type"}:
            assert f"| `{field}` |" in part, f"{widget.__name__}.{field}"
        for inner in next(w for w in list_widgets() if w.name == name).parts:
            _, _, table = part.partition(f"\n**`{inner.class_name}`:** ")
            assert all(f"| `{field.name}` |" in table for field in inner.fields)
        assert f"assets/widgets/{name}-terminal.svg" in part
        assert (DOCS / "assets" / "widgets" / f"{name}-web.png").exists(), name


def test_the_catalog_is_at_the_address_that_it_names(gen_pages):
    """An agent that opens `catalogId` finds every widget of this version."""
    (written,) = gen_pages.catalog_file().items()
    path, text = written
    catalog = json.loads(text)
    assert catalog["catalogId"] == f"{SITE}latest/{path}"
    names = {widget.__name__ for widget in WIDGETS}
    assert names <= set(catalog["components"])


def test_terminal_pictures_show_the_examples(gen_pages):
    pictures = gen_pages.terminal_pictures()
    assert len(pictures) == len(WIDGETS)
    assert "1042" in pictures["table-terminal.svg"]
    assert pictures == gen_pages.terminal_pictures(), "a build changes the pictures"


def test_a_moved_page_opens_the_new_one(gen_pages):
    html = gen_pages.redirect("../approvals/")
    assert 'content="0; url=../approvals/"' in html


def test_local_addresses_become_nofollow_links():
    hook = load("local_links", REPO / "scripts" / "local_links.py")
    html = markdown.markdown("Open `http://127.0.0.1:8080` or `127.0.0.1:<port>`.")
    out = hook.link_local_addresses(html)
    assert (
        '<a href="http://127.0.0.1:8080" rel="nofollow">'
        "<code>http://127.0.0.1:8080</code></a>" in out
    )
    assert "<code>127.0.0.1:&lt;port&gt;</code>" in out
    quoted = hook.link_local_addresses('<code>http://127.0.0.1/?a="b"</code>')
    assert 'href="http://127.0.0.1/?a=&quot;b&quot;"' in quoted
