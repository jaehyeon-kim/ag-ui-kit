"""The moving pictures of the docs, which scripts/moving_pictures.py records."""

import re

import pytest
from docs_helpers import REPO

DOCS = REPO / "docs"
MOVING = DOCS / "assets" / "moving"
PAGES = {
    "getting-started-web": ["getting-started.md"],
    "streaming-web": ["guides/web-channel.md"],
    "tool-card-web": ["guides/cards-and-widgets.md"],
    "approval-web": ["guides/approvals.md"],
    "conversations-web": ["guides/conversations.md"],
    "messages-web": ["guides/web-channel.md"],
    "front-end-tool-web": ["guides/front-end-tools.md"],
    "shared-state-web": ["guides/shared-state.md"],
    "shop-assistant-web": ["index.md", "../README.md", "examples/shop-assistant.md"],
    "shop-operations-web": ["examples/shop-operations.md"],
    "simulation-agent-web": ["examples/simulation-agent.md"],
    "local-services-agent-web": ["examples/local-services-agent.md"],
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
