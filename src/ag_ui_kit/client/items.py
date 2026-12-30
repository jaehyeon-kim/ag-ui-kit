"""What a chat shows, from top to bottom: messages, reasoning, tool calls, sub-agents and more.

A `ChatSession` creates the items and changes them in place, and a channel draws them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar, Literal

from ag_ui_kit.client.usage import Usage
from ag_ui_kit.config import MAX_FILE_NAME_LENGTH
from ag_ui_kit.models import Card

__all__ = [
    "ActivityItem",
    "ApprovalItem",
    "Attachment",
    "Interaction",
    "Item",
    "MessageItem",
    "NoticeItem",
    "ReasoningItem",
    "StateItem",
    "SubagentItem",
    "ToolGroup",
    "ToolItem",
    "WaitingMessage",
]

_PICTURES = ("image/png", "image/jpeg", "image/gif", "image/webp")


@dataclass(frozen=True, kw_only=True)
class Attachment:
    """A file that the user sends with a message."""

    name: str
    """The name without a folder, or "file" when it has none."""
    media_type: str
    """The type, such as `image/png`."""
    data: bytes = field(repr=False)
    """The content. It is empty when the agent sent the message back without it."""

    def __post_init__(self) -> None:
        """Keep the part of the name that is safe to show and to save under."""
        name = re.split(r"[/\\]", self.name)[-1]
        name = "".join(sign for sign in name if sign.isprintable()).strip(" .")
        if len(name) > MAX_FILE_NAME_LENGTH:
            # The end says what kind of file it is
            half = MAX_FILE_NAME_LENGTH // 2
            name = f"{name[: half - 1]}…{name[-half:]}"
        object.__setattr__(self, "name", name or "file")

    @property
    def size(self) -> int:
        """The size in bytes."""
        return len(self.data)

    @property
    def is_picture(self) -> bool:
        """Whether every browser can show it as an image."""
        return self.media_type in _PICTURES and bool(self.data)


@dataclass(kw_only=True)
class Item:
    """One entry of a chat."""

    kind: ClassVar[str]
    """What the item is: message, reasoning, tool, subagent, state, activity, approval or
    notice."""
    id: str
    """Identifies the item in its chat."""
    name: str = ""
    """What a component registry finds the item by, such as the name of the tool."""
    card: Card | None = None
    """The card that shows the item, or None when it has none."""
    data: Any = None
    """The value behind the card, such as the parsed result of a tool."""
    subagent: str = ""
    """The id of the `SubagentItem` that it belongs to, empty for the agent itself."""
    run_id: str = ""
    """The run that brought it, as the agent and its trace name it. It is empty for what the
    user wrote, and in conversations from before version 0.5.0."""


@dataclass(kw_only=True)
class MessageItem(Item):
    """A message of the user or the agent."""

    kind = "message"
    role: str = "assistant"
    """`user` or `assistant`."""
    text: str = ""
    """The text so far, with Markdown formatting."""
    done: bool = True
    """Whether the text is complete."""
    rating: Literal["up", "down"] | None = None
    """What the user thinks of the answer."""
    comment: str = ""
    """What the user wrote about a rating of `down`."""
    time: datetime | None = None
    """When it began, or None in conversations from before version 0.5.0."""
    attachments: tuple[Attachment, ...] = ()
    """The files that the user sent with it."""
    pressed: bool = False
    """Whether the user pressed a button of an interface in place of writing. `text` is then
    what the button says, and the message cannot be changed."""
    usage: Usage | None = None
    """The tokens of the runs that led to the answer. The last message of an answer has
    them."""


@dataclass(kw_only=True)
class ReasoningItem(Item):
    """What the agent thinks before it answers."""

    kind = "reasoning"
    text: str = ""
    """The thoughts so far, with Markdown formatting. Some agents keep them to themselves,
    and the text stays empty."""
    done: bool = False
    """Whether the agent has finished to think."""
    seconds: float = 0.0
    """How long the agent thought, once it is done."""


@dataclass(kw_only=True)
class ToolItem(Item):
    """A tool call of the agent, with its result in `data`."""

    kind = "tool"
    arguments: dict[str, Any] = field(default_factory=dict)
    """The arguments, empty until the agent has sent all of them."""
    status: Literal["running", "waiting", "done", "denied", "failed"] = "running"
    """`waiting` is a call that waits for the user's approval."""
    text: str = ""
    """The result as text, or why the call failed."""

    @property
    def result(self) -> Any:
        """The parsed result, None before it arrives."""
        return self.data


@dataclass(frozen=True, kw_only=True)
class ToolGroup:
    """Two or more tool calls in a row, which a channel shows as one line that opens."""

    items: list[ToolItem]
    """The calls, from the first to the last."""

    @property
    def running(self) -> ToolItem | None:
        """The call that goes on now, the latest one when there are several."""
        return next((i for i in reversed(self.items) if i.status == "running"), None)

    @property
    def failed(self) -> int:
        """How many of the calls failed."""
        return sum(item.status == "failed" for item in self.items)


@dataclass(kw_only=True)
class SubagentItem(Item):
    """An agent that the agent gave a part of the work to. `name` is what the agent calls it.

    The items that name it in `subagent` come after it, but not always next to each other,
    because two sub-agents can work at once.
    """

    kind = "subagent"
    description: str = ""
    """What it does, in the words of the agent."""
    status: Literal["running", "waiting", "done", "failed"] = "running"
    """`waiting` is a sub-agent that waits for an answer of the user."""
    text: str = ""
    """Why it failed."""


@dataclass(kw_only=True)
class StateItem(Item):
    """A part of the shared state. `name` is its JSON pointer and `data` its value."""

    kind = "state"


@dataclass(kw_only=True)
class ActivityItem(Item):
    """Progress the agent reports. `name` is its type and `data` its content."""

    kind = "activity"
    view_state: Any = None
    """What an MCP app keeps for the next time that it is shown. The agent never gets it."""


@dataclass(kw_only=True)
class ApprovalItem(Item):
    """A question the agent waits for. `name` is the tool that needs the answer, if any."""

    kind = "approval"
    message: str = ""
    """What the agent asks."""
    arguments: dict[str, Any] = field(default_factory=dict)
    """The arguments of the tool call to approve."""
    status: Literal[
        "open", "approved", "denied", "answered", "cancelled", "expired"
    ] = "open"
    """`answered` is a form that the user has sent, or a button of the agent's card that neither
    approves nor denies."""
    controls: Card = field(default_factory=lambda: Card(widgets=[]))
    """The buttons, or the answer once it is given. `card` ends with the same widgets, so a
    channel shows `controls` only below a component it draws in place of the card."""


@dataclass(kw_only=True)
class NoticeItem(Item):
    """A line about the chat itself, such as an agent that cannot be reached."""

    kind = "notice"
    level: Literal["info", "error"] = "info"
    text: str = ""
    retry: bool = False
    """Whether `ChatSession.retry` can start the broken run again."""


@dataclass(frozen=True, kw_only=True)
class WaitingMessage:
    """A message that the user sent during a run. It goes out when the run ends."""

    id: str
    """Identifies the message until it is sent."""
    text: str
    attachments: tuple[Attachment, ...] = ()


@dataclass(frozen=True, kw_only=True)
class Interaction:
    """What the user did with a widget of a card."""

    item_id: str
    """The item whose card holds the widget."""
    widget_id: str
    """The button, select or input."""
    value: Any = None
    """The value of the button, or what was picked or typed."""
    values: dict[str, Any] = field(default_factory=dict)
    """The answer of every list and box of the same card, by id. A number is a number, and an
    empty number, date or time is None."""
