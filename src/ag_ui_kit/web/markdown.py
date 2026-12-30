"""Draws the Markdown of an agent, with only the HTML that Markdown itself makes.

Markdown lets HTML through. NiceGUI's own sanitizer stops scripts, but not an element that
covers the buttons of the page, a form that posts to another server, or a picture that sends
data to one. So each tag outside a short list is shown as text.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from html import escape
from html.parser import HTMLParser

from nicegui import ui
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.lexers.special import TextLexer
from pygments.util import ClassNotFound

from ag_ui_kit.client.markdown_text import FENCE, code_spans
from ag_ui_kit.web.formulas import formula_html

_TAGS = frozenset(
    [
        "a",
        "b",
        "blockquote",
        "br",
        "code",
        "dd",
        "del",
        "div",
        "dl",
        "dt",
        "em",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "hr",
        "i",
        "kbd",
        "li",
        "ol",
        "p",
        "pre",
        "s",
        "span",
        "strong",
        "sub",
        "sup",
        "table",
        "tbody",
        "td",
        "th",
        "thead",
        "tr",
        "ul",
    ]
)
# A formula has no space inside its dollar signs, so "$5 and $6" is none. After it comes no
# letter, so "$HOME/bin:$PATH" is none, apart from an ending such as in "$n$th"
_FORMULA = re.compile(
    r"(?<!\\)(?:\$\$.+?\$\$|"
    r"\$(?![\s$])(?:\\.|[^$`\\])*(?<!\s)\$(?!(?!(?:th|st|nd|rd|s)\b)\w))"
)
_ESCAPED = re.compile(r"\\\$")
_DOLLAR = "\ue000"
"""Stands for a dollar sign that begins no formula, from `prepare` to the end of `safe_html`."""
# The Markdown library takes seconds for thousands of backticks in a row, and no text needs
# that many
_LONG_TICKS = re.compile(r"`{50,}")
_LONG_SIGNS = re.compile(r"([#*_])\1{1000}")
# A line that starts more than 20 levels deep in quotes and lists, or 80 spaces to the right
# in a list
_LEVELS = re.compile(
    r"(?:[ \t]*(?:>|(?:[-*+]|\d+\.)(?=[ \t]))){21}|[ \t]{80,}(?:[-*+]|\d+\.)[ \t]"
)
# A line such as "- - -" is a rule across the page, however long it is
_RULE = re.compile(r"[ \t]*([-*])(?:[ \t]*\1)*[ \t]*")
_MOST_COLOURED = 100_000
"""How many characters of code get colours."""
_SIGNS = re.compile(r"[\\_*\[\]]")
_VOID = frozenset({"br", "hr"})
_CODE = ("code", "pre", "kbd")
_LINKS = ("https://", "http://", "mailto:")
_PICTURES = ("https://", "http://")

# What the Markdown library writes: the alignment of a column, the number a list starts
# with, and the classes of the code colouring
_ATTRIBUTES = {
    ("td", "style"): re.compile(r"text-align: ?(left|center|right);?"),
    ("th", "style"): re.compile(r"text-align: ?(left|center|right);?"),
    ("ol", "start"): re.compile(r"\d{1,9}"),
    ("span", "class"): re.compile(r"[a-z][a-z0-9]{0,2}"),
    ("div", "class"): re.compile(r"codehilite"),
}


def draw_markdown(text: str) -> ui.markdown:
    """Draw Markdown that an agent may have written at the current place of the page.

    Args:
        text: The Markdown source.

    Returns:
        The NiceGUI element. A later `set_content` is made safe in the same way.
    """
    element = ui.markdown(prepare(text), sanitize=safe_html).classes("agk-markdown")
    # With a function, NiceGUI turns its sanitizer in the browser off. Both together also
    # hold when one of them has a fault.
    element.props["sanitize"] = True
    return element


def code_html(text: str, language: str = "") -> str:
    """Write code as the HTML that Markdown makes of a code block.

    Args:
        text: The code.
        language: Its language. One that is not known gets no colours.

    Returns:
        The HTML, in which the code is text.
    """
    options = {"stripnl": False}
    try:
        # The colouring of a very long text would hold up the page
        name = language if len(text) <= _MOST_COLOURED else "text"
        lexer = get_lexer_by_name(name.strip().lower(), **options)
    except ClassNotFound:
        lexer = TextLexer(**options)
    # Some languages know a line only by its end, so the library adds the last one
    code = highlight(text, lexer, HtmlFormatter(nowrap=True)).rstrip("\n")
    block = f'<div class="codehilite"><pre><code>{code}</code></pre></div>'
    # As with Markdown, a second hand looks at what the library wrote
    return safe_html(block)


def _is_heavy(text: str) -> bool:
    """Tell whether the Markdown library would take seconds for a text, or fail on it.

    Its time grows with the square of the number of brackets, comments and backticks before
    a backslash, of pipes and `<` in a line, and of the same sign many times in a row. It
    calls itself for each level of a quote or a list.
    """
    return (
        text.count("[") > 1000
        or text.count("`\\") > 1000
        or text.count("<!--") > 200
        or _LONG_SIGNS.search(text) is not None
        or any(
            line.count("|") > 1000
            or line.count("<") > 1000
            or (_LEVELS.match(line) and not _RULE.fullmatch(line))
            for line in text.split("\n")
        )
    )


def prepare(text: str) -> str:
    """Make the Markdown of an agent ready to draw, also while it still arrives.

    Args:
        text: The Markdown source up to now.

    Returns:
        The source, in which a code block has an end and a formula such as `$a_1$` keeps
        its signs, because Markdown would read them as emphasis. A dollar sign behind a
        backslash begins no formula. A text that would block
        the page is one code block, which shows it as it is.
    """
    text = _LONG_TICKS.sub("`" * 50, text)
    # The library calls itself for each tab of a line, and would fail on many
    text = "\n".join(
        line.expandtabs(4) if line.count("\t") > 200 else line
        for line in text.split("\n")
    )
    if _is_heavy(text):
        return f"{'`' * 51}\n{text}\n{'`' * 51}"
    lines = []
    fence = ""
    for line in _join_formulas(text.split("\n")):
        found = FENCE.match(line)
        if found is not None:
            marks, rest = found.groups()
            if not fence:
                fence = marks
            elif marks.startswith(fence) and not rest.strip():
                fence = ""
        elif not fence and "$" in line:
            line = _keep_formulas(line)
        lines.append(line)
    return "\n".join([*lines, fence] if fence else lines)


def _join_formulas(lines: list[str]) -> Iterator[str]:
    """Write a formula between two lines of `$$` in one line, as Markdown would divide it."""
    fence = ""
    number = 0
    while number < len(lines):
        line = lines[number]
        number += 1
        if found := FENCE.match(line):
            ends = fence and found[1].startswith(fence) and not found[2].strip()
            fence = "" if ends else fence or found[1]
        if fence or line.strip() != "$$":
            yield line
            continue
        # A formula has no empty line, so a pair of dollar signs that nobody ends stays here
        end = number
        while end < len(lines) and lines[end].strip() not in ("", "$$"):
            end += 1
        if end == number or end == len(lines) or not lines[end].strip():
            yield line
            continue
        yield f"$${' '.join(one.strip() for one in lines[number:end])}$$"
        number = end + 1


def _keep_formulas(line: str) -> str:
    """Escape the signs of Markdown in the formulas of a line, and leave code as it is."""
    parts = []
    done = 0
    for start, end in code_spans(line):
        parts += [_with_signs(line[done:start]), line[start:end]]
        done = end
    return "".join([*parts, _with_signs(line[done:])])


def _with_signs(text: str) -> str:
    """Escape the signs of Markdown in formulas, and mark dollar signs that are only signs."""
    parts = []
    done = 0
    for found in _FORMULA.finditer(text):
        parts += [_ESCAPED.sub(_DOLLAR, text[done : found.start()]), _keep_signs(found)]
        done = found.end()
    return "".join([*parts, _ESCAPED.sub(_DOLLAR, text[done:])])


def _keep_signs(found: re.Match[str]) -> str:
    """Escape the signs of Markdown in one formula."""
    # In "a<b", Markdown would see the start of a tag
    return _SIGNS.sub(r"\\\g<0>", found.group()).replace("<", "&lt;")


def safe_html(html: str) -> str:
    """Keep the HTML that Markdown makes, and show every other tag as text.

    Args:
        html: The HTML of a Markdown text.

    Returns:
        HTML without styles, forms and pictures. A picture becomes a link to its address,
        and a formula becomes MathML.
    """
    cleaner = _Cleaner()
    cleaner.feed(html)
    cleaner.close()
    return "".join(cleaner.parts)


class _Cleaner(HTMLParser):
    """Writes the allowed tags again, and everything else as text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        # For each tag, whether the ones that are still open were kept
        self._open: dict[str, list[bool]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Keep a tag of the list with its safe attributes."""
        values = {name: (value or "").replace(_DOLLAR, "$") for name, value in attrs}
        if tag == "img":
            self._write_picture(values)
            return
        # A `div` is kept only around coloured code
        kept = tag in _TAGS and (tag != "div" or values.get("class") == "codehilite")
        if tag not in _VOID:
            self._open.setdefault(tag, []).append(kept)
        if not kept:
            self._write_text(self.get_starttag_text() or f"<{tag}>")
            return
        safe = [
            f' {name}="{escape(value)}"'
            for name, value in values.items()
            if _is_safe(tag, name, value)
        ]
        self.parts.append(f"<{tag}{''.join(safe)}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Treat `<br />` as `<br>`, because a browser ignores the slash."""
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        """Close a tag as it was opened."""
        if tag in _VOID:
            return
        still_open = self._open.get(tag)
        if still_open:
            kept = still_open.pop()
        elif tag in _TAGS:
            return
        else:
            kept = False
        if kept:
            self.parts.append(f"</{tag}>")
        else:
            self._write_text(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        """Write text with its formulas, and the content of a script or a style as text."""
        if any(any(self._open.get(tag, ())) for tag in _CODE):
            # Code that is only moved to the right keeps the backslash it was written with
            self._write_text(data.replace(_DOLLAR, r"\$"))
            return
        done = 0
        for found in _FORMULA.finditer(data):
            text = found.group()
            marks = 2 if text.startswith("$$") else 1
            formula = formula_html(text[marks:-marks].strip(), block=marks == 2)
            if formula is None:
                continue
            self._write_text(data[done : found.start()])
            self.parts.append(formula)
            done = found.end()
        self._write_text(data[done:])

    def handle_comment(self, data: str) -> None:
        """Show a comment, so that nothing in an answer is hidden from the user."""
        self._write_text(f"<!--{data}-->")

    def handle_decl(self, decl: str) -> None:
        """Show a declaration as text."""
        self._write_text(f"<!{decl}>")

    def unknown_decl(self, data: str) -> None:
        """Show a declaration as text."""
        self._write_text(f"<![{data}]>")

    def handle_pi(self, data: str) -> None:
        """Show a processing instruction as text."""
        self._write_text(f"<?{data}>")

    def _write_picture(self, values: dict[str, str]) -> None:
        """Write a link in place of a picture, which the browser would load by itself.

        A request for a picture can carry what the agent read to any server.
        """
        address = values.get("src", "").strip()
        text = escape(values.get("alt") or address or "picture")
        is_link = address.lower().startswith(_PICTURES) and not self._open.get("a")
        self.parts.append(
            f'<a href="{escape(address)}">{text}</a>' if is_link else text
        )

    def _write_text(self, text: str) -> None:
        self.parts.append(escape(text.replace(_DOLLAR, "$"), quote=False))


def _is_safe(tag: str, name: str, value: str) -> bool:
    """Tell whether an attribute of an allowed tag may stay."""
    if tag == "a":
        return name == "title" or (name == "href" and value.lower().startswith(_LINKS))
    pattern = _ATTRIBUTES.get((tag, name))
    return pattern is not None and pattern.fullmatch(value) is not None
