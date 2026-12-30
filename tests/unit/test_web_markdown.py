"""Tests of the HTML that the Markdown of an agent may put on the page."""

import time

import pytest
from nicegui import ui
from nicegui.elements.markdown import prepare_content
from nicegui.testing import user_simulation

from ag_ui_kit.web.markdown import draw_markdown, prepare, safe_html

# What NiceGUI draws Markdown with
EXTRAS = frozenset({("fenced-code-blocks", None), ("tables", None)})

TEXT = """# Orders

Order **1042** is *late*, see [the shop](https://a.b "Shop") and `x < y`.

3. three

| a | b |
|:-:|--:|
| 1 | 2 |

```python
def f(x): return "a"
```

> quote
"""


@pytest.mark.parametrize(
    "html",
    [
        '<div style="position:fixed;inset:0">Session expired</div>',
        '<div class="fixed inset-0">Session expired</div>',
        "<style>button{display:none!important}</style>",
        '<form action="http://other/"><input type="password"><button>Go</button></form>',
        "<script>alert(1)</script>",
        "<svg onload=alert(1)></svg>",
        '<iframe srcdoc="x"></iframe>',
        "<!-- hidden -->",
    ],
)
def test_other_tags_are_text(html: str) -> None:
    """The user reads what the agent wrote, and the browser finds no tag in it."""
    safe = safe_html(html)
    assert "<" not in safe
    assert "&lt;" in safe


@pytest.mark.parametrize(
    ("html", "safe"),
    [
        ('<p class="fixed" style="top:0" id="x" onclick="a()">x</p>', "<p>x</p>"),
        ('<span class="fixed">x</span>', "<span>x</span>"),
        ('<td style="position:fixed">x</td>', "<td>x</td>"),
        ('<a href="javascript:alert(1)">x</a>', "<a>x</a>"),
        ('<a href="data:text/html,x">x</a>', "<a>x</a>"),
        ('<a href="/logout">x</a>', "<a>x</a>"),
        ("</p>a &lt;b&gt;", "a &lt;b&gt;"),
        ('<img src="http://o/i?d=1" alt="a">', '<a href="http://o/i?d=1">a</a>'),
        ('<img src="//o/i" alt="<b>">', "&lt;b&gt;"),
        ('<img src="data:image/png;base64,eA==" alt="a">', "a"),
        (
            '<a href="https://a.b"><img src="http://o/i" alt="a"></a>',
            '<a href="https://a.b">a</a>',
        ),
    ],
)
def test_attributes_and_pictures(html: str, safe: str) -> None:
    """Only safe attributes stay, and a picture is a link that loads nothing by itself."""
    assert safe_html(html) == safe


@pytest.mark.parametrize(
    ("text", "prepared"),
    [
        ("`$a_1$` and $a_1$", r"`$a_1$` and $a\_1$"),
        ("``x ` $a_1$ y`` $b_1$", r"``x ` $a_1$ y`` $b\_1$"),
        ("` $a_1$", r"` $a\_1$"),
    ],
)
def test_code_keeps_its_dollar_signs(text: str, prepared: str) -> None:
    """Only a formula outside of code is changed."""
    assert prepare(text) == prepared


@pytest.mark.parametrize(
    "text",
    [
        "$" + "`" * 80_000,
        "$" + "".join("`" * n + "a" for n in range(400)),
        "[a](" * 20_000,
        "![" * 20_000,
        "|a" * 20_000,
        "<!--" * 20_000,
        "> " * 5_000,
        "\n".join("  " * n + "- a" for n in range(300)),
        "#" * 100_000 + " a",
        "*" * 100_000 + " a",
        "_" * 100_000 + " a",
        "<http://" * 12_000,
        "``\\" * 26_000,
        "a\t" * 20_000,
        "```\n" + "a\t" * 20_000 + "\n```",
    ],
    ids=[
        "ticks",
        "runs",
        "links",
        "pictures",
        "pipes",
        "comments",
        "quotes",
        "lists",
        "headings",
        "stars",
        "lines",
        "addresses",
        "backslashes",
        "tabs",
        "tabs-in-code",
    ],
)
def test_a_heavy_text_does_not_block_the_page(text: str) -> None:
    """The server draws in its event loop, so a slow text would stop every chat."""
    start = time.monotonic()
    html = safe_html(prepare_content(prepare(text), EXTRAS))
    assert time.monotonic() - start < 2
    assert html


def _same(html: str) -> str:
    """Write the characters that may be escaped or not in one way."""
    for old, new in (("&quot;", '"'), ("&#39;", "'"), (" />", ">")):
        html = html.replace(old, new)
    return html


async def test_markdown_keeps_its_formatting() -> None:
    """All that Markdown makes is drawn, and NiceGUI's own sanitizer stays on."""
    seen: list[str] = []

    def page() -> None:
        plain, safe = ui.markdown(TEXT), draw_markdown(TEXT)
        assert safe.props["sanitize"] is True
        seen.extend([plain.props["innerHTML"], safe.props["innerHTML"]])
        safe.set_content("<style>a{}</style>")
        seen.append(safe.props["innerHTML"])

    async with user_simulation(page) as user:
        await user.open("/")
    before, after, changed = seen
    assert _same(after) == _same(before)
    assert "text-align" in after
    assert 'class="codehilite"' in after
    assert "<style" not in changed


@pytest.mark.parametrize(
    ("text", "end"),
    [
        ("Run:\n```sh\nls", "\n```"),
        ("Run:\n```sh\nls\n```", ""),
        ("~~~~\n```\n", "\n~~~~"),
        ("`code`", ""),
    ],
)
def test_a_code_block_that_still_arrives_is_ended(text: str, end: str) -> None:
    """An open block gets its end, so that it does not change between text and code."""
    assert prepare(text) == text + end


@pytest.mark.parametrize(
    ("text", "count", "display"),
    [
        ("$a_1$ and $b_2$", 2, "inline"),
        (r"$\frac{a*b}{c*d}$", 1, "inline"),
        ("$$a_{12} * b_{12} * c$$", 1, "block"),
        ("$$\na_1\n+ b_2\n$$", 1, "block"),
        ("the $n$th and the $(n+1)$st", 2, "inline"),
        ("| a |\n| - |\n| $a_1$ |", 1, "inline"),
    ],
)
async def test_a_formula_is_drawn(text: str, count: int, display: str) -> None:
    """The signs of Markdown in it are no emphasis, and nothing is loaded for it."""
    seen: list[str] = []
    async with user_simulation(
        lambda: seen.append(draw_markdown(text).props["innerHTML"])
    ) as user:
        await user.open("/")
    assert seen[0].count(f'<math display="{display}">') == count
    assert "$" not in seen[0]
    assert "<em>" not in seen[0]


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        (r"$\let\a=b*c*d$", r"$\let\a=b*c*d$"),
        (r"$\def\a{b*c*d}$", r"$\def\a{b*c*d}$"),
        ("`$a_1$`", "<code>$a_1$</code>"),
        ("$5 and *late* and $6", "$5 and <em>late</em> and $6"),
        ("Set PATH=$HOME/bin:$PATH", "Set PATH=$HOME/bin:$PATH"),
        (r"Pay \$5 or 6\$", "Pay $5 or 6$"),
        (r"`\$a` and \$a$", r"<code>\$a</code> and $a$"),
        (
            r"[a](https://a.b/?q=\$1)",
            r'<a href="https://a.b/?q=$1">a</a>',
        ),
    ],
)
async def test_a_formula_keeps_its_signs(text: str, shown: str) -> None:
    """One that cannot be drawn is shown as it was written, and a price starts none."""
    seen: list[str] = []
    async with user_simulation(
        lambda: seen.append(draw_markdown(text).props["innerHTML"])
    ) as user:
        await user.open("/")
    assert f"<p>{shown}</p>" in seen[0]


@pytest.mark.parametrize(
    ("begin", "inner", "end"),
    [
        ("```", "``` text", "```"),
        ("```markdown", "```math", "```"),
        ("````markdown", "`````math", "````"),
        ("~~~", "~~~ text", "~~~"),
    ],
)
def test_a_code_block_that_shows_a_code_block_stays_as_it_is(
    begin: str, inner: str, end: str
) -> None:
    """A line of ticks with words behind them does not end a block."""
    text = f"{begin}\n{inner}\n$$\na\nb\n$$\n{end}\nThen:\n$$\nc\nd\n$$"
    joined = text.replace("$$\nc\nd\n$$", "$$c d$$")
    assert prepare(text) == joined
