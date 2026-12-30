"""Shows the output of a terminal chat as a terminal shows it, in a frame.

A page needs no mark for it: a `text` fence with the sign `┃`, which the chat draws before a
message of the user and beside a card, becomes a frame. The message of the user has a colour
of its own. Two buttons show the text in the frame, or as a plain block to copy. They are
radio buttons that `docs/stylesheets/terminal-view.css` reads, so they need no script.
"""

import hashlib
import html
import re

SIGN = "┃"
"""The line that the chat draws before a message of the user and beside a card."""

_FENCE = re.compile(
    r"^(?P<indent> *)```text *\n(?P<body>(?:(?!^ *```).*\n)*?)(?P=indent)``` *$",
    re.MULTILINE,
)


def with_terminals(text: str) -> str:
    """
    Mark each fence that holds a terminal chat.

    Args:
        text (str): The Markdown of a page.

    Returns:
        str: The Markdown, with `terminal` as the language of these fences.
    """

    def marked(fence: re.Match[str]) -> str:
        if SIGN not in fence["body"]:
            return fence[0]
        return fence[0].replace("```text", "```terminal", 1)

    return _FENCE.sub(marked, text)


def on_page_markdown(markdown, **kwargs):
    """
    Mark the terminal chats of a page before MkDocs builds it.

    Args:
        markdown (str): The page's text.
        kwargs (Any): What else MkDocs gives, unused.

    Returns:
        str: The text with the marks.
    """
    return with_terminals(markdown)


def _line(line: str) -> str:
    """Write a line of the frame, in which the user's message and the edge of a card have
    a class each."""
    if line.startswith(SIGN):
        return f'<span class="agk-terminal__user">{html.escape(line)}</span>'
    start, sign, rest = line.partition(SIGN)
    if sign and not start.strip():
        edge = f'{start}<span class="agk-terminal__edge">{SIGN}</span>'
        return edge + html.escape(rest)
    return html.escape(line)


def view(source, language, css_class, options, md, **kwargs):
    """
    Write the frame of one fence, as pymdownx.superfences calls it.

    Args:
        source (str): The text of the fence.
        language (str): The language, which is `terminal`.
        css_class (str): The class of the fence, unused.
        options (dict[str, str]): The options of the fence, unused.
        md (Markdown): The converter, unused.
        kwargs (Any): What else superfences gives, unused.

    Returns:
        str: The HTML.
    """
    name = "terminal-" + hashlib.sha256(source.encode()).hexdigest()[:8]
    choices = "".join(
        f'<input type="radio" name="{name}" id="{name}-{part}"{checked}>'
        f'<label for="{name}-{part}">{part.capitalize()}</label>'
        for part, checked in (("preview", " checked"), ("text", ""))
    )
    # A line break in the frame, and none after the last line, which would add an empty one
    screen = "\n".join(_line(line) for line in source.splitlines())
    return (
        '<div class="agk-terminal"><div class="agk-terminal__bar">'
        f"<span>Terminal</span>{choices}</div>"
        f'<pre class="agk-terminal__screen">{screen}</pre>'
        '<div class="agk-terminal__text" data-search-exclude>'
        f"<pre><code>{html.escape(source)}\n</code></pre></div></div>"
    )


def on_config(config):
    """
    Add the fence `terminal` to those that the pages can use.

    Args:
        config (MkDocsConfig): The site configuration.

    Returns:
        MkDocsConfig: The configuration with the fence.
    """
    options = config.mdx_configs.setdefault("pymdownx.superfences", {})
    fence = {"name": "terminal", "class": "agk-terminal", "format": view}
    options["custom_fences"] = [*options.get("custom_fences", []), fence]
    return config


def preprocess(soup, output):
    """
    Leave only the plain text of a frame in the files for AI assistants.

    Args:
        soup (BeautifulSoup): The page, which mkdocs-llmstxt turns into Markdown.
        output (str): The path of the result, unused.
    """
    for part in soup.select(".agk-terminal__bar, .agk-terminal__screen"):
        part.decompose()
