"""Says that an answer is ready while the user looks at another window."""

from __future__ import annotations

import json
from collections.abc import Callable

from nicegui.events import GenericEventArguments

from ag_ui_kit.client import ChatSession
from ag_ui_kit.client.window import News
from ag_ui_kit.web.elements import icon_button


class Notices:
    """The mark in the title of the tab, the message of the browser, and the button for it."""

    def __init__(self, session: ChatSession, *, on_open: Callable[[str], None]) -> None:
        """Draw the button at the current place of the page.

        A browser shows messages only once the user has allowed them, and only on a page over
        https or on this computer. The button is there as long as the browser can ask.

        Args:
            session: The conversation, with its texts.
            on_open: Called with the id of a conversation whose message the user clicked.
        """
        self._labels = session.labels
        self._on_open = on_open
        self._button = icon_button("sym_r_notifications", self._labels.allow_notices)
        self._button.classes("agk-notices")
        # A browser asks the user only in answer to a click, which is over on the server
        self._button.on(
            "click", js_handler="(event) => agk.allowNotices(event.currentTarget)"
        )
        self._button.on("notice", self._open, args=["detail"])

    def offer(self) -> None:
        """Show the button, if the browser has not asked the user yet."""
        self._button.client.run_javascript(
            f"agk.offerNotices(getHtmlElement({self._button.id}))"
        )

    def tell(self, session: ChatSession, news: News) -> None:
        """Say what became of a run, unless the user has the chat in front.

        The message holds nothing of the conversation, because a locked screen may show it.

        Args:
            session: The conversation, which another one may cover on this page.
            news: What became of it.
        """
        texts = {"done": self._labels.answer_ready, "asks": self._labels.agent_asks}
        notice = json.dumps(
            {
                "title": session.title,
                "text": texts[news],
                "conversation": session.thread_id,
            }
        )
        if not self._button.is_deleted:
            self._button.client.run_javascript(
                f"agk.notice(getHtmlElement({self._button.id}), {notice})"
            )

    def _open(self, event: GenericEventArguments) -> None:
        """Show the conversation that the message was about."""
        conversation = event.args.get("detail")
        if isinstance(conversation, str):
            self._on_open(conversation)
