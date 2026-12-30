"""Asks an agent one question and collects its answer, for a script."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Literal

from pydantic import BaseModel

from ag_ui_kit.client.agent import Agent
from ag_ui_kit.client.items import (
    ApprovalItem,
    Item,
    MessageItem,
    NoticeItem,
    ReasoningItem,
    ToolItem,
)
from ag_ui_kit.client.session import ChatSession, Status


class AskedApproval(BaseModel):
    """A question of the agent, which nobody has answered."""

    tool: str
    """The tool that waits, empty for a question that is not about one."""
    message: str
    arguments: dict[str, Any]


class CalledTool(BaseModel):
    """A tool that the agent called."""

    name: str
    status: Literal["running", "waiting", "done", "denied", "failed"]
    arguments: dict[str, Any]
    result: Any = None
    """What the tool returned, or why it failed."""


class Tokens(BaseModel):
    """The tokens that the answer took. A count is None when the agent did not report it."""

    input: int | None
    output: int | None
    total: int | None
    is_complete: bool
    """Whether the agent reported each run. Otherwise the counts are the least it can be."""


class Answer(BaseModel):
    """What the agent did with one question."""

    status: Literal["done", "waiting", "failed"]
    """`waiting` is an agent that asks for an approval or for more details."""
    answer: str
    """The text of the answer in Markdown, as far as it came."""
    error: str | None
    """Why the run failed."""
    approvals: list[AskedApproval]
    tools: list[CalledTool]
    usage: Tokens


class _Printer:
    """Passes the text of the answer on, piece by piece."""

    def __init__(self, take: Callable[[str], None]) -> None:
        self._take = take
        self._given: dict[str, str] = {}
        self._last = ""

    def follow(self, item: Item) -> None:
        """Pass on what an answer has more than before."""
        if not isinstance(item, MessageItem) or not _is_answer(item):
            return
        before = self._given.get(item.id, "")
        # A text that the agent has replaced comes whole, because what is printed stays
        new = item.text.removeprefix(before) if before else item.text
        if not new or (before and item.text == before):
            return
        if self._last and (self._last != item.id or not item.text.startswith(before)):
            self._take("\n\n")
        self._take(new)
        self._given[item.id], self._last = item.text, item.id

    async def item_added(self, item: Item) -> None:
        self.follow(item)

    async def item_changed(self, item: Item) -> None:
        self.follow(item)

    async def text_added(self, item: MessageItem | ReasoningItem, delta: str) -> None:
        self.follow(item)

    async def item_removed(self, item: Item) -> None:
        return

    async def status_changed(self, status: Status, suggestions: list[str]) -> None:
        return


async def ask(
    agent: str | Agent,
    question: str,
    *,
    headers: Mapping[str, str] | None = None,
    on_text: Callable[[str], None] | None = None,
) -> Answer:
    """Send one message to an agent, and wait until its run ends.

    A question of the agent, such as whether a tool may run, stays without an answer.

    Args:
        agent: The address of the agent, or an agent such as `ScriptedAgent`.
        question: The message.
        headers: Headers for the requests to an address.
        on_text: Takes each piece of the answer as it arrives.

    Returns:
        The answer, and what the agent did for it.
    """
    session = ChatSession(agent, headers=headers)
    if on_text is not None:
        session.add_listener(_Printer(on_text))
    try:
        await session.send(question)
        return _read(session)
    finally:
        await session.close()


def _read(session: ChatSession) -> Answer:
    """Collect what the chat holds after the run."""
    items = session.items
    waits = session.status == "waiting"
    notices = [item.text for item in items if isinstance(item, NoticeItem)]
    has_ended = waits or session._ended_well
    usage = session.usage
    return Answer(
        status="waiting" if waits else "done" if has_ended else "failed",
        answer="\n\n".join(
            item.text
            for item in items
            if isinstance(item, MessageItem) and _is_answer(item) and item.text
        ),
        error=None if has_ended else (notices or ["the run ended early"])[-1],
        approvals=[
            AskedApproval(tool=i.name, message=i.message, arguments=i.arguments)
            for i in items
            if isinstance(i, ApprovalItem) and i.status == "open"
        ],
        tools=[
            CalledTool(
                name=i.name,
                status=i.status,
                arguments=i.arguments,
                result=i.text if i.status in ("failed", "denied") else i.data,
            )
            for i in items
            if isinstance(i, ToolItem)
        ],
        usage=Tokens(
            input=usage.input_tokens,
            output=usage.output_tokens,
            total=usage.total_tokens,
            is_complete=usage.is_complete,
        ),
    )


def _is_answer(item: MessageItem) -> bool:
    """Tell the words of the agent itself from those of the user and of a sub-agent."""
    return item.role != "user" and not item.subagent
