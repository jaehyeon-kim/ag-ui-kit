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
    "front-end-tool": ["guides/front-end-tools.md"],
    "shared-state": ["guides/shared-state.md"],
    "conversations": ["guides/conversations.md"],
    "several-agents": ["guides/several-agents.md"],
    "attachments": ["guides/attachments.md"],
    "shop-assistant": ["index.md", "../README.md", "examples/shop-assistant.md"],
    "shop-operations": ["examples/shop-operations.md"],
    "simulation-agent": ["examples/simulation-agent.md"],
    "local-services-agent": ["examples/local-services-agent.md"],
}
PAGES = {
    f"{subject}-{channel}": pages
    for subject, pages in SUBJECTS.items()
    for channel in ("web", "terminal")
} | {
    "messages-web": ["guides/web-channel.md"],
    "messages-terminal": ["guides/terminal-channel.md"],
    "commands-web": ["guides/web-channel.md"],
    "agent-interfaces-web": ["guides/agent-interfaces.md"],
    "agent-pages-web": ["guides/agent-pages.md"],
    "voice-web": ["guides/web-channel.md"],
    "inspector-web": ["guides/inspector.md"],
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


def test_each_example_shows_both_channels():
    shown = {page for pages in SUBJECTS.values() for page in pages}
    examples = {f"examples/{path.name}" for path in (DOCS / "examples").glob("*-*.md")}
    assert examples and examples <= shown
