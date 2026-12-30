"""Tests of the code in a Markdown text: in the exported file and on the page."""

import time

import pytest

from ag_ui_kit.client.export import _without_html
from ag_ui_kit.client.markdown_text import FENCE, code_spans
from ag_ui_kit.web.markdown import prepare

TAG = "<script>x</script>"


@pytest.mark.parametrize(
    ("line", "spans"),
    [
        ("a `b` c", ["`b`"]),
        ("``a ` b`` `c`", ["``a ` b``", "`c`"]),
        ("`a", []),
        ("``a`", []),
        (r"\`a` b`", ["` b`"]),
        (r"\\`a`", ["`a`"]),
    ],
)
def test_the_code_in_a_line(line: str, spans: list[str]) -> None:
    assert [line[start:end] for start, end in code_spans(line)] == spans


def test_backticks_in_a_sentence_begin_no_block() -> None:
    line = "```code``` is a word"
    assert FENCE.match(line) is None
    assert prepare(line) == line


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("```html\n<b>x</b>\n```", "<b>x</b>"),
        ("1. Do:\n   - open\n     ```html\n     <b>x</b>\n     ```", "<b>x</b>"),
        ("- a\n    - b\n\n        ```html\n        <b>x</b>\n        ```", "<b>x</b>"),
        ("Use `<b>` here", "`<b>`"),
    ],
)
def test_the_code_in_a_file_stays(text: str, code: str) -> None:
    assert code in _without_html(text)


def test_html_outside_of_code_becomes_text() -> None:
    written = _without_html("- a\n\n<script>x</script> `<b>`")
    assert "<script>" not in written
    assert "`<b>`" in written


@pytest.mark.parametrize(
    "text",
    [
        "x" + "`" * 100_000 + "a" * 100_000,
        "".join("`" * n + "a" for n in range(1, 450)),
        "- " * 50_000,
    ],
)
def test_a_long_line_does_not_hold_up_the_export(text: str) -> None:
    start = time.perf_counter()
    _without_html(text)
    assert time.perf_counter() - start < 2


@pytest.mark.parametrize(
    "text",
    [
        "- \n  ```\n  code\n<script>x</script>\n",
        "1.\n   ```\n   code\n<script>x</script>\n",
        "+ -\n    ```\n    code\n<script>x</script>\n",
        "    code\n2. d\n   ```\n<script>x</script>",
        "- --\n    ~~~\n  <script>x</script>",
        "> - a\nb\n>   ```\n>   code\n> <script>x</script>",
    ],
)
def test_html_behind_a_list_that_is_hard_to_see_is_text(text: str) -> None:
    """A reader ends the code earlier than it looks, and would run what follows."""
    written = _without_html(text)
    assert written.startswith("```") or "<script>" not in written


@pytest.mark.parametrize(
    ("text", "written"),
    [
        ("> ```html\n> <b>\n> ```\n<i>", "> ```html\n> <b>\n> ```\n&lt;i>"),
        ("> <b>\n> > `<b>`", "> &lt;b>\n> > `<b>`"),
        ("> ```\n> <b>", "> ```\n> <b>\n> ```"),
        ("***\n<b>", "***\n&lt;b>"),
    ],
)
def test_code_in_a_quotation_stays_as_it_is(text: str, written: str) -> None:
    assert _without_html(text) == written


@pytest.mark.parametrize(
    "text",
    [
        f"```\ncode\r```\r{TAG}\n```",
        f"`a\r\rb {TAG} `",
        f"`a\n\u00a0\nx` {TAG} `y",
        f"```\na\n```\u00a0\n```\n{TAG}\n```",
        f"`a\n\x0c\nx` {TAG} `y",
        f"```\na\n```\x0b\n```\n{TAG}\n```",
        f"```\na\n```\u2028\n```\n{TAG}\n```",
    ],
)
def test_only_markdown_says_where_a_line_ends(text: str) -> None:
    """A sign that Python takes for a space or the end of a line is a letter there."""
    assert TAG not in _without_html(text)


def test_many_quotes_in_each_other() -> None:
    """The innermost ones are shown as they are written, in a block of code."""
    written = _without_html(">" * 1500 + f" {TAG}")
    assert "```" in written.split(TAG)[0]
