"""Draws the Markdown of an answer or a card, whose links open web and mail addresses only."""

import contextlib
import os
import re
import shutil
import subprocess
from typing import Any

from markdown_it.token import Token
from textual.app import App, ComposeResult
from textual.await_complete import AwaitComplete
from textual.content import Content
from textual.widget import Widget
from textual.widgets import Markdown
from textual.widgets._markdown import MarkdownFence, MarkdownTable
from textual.widgets.markdown import MarkdownBlock

from ag_ui_kit import models
from ag_ui_kit.client.labels import Labels
from ag_ui_kit.terminal.rows import CardTable
from ag_ui_kit.terminal.text import plain


class _MarkdownRows(MarkdownTable):
    """A table in an answer."""

    def compose(self) -> ComposeResult:
        """Draw the rows that have arrived so far."""
        yield CardTable(self._table())

    def _table(self) -> models.Table:
        heads, rows = self._get_headers_and_rows()
        return models.Table(
            columns=[head.plain for head in heads],
            rows=[[_number(cell.plain) for cell in row] for row in rows],
        )

    async def _update_from_block(self, block: MarkdownBlock) -> None:
        """Show the rows of a later version, which the stream has read further."""
        if isinstance(block, _MarkdownRows):
            self._blocks = block._blocks
            self.query_one(CardTable).show(self._table())
        else:
            await super()._update_from_block(block)


def _number(text: str) -> models.Cell:
    """The number that a text writes, so that its column is aligned to the right."""
    try:
        number = float(text) if "." in text else int(text)
    except ValueError:
        return text
    return number if str(number) == text else text


class CodeBlock(MarkdownFence, can_focus=True):
    """Code in an answer, with a key that copies it."""

    def __init__(self, markdown: Markdown, token: Token, code: str) -> None:
        """
        Draw the code in the colours of its language.

        Args:
            markdown (Markdown): The text that holds the code.
            token (Token): What the Markdown parser found.
            code (str): The code.
        """
        super().__init__(markdown, token, code)
        labels = markdown.labels if isinstance(markdown, SafeMarkdown) else Labels()
        self._copied = labels.copied
        self._bindings.bind("c", "copy_code", labels.copy_code)

    @classmethod
    def highlight(
        cls, code: str, language: str, ansi: bool = False, dark: bool = False
    ) -> Content:
        """
        Colour the code, and the lines of a `diff`, for which Textual has no colour.

        Args:
            code (str): The code.
            language (str): Its language, empty for none.
            ansi (bool): Whether the terminal shows its own colours.
            dark (bool): Whether they are those of a dark terminal.

        Returns:
            Content: The code with its colours.
        """
        content = super().highlight(code, language, ansi=ansi, dark=dark)
        if language != "diff":
            return content
        start = 0
        for line in content.plain.split("\n"):
            end = start + len(line)
            if colour := {"-": "error", "+": "success"}.get(line[:1]):
                own = {"error": "ansi_red", "success": "ansi_green"}[colour]
                content = content.stylize(
                    own if ansi else f"$text-{colour}", start, end
                )
            start = end + 1
        return content

    def action_copy_code(self) -> None:
        """Copy the code."""
        copy_text(self.app, self.code, self._copied)


def copy_text(app: App[Any], text: str, done: str) -> None:
    """
    Put a text on the clipboard of the user, and say so.

    Args:
        app (App[Any]): The app, whose terminal gets the text.
        text (str): The text.
        done (str): What to say.
    """
    # A control character in a pasted text could start a command in a shell
    text = plain(text)
    app.copy_to_clipboard(text)
    # The Terminal of macOS does not take a text from a program, but the system does
    program = shutil.which("pbcopy")
    if program and "SSH_CONNECTION" not in os.environ and not app.is_headless:
        # Without it, a shell that sets no language would damage other letters than a to z
        language = {**os.environ, "LC_ALL": "en_US.UTF-8"}
        # The chat stands still during the call
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            subprocess.run(
                [program], input=text.encode(), check=False, env=language, timeout=2
            )
    app.notify(plain(done), timeout=2, markup=False)


class SafeMarkdown(Markdown):
    """Markdown that opens web and mail addresses only, and no other link."""

    DEFAULT_CSS = """
    SafeMarkdown {
        padding: 0;
        & > MarkdownBlock.-last { margin-bottom: 0; }
        MarkdownHeader {
            content-align: left middle;
            width: 1fr;
            margin: 1 0 1 0;
            color: $foreground;
            background: transparent;
            text-style: bold;
        }
        & > MarkdownHeader:first-child { margin: 0 0 1 0; }
        MarkdownBullet { color: $text-muted; }
        MarkdownFence, MarkdownFence:light { background: $panel; color: $foreground; }
        MarkdownFence > Label { width: 1fr; padding: 0 1; }
        MarkdownFence:ansi { margin: 1 0; }
        MarkdownFence:ansi > Label { padding: 0 1; }
        CodeBlock:focus > Label { border-left: heavy $border; padding: 0 1 0 0; }
        MarkdownBlock:dark > .code_inline { background: $panel; color: $foreground; }
        MarkdownBlock:light > .code_inline { background: $panel; color: $foreground; }
        MarkdownTable, MarkdownTable:light { background: transparent; }
        MarkdownBlockQuote, MarkdownBlockQuote:light {
            border-left: heavy $border-blurred;
            background: transparent;
        }
        MarkdownBlock { link-color: $text-primary; }
    }
    """

    def __init__(self, text: str = "", labels: Labels | None = None) -> None:
        """
        Draw a text.

        Args:
            text (str): The Markdown source.
            labels (Labels | None): The texts of the interface.
        """
        super().__init__(plain(text), open_links=False)
        self.labels = labels or Labels()
        self._last: Widget | None = None

    def update(self, markdown: str) -> AwaitComplete:
        """
        Show another text.

        Args:
            markdown (str): The Markdown source.

        Returns:
            AwaitComplete: Ends when the text is on the screen.
        """
        return AwaitComplete(self._mark_last(super().update(plain(markdown))))

    def append(self, markdown: str) -> AwaitComplete:
        """
        Add to the text.

        Args:
            markdown (str): The next part of the Markdown source.

        Returns:
            AwaitComplete: Ends when the text is on the screen.
        """
        return AwaitComplete(self._mark_last(super().append(plain(markdown))))

    async def _mark_last(self, change: AwaitComplete) -> None:
        """Give the last part a class. With `:last-child`, each new part styles all again."""
        await change
        last = self.children[-1] if self.children else None
        if last is not self._last:
            if self._last is not None:
                self._last.remove_class("-last")
            if last is not None:
                last.add_class("-last")
            self._last = last

    def get_block_class(self, block_name: str) -> type[MarkdownBlock]:
        """
        Draw a table as in a card, let code be copied, and draw the rest as Textual does.

        Args:
            block_name (str): The kind of the part, as the Markdown parser names it.

        Returns:
            type[MarkdownBlock]: The widget for the part.
        """
        if block_name == "table_open":
            return _MarkdownRows
        if block_name in ("fence", "code_block"):
            return CodeBlock
        return super().get_block_class(block_name)

    def on_markdown_link_clicked(self, event: Markdown.LinkClicked) -> None:
        """
        Open the link that the user clicked, unless it could start something else.

        Args:
            event (Markdown.LinkClicked): The click, with the address.
        """
        event.stop()
        if event.href.lower().startswith(("https://", "http://", "mailto:")):
            self.app.open_url(event.href)


def code_block(text: str, language: str, labels: Labels) -> SafeMarkdown:
    """
    Draw code as an answer does, with a key that copies it.

    Args:
        text (str): The code.
        language (str): Its language, empty for none.
        labels (Labels): The texts of the interface.

    Returns:
        SafeMarkdown: The code in the colours of its language.
    """
    # Longer than any run of backticks in the code, so that the code cannot end it
    longest = max((len(run) for run in re.findall("`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    name = "".join(re.findall(r"[\w+#.-]", language))
    return SafeMarkdown(f"{fence}{name}\n{text}\n{fence}", labels)
