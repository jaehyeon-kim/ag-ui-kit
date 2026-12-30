"""Says that an answer is ready while the user looks at another window."""

from collections.abc import Callable

from ag_ui_kit.terminal.text import plain

_KEEP_TITLE = "\x1b[22;2t"
_BRING_TITLE_BACK = "\x1b[23;2t"
"""The two commands of xterm that keep the title of the window, and bring it back."""


class Notices:
    """The bell of the terminal, and a sign in the title of its window.

    The title of the window is the one of the chat while it runs, because no terminal says
    what the title was before.
    """

    def __init__(self, write: Callable[[str], None]) -> None:
        """
        Prepare the notices. `start` gives the window its title.

        Args:
            write (Callable[[str], None]): Writes to the terminal past the screen.
        """
        self._write = write
        self._title = ""
        self._is_marked = False
        self._is_started = False

    def start(self, title: str) -> None:
        """
        Keep the title of the window, and show the one of the chat.

        Args:
            title (str): The title of the chat.
        """
        self._is_started = True
        self._write(_KEEP_TITLE)
        self.rename(title)

    def rename(self, title: str) -> None:
        """
        Show another title, with the sign that it has.

        Args:
            title (str): The title of the chat.
        """
        title = " ".join(plain(title).split())
        if self._is_started and title != self._title:
            self._title = title
            self._show()

    def tell(self) -> None:
        """Ring the bell, and mark the title."""
        self._is_marked = True
        self._write("\a")
        self._show()

    def seen(self) -> None:
        """Take the sign away, because the user is back."""
        if self._is_marked:
            self._is_marked = False
            self._show()

    def end(self) -> None:
        """Give the window the title that it had before the chat."""
        if self._is_started:
            self._is_started = False
            self._write(_BRING_TITLE_BACK)

    def _show(self) -> None:
        sign = "● " if self._is_marked else ""
        self._write(f"\x1b]2;{sign}{self._title}\a")
