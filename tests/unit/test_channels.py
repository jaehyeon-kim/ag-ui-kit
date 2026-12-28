"""Tests of the delivery engine with channels that can do less and less."""

from typing import Any

from ag_ui_kit import Card, Channel, ChannelCapabilities, ChatSession, ScriptedAgent
from ag_ui_kit.channels import Delivery, Interaction
from ag_ui_kit.client.items import Item, MessageItem, ReasoningItem, ToolItem
from ag_ui_kit.client.scripted import call_tool, say


class _Recorder(Channel):
    """Writes down what it is told to show."""

    def __init__(self, **capabilities: Any) -> None:
        self.capabilities = ChannelCapabilities(**capabilities)
        self.seen: list[str] = []

    async def start(self) -> None:
        self.seen.append("start")

    async def stop(self) -> None:
        self.seen.append("stop")

    def render(self, card: Card) -> str:
        return card.model_dump_json()

    async def post(self, item: Item) -> str:
        self.seen.append(f"post {_text(item)}")
        return item.id

    async def update(self, ref: str, item: Item) -> None:
        assert ref == item.id
        self.seen.append(f"update {_text(item)}")

    async def stream(
        self, ref: str, item: MessageItem | ReasoningItem, delta: str
    ) -> None:
        assert ref == item.id
        self.seen.append(f"stream {delta}")

    async def delete(self, ref: str) -> None:
        self.seen.append("delete")

    def decode_interaction(self, payload: Any) -> Interaction:
        return Interaction(item_id="", widget_id="")


def _text(item: Item) -> str:
    """Return a short form of an item."""
    if isinstance(item, ToolItem):
        return f"{item.name} {item.status}"
    return item.text if isinstance(item, MessageItem) else item.kind


async def _play(**capabilities: Any) -> list[str]:
    """Send one message, answered with a tool call and a text, and return what was shown."""
    session = ChatSession(ScriptedAgent([[call_tool("t", result=1), say("One two")]]))
    channel = _Recorder(**capabilities)
    delivery = Delivery(session, channel)
    await delivery.start()
    await session.send("Hi")
    await delivery.stop()
    return channel.seen


async def test_a_live_channel_gets_every_change() -> None:
    """Items appear at once and are changed in place."""
    assert await _play() == [
        "start",
        "post Hi",
        "post t running",
        "update t running",
        "update t done",
        "post One",
        "stream  two",
        "update One two",
        "stop",
    ]


async def test_a_channel_without_streaming_edits() -> None:
    """The text is completed by one edit."""
    seen = await _play(streams=False)
    assert "stream  two" not in seen
    assert seen[-2] == "update One two"


async def test_a_channel_without_edits_posts_once() -> None:
    """Each item is posted when it is complete."""
    assert await _play(streams=False, edits=False) == [
        "start",
        "post Hi",
        "post t done",
        "post One two",
        "stop",
    ]


async def test_a_new_channel_shows_what_was_said_before() -> None:
    """A second channel on the same session starts with its items."""
    session = ChatSession(ScriptedAgent([say("Hello")]))
    await session.send("Hi")
    channel = _Recorder()
    await Delivery(session, channel).start()
    assert channel.seen == ["start", "post Hi", "post Hello"]
