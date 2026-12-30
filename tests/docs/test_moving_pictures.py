"""The moving pictures of the docs, which scripts/moving_pictures.py records."""

import re

import pytest
from docs_helpers import REPO

DOCS = REPO / "docs"
MOVING = DOCS / "assets" / "moving"
# The pages that show each subject, in the web channel and in the terminal
SUBJECTS = {
    "getting-started": ["getting-started.md"],
    "streaming": ["guides/web-channel.md", "guides/terminal-channel.md"],
    "tool-card": ["guides/cards-and-widgets.md"],
    "approval": ["guides/approvals.md"],
    "approval-card": ["guides/approvals.md"],
    "catalog-functions": ["guides/catalog-functions.md"],
    "front-end-tool": ["guides/front-end-tools.md"],
    "card-form": ["guides/cards-and-widgets.md"],
    "shared-state": ["guides/shared-state.md"],
    "shared-state-steps": ["guides/shared-state.md"],
    "conversations": ["guides/conversations.md"],
    "several-agents": ["guides/several-agents.md"],
    "attachments": ["guides/attachments.md"],
    "agent-interfaces": ["guides/agent-interfaces.md"],
    "agent-pages": ["guides/agent-pages.md"],
    "background": ["guides/conversations.md"],
    "inspector": ["guides/inspector.md"],
    "settings": ["guides/web-channel.md"],
    "usage": ["guides/web-channel.md"],
    "support-desk": ["index.md", "../README.md", "examples/support-desk.md"],
    "delivery-dispatch": ["examples/delivery-dispatch.md"],
    "warehouse-operations": ["examples/warehouse-operations.md"],
}
PAGES = {
    f"{subject}-{channel}": pages
    for subject, pages in SUBJECTS.items()
    for channel in ("web", "terminal")
} | {
    "agent-interfaces-web": ["guides/agent-interfaces.md", "../README.md"],
    "agent-pages-packing-web": ["guides/agent-pages.md"],
    "support-desk-refund-web": ["examples/support-desk.md"],
    "support-desk-swap-web": ["examples/support-desk.md"],
    "delivery-dispatch-media-web": ["examples/delivery-dispatch.md"],
    "messages-web": ["guides/web-channel.md"],
    "messages-terminal": ["guides/terminal-channel.md"],
    "commands-web": ["guides/web-channel.md"],
    "voice-web": ["guides/web-channel.md"],
    "ratings-web": ["guides/web-channel.md"],
    "ratings-terminal": ["guides/terminal-channel.md"],
    "settings-terminal": ["guides/web-channel.md", "guides/terminal-channel.md"],
    "earlier-terminal": ["guides/terminal-channel.md"],
    "commands-terminal": ["guides/terminal-channel.md"],
}


def test_every_picture_is_on_a_page():
    assert {path.stem for path in MOVING.glob("*.gif")} == set(PAGES)
    assert {path.stem for path in MOVING.glob("*.png")} == set(PAGES)


@pytest.mark.parametrize("name", PAGES)
def test_a_picture_is_small_and_described(name):
    assert (MOVING / f"{name}.gif").stat().st_size <= 300_000
    for page in PAGES[name]:
        text = (DOCS / page).read_text()
        alt = re.search(rf"!\[([^\]]+)\]\([^)]*assets/moving/{name}\.gif\)", text)
        assert alt, f"{page} does not show {name}.gif"
        assert len(alt[1].split()) > 8, f"{page} does not say what happens in {name}"


def test_an_example_shows_its_picture_before_the_text_of_the_conversation():
    for path in (DOCS / "examples").glob("*-*.md"):
        text = path.read_text()
        picture, code = text.index("assets/moving/"), text.index("```")
        assert picture < code, path.name
        # The conversation is the last output, below the commands that start the example
        assert text.index("## Runnable Example") < text.index("```text\n┃ "), path.name


def test_each_example_shows_both_channels():
    shown = {page for pages in SUBJECTS.values() for page in pages}
    examples = {f"examples/{path.name}" for path in (DOCS / "examples").glob("*-*.md")}
    assert examples and examples <= shown


def test_every_image_is_on_a_page():
    pages = [REPO / "README.md", *DOCS.rglob("*.md")]
    text = "".join(page.read_text(encoding="utf-8") for page in pages)
    images = [path.name for path in (DOCS / "assets" / "images").glob("*.png")]
    assert images
    assert [name for name in images if f"assets/images/{name}" not in text] == []
