"""What a chat shows, from top to bottom: messages, reasoning, tool calls, state and more.

A `ChatSession` creates the items and changes them in place, and a channel draws them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar, Literal

from ag_ui_kit.models import Card


@dataclass(kw_only=True)
class Item:
    """One entry of a chat."""

    kind: ClassVar[str]
    """What the item is: message, reasoning, tool, state, activity, approval or notice."""
    id: str
    """Identifies the item in its chat."""
    name: str = ""
    """What a component registry finds the item by, such as the name of the tool."""
    card: Card | None = None
    """The card that shows the item, or None when it has none."""
    data: Any = None
    """The value behind the card, such as the parsed result of a tool."""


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
class StateItem(Item):
    """A part of the shared state. `name` is its JSON pointer and `data` its value."""

    kind = "state"


@dataclass(kw_only=True)
class ActivityItem(Item):
    """Progress the agent reports. `name` is its type and `data` its content."""

    kind = "activity"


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
    """`answered` is a form the user has sent."""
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
    """The values of every select and input of the same card, by id."""
