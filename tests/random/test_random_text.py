"""Random text in the places where an agent or a user can put any text."""

import asyncio
import json
import re
import tempfile
import time
from html.parser import HTMLParser
from pathlib import Path

import markdown2  # type: ignore[import-untyped]
from hypothesis import example, given, settings
from hypothesis import strategies as st
from markdown_it import MarkdownIt
from markdown_it.token import Token

from ag_ui_kit import ChatSession, ConversationStore, ScriptedAgent
from ag_ui_kit.client.export import _without_html
from ag_ui_kit.client.items import MessageItem
from ag_ui_kit.client.patterns import PatternError, matches
from ag_ui_kit.client.scripted import call_tool, say
from ag_ui_kit.web.markdown import _TAGS, prepare, safe_html

# Any character, also half of an emoji, which JSON and SQLite do not take
any_text = st.text(st.characters(codec=None), min_size=1, max_size=30)
# The signs that mean something in Markdown and HTML, in every order
SIGNS = (
    *("```", "```html", "~~~", "`", "``", "- ", "* ", "1. ", "> ", "# ", "|", "---"),
    *("    ", "  ", " ", "\t", "\n", "\n\n", "\\", "*", "_", "$", "$$", "[a](", ")"),
    *("<b>x</b>", "<b>", "<div>", "<script>", "<img src=x onerror=a>", "<!--", "&lt;"),
    *("javascript:a", "http://a", '"', "word"),
)
markdown = st.lists(st.sampled_from(SIGNS), max_size=16).map("".join)


def _tokens(tokens: list[Token]) -> list[Token]:
    """Return the tokens of a text with those inside others."""
    return [t for token in tokens for t in (token, *_tokens(token.children or []))]


@given(text=markdown)
def test_the_exported_file_holds_no_html(text: str) -> None:
    tokens = _tokens(MarkdownIt("commonmark").parse(_without_html(text)))
    assert [t.content for t in tokens if t.type.startswith("html_")] == []


class _Page(HTMLParser):
    """Collects what a browser would run or load."""

    def __init__(self) -> None:
        """Start with nothing found."""
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Look at a tag and its attributes."""
        if tag not in _TAGS:
            self.found.append(tag)
        for name, value in attrs:
            is_link = str(value).lower().startswith(("http:", "https:", "mailto:"))
            if (
                name.startswith("on")
                or name == "src"
                or (name == "href" and not is_link)
            ):
                self.found.append(f"{name}={value}")


def _drawn(text: str) -> str:
    """Return the HTML of an answer, as NiceGUI makes it."""
    extras = ["fenced-code-blocks", "tables"]
    return str(safe_html(markdown2.markdown(prepare(text), extras=extras)))


@given(text=markdown.filter(lambda text: "$" not in text))
def test_the_page_runs_nothing_of_an_answer(text: str) -> None:
    page = _Page()
    page.feed(_drawn(text))
    page.close()
    assert page.found == []


@settings(max_examples=300)  # each one draws 20,000 characters
@example(unit="- * ")
@given(unit=st.lists(st.sampled_from(SIGNS), min_size=1, max_size=3).map("".join))
def test_a_long_answer_does_not_hold_up_the_server(unit: str) -> None:
    text = (unit * 20_000)[:20_000] + "x"
    start = time.perf_counter()
    _without_html(text)
    _drawn(text)
    # Far more than it needs, because a computer of the CI can be busy
    assert time.perf_counter() - start < 10


async def _talk(question: str, answer: str) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = ConversationStore(Path(folder) / "chats.db")
        agent = ScriptedAgent(
            [[call_tool("look", {"q": answer}, result=answer), say(answer)]]
        )
        session = ChatSession(agent, conversations=store, state={"note": question})
        await session.send(question)
        kept = ChatSession(ScriptedAgent([]), conversations=store)
        await kept.open(session.thread_id)
        texts = [i.text for i in session.items if isinstance(i, MessageItem)]
        assert [i.text for i in kept.items if isinstance(i, MessageItem)] == texts
        json.loads((await kept.export(kept.thread_id, "json")).text)
        await kept.export(kept.thread_id, "markdown")


@example(question="Hello", answer="\ud83d")
@given(question=any_text.filter(lambda text: bool(text.strip())), answer=any_text)
def test_any_text_can_be_sent_kept_and_exported(question: str, answer: str) -> None:
    asyncio.run(_talk(question, answer))


ATOMS = ("a", "b", ".", "[ab]", "[^a]", r"\w", r"\d", r"\s", "(a|b)", "(?:ab)", "(a|)")
patterns = st.lists(
    st.tuples(
        st.sampled_from(ATOMS), st.sampled_from(("", "*", "+", "?", "{2}", "{1,2}"))
    ).map("".join),
    min_size=1,
    max_size=5,
).map("".join)


@given(pattern=patterns, value=st.text("ab c1-\n", max_size=8))
def test_a_pattern_finds_what_python_finds(pattern: str, value: str) -> None:
    try:
        found = matches(pattern, value)
    except PatternError:
        return  # refused, which is no wrong answer
    assert found == bool(re.search(pattern, value, re.ASCII))
