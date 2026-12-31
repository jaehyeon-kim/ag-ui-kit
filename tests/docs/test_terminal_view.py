"""A terminal chat on a page has a frame, and its text stays plain."""

import re

import markdown
from bs4 import BeautifulSoup  # type: ignore[import-not-found]
from docs_helpers import FENCE, REPO, load, pages

hook = load("terminal_view", REPO / "scripts" / "terminal_view.py")
CHAT = """```text
┃ Which orders are <late>?

  ┃ Order 1041
  Orders **1041** and 1042.
```"""


def _html(text: str) -> BeautifulSoup:
    fence = {"name": "terminal", "class": "agk-terminal", "format": hook.view}
    options = {"pymdownx.superfences": {"custom_fences": [fence]}}
    extensions = ["pymdownx.superfences"]
    written = markdown.markdown(
        hook.with_terminals(text), extensions=extensions, extension_configs=options
    )
    return BeautifulSoup(written, "html.parser")


def test_each_terminal_chat_of_the_pages_has_a_frame():
    frames = 0
    for page in pages():
        text = page.read_text(encoding="utf-8")
        chats = [
            body
            for language, _, body in FENCE.findall(text)
            if language == "text" and hook.SIGN in body
        ]
        marked = hook.with_terminals(text)
        assert marked.count("```terminal\n") == len(chats), page
        shown = _html("\n\n".join(f"```text\n{body}```" for body in chats))
        assert [one.text for one in shown.select(".agk-terminal__text code")] == chats
        # Two frames of one page that share a name would share their buttons
        ids = [one["id"] for one in shown.select("input")]
        assert len(ids) == len(set(ids)) == 2 * len(chats)
        frames += len(chats)
    assert frames >= 14


def test_a_frame_has_two_buttons_and_the_question_in_a_colour():
    shown = _html(CHAT)
    buttons = shown.select("input[type=radio]")
    assert [label.text for label in shown.select("label")] == ["Preview", "Text"]
    assert [label["for"] for label in shown.select("label")] == [
        b["id"] for b in buttons
    ]
    assert [button.has_attr("checked") for button in buttons] == [True, False]
    assert len({button["name"] for button in buttons}) == 1
    (question,) = shown.select(".agk-terminal__user")
    assert question.text == "┃ Which orders are <late>?"
    assert len(shown.select(".agk-terminal__edge")) == 1
    screen = shown.select_one(".agk-terminal__screen").text
    assert screen == shown.select_one(".agk-terminal__text code").text.rstrip("\n")


def test_another_block_stays_as_it_is():
    for text in ("```text\nplain\n```", '```python title="a.py"\nx = "┃"\n```'):
        assert hook.with_terminals(text) == text
    two = f"```text\nplain\n```\n\n{CHAT}"
    assert hook.with_terminals(two).count("```terminal") == 1


def test_the_files_for_ai_assistants_keep_the_text_once():
    shown = _html(CHAT)
    hook.preprocess(shown, "llms-full.txt")
    assert shown.text.count("Which orders are <late>?") == 1
    assert "Preview" not in shown.text


def test_the_site_uses_the_hook_and_its_style():
    config = (REPO / "mkdocs.yml").read_text(encoding="utf-8")
    assert "scripts/terminal_view.py" in config
    assert "stylesheets/terminal-view.css" in config
    style = (REPO / "docs/stylesheets/terminal-view.css").read_text(encoding="utf-8")
    used = set(re.findall(r"agk-terminal__\w+", str(_html(CHAT))))
    assert used == set(re.findall(r"agk-terminal__\w+", style))
