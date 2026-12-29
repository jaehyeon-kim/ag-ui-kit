"""Tests of the files of a message: the limits, the way to the agent and back, and the store."""

import base64
import json
import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from ag_ui.core import (
    AgentCapabilities,
    MessagesSnapshotEvent,
    RunFinishedEvent,
    RunStartedEvent,
    UserMessage,
)

from ag_ui_kit import (
    Attachment,
    AttachmentError,
    Attachments,
    ChatSession,
    ConversationStore,
    HttpAgent,
    Labels,
    ScriptedAgent,
)
from ag_ui_kit.client import sse
from ag_ui_kit.client.attachments import files_in, size_text, to_part, type_of
from ag_ui_kit.client.items import MessageItem
from ag_ui_kit.client.scripted import call_frontend_tool, fail, say

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 20
PICTURE = Attachment(name="parcel.png", media_type="image/png", data=PNG)
NOTES = Attachment(name="notes.txt", media_type="text/plain", data=b"Fragile")


def _session(agent: Any = None, **options: Any) -> ChatSession:
    """Return a chat that takes files."""
    options.setdefault("attachments", Attachments())
    return ChatSession(agent or ScriptedAgent([say("Yes.")], repeat=True), **options)


def _asked(session: ChatSession) -> list[MessageItem]:
    """List the messages of the user on the screen."""
    found = [item for item in session.items if isinstance(item, MessageItem)]
    return [item for item in found if item.role == "user"]


async def test_files_go_to_the_agent_as_parts() -> None:
    """An image is an image part, and a text is a document, each with its name."""
    agent = ScriptedAgent([say("Yes.")])
    session = _session(agent)
    await session.send("What is this?", [PICTURE, NOTES])
    content: Any = agent.inputs[0].messages[0].content
    text, image, document = content
    assert (text.type, text.text) == ("text", "What is this?")
    assert (image.type, image.metadata) == ("image", {"filename": "parcel.png"})
    assert image.source.mime_type == "image/png"
    assert base64.b64decode(image.source.value) == PNG
    assert (document.type, document.source.mime_type) == ("document", "text/plain")
    assert _asked(session)[0].attachments == (PICTURE, NOTES)


async def test_a_message_can_be_a_file_alone() -> None:
    """It has no empty text, which some models refuse."""
    agent = ScriptedAgent([say("Yes.")])
    session = _session(agent)
    await session.send("  ", [PICTURE])
    content: Any = agent.inputs[0].messages[0].content
    assert [part.type for part in content] == ["image"]


@pytest.mark.parametrize(
    ("name", "media_type", "data", "reason"),
    [
        ("all.zip", "application/zip", b"PK", "all.zip is not a type"),
        ("page.svg", "image/svg+xml", b"<svg/>", "page.svg is not a type"),
        ("empty.txt", "text/plain", b"", "empty.txt is empty"),
        ("big.txt", "text/plain", b"x" * 101, "big.txt is larger than 100 B"),
        ("fake.png", "image/png", b"<script>", "fake.png is damaged"),
        ("fake.pdf", "application/pdf", b"MZ", "fake.pdf is damaged"),
        ("fake.txt", "text/plain", b"a\0b", "fake.txt is damaged"),
        ("run.exe", "", b"MZ", "run.exe is not a type"),
    ],
)
async def test_a_refused_file_says_why(
    name: str, media_type: str, data: bytes, reason: str
) -> None:
    """The core refuses it on every way into the chat."""
    session = _session(attachments=Attachments(max_size=100))
    with pytest.raises(AttachmentError, match=reason):
        session.attach(name, data, media_type)
    file = Attachment(name=name, media_type=type_of(name, media_type), data=data)
    for send in (session.send, session.send_later, session.enter):
        with pytest.raises(AttachmentError, match=reason):
            await send("Look", [file])
    assert (session.items, session.waiting, session.status) == ([], [], "idle")


async def test_a_message_has_a_limit_on_its_files() -> None:
    """The limit counts all files of the message."""
    session = _session(attachments=Attachments(max_count=2))
    with pytest.raises(AttachmentError, match="up to 2 files"):
        session.attach("a.txt", b"a", count=3)
    with pytest.raises(AttachmentError, match="up to 2 files"):
        await session.send("Look", [NOTES] * 3)


async def test_a_chat_without_the_option_takes_no_files() -> None:
    """Nothing is sent unless the application asked for it."""
    session = _session(attachments=None)
    assert not session.takes_files
    with pytest.raises(AttachmentError, match="takes no files"):
        await session.send("Look", [NOTES])
    with pytest.raises(AttachmentError, match="takes no files"):
        await session.attach_path(__file__)


@pytest.mark.parametrize(
    ("inputs", "takes", "image", "pdf"),
    [
        ({"image": False, "pdf": False, "file": False}, False, "no files", "no files"),
        ({"image": True, "pdf": False}, True, "", "such as a.pdf"),
        ({}, True, "", ""),
    ],
)
async def test_the_agent_says_what_it_takes(
    inputs: dict[str, bool], takes: bool, image: str, pdf: str
) -> None:
    """Only a clear no refuses a file. An agent that says nothing may take it."""
    says = AgentCapabilities.model_validate({"multimodal": {"input": inputs}})
    session = _session(ScriptedAgent([say("Yes.")], capabilities=says))
    await session.start()
    assert session.takes_files is takes
    for name, size, expected in (("a.png", 5, image), ("a.pdf", 5, pdf)):
        reason = session.file_refusal(name, None, size)
        assert expected in reason and bool(expected) == bool(reason)


async def test_a_refusal_is_known_with_the_first_message() -> None:
    """Without `start`, the capabilities are asked for before the file is checked."""
    inputs = {"multimodal": {"input": {"image": False}}}
    says = AgentCapabilities.model_validate(inputs)
    session = _session(ScriptedAgent([say("Yes.")], capabilities=says))
    with pytest.raises(AttachmentError, match=r"such as parcel\.png"):
        await session.send("Look", [PICTURE])


@pytest.mark.parametrize(
    ("given", "shown"),
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\ann\\photo.png", "photo.png"),
        ("\u202egnp.exe\n", "gnp.exe"),
        ("..", "file"),
        ("", "file"),
    ],
)
def test_the_name_of_a_file_is_safe(given: str, shown: str) -> None:
    """No folder and no sign that changes how the name reads."""
    assert Attachment(name=given, media_type="text/plain", data=b"").name == shown


def test_a_long_name_keeps_its_ending() -> None:
    """The ending says what the file is."""
    name = Attachment(name="x" * 500 + ".pdf", media_type="text/plain", data=b"").name
    assert len(name) == 120 and name.endswith("x.pdf") and "…" in name


@pytest.mark.parametrize(
    "limits",
    [{"types": []}, {"types": "image/*"}, {"types": [".png"]}, {"max_size": 0}],
)
def test_wrong_limits_are_refused(limits: Any) -> None:
    """The mistake shows at the start and not with the first file."""
    with pytest.raises(ValueError, match="type|max_size"):
        Attachments(**limits)


async def test_a_file_of_this_computer(tmp_path: Path) -> None:
    """Its type comes from its ending. A folder, a pipe and a large file are not read."""
    session = _session(attachments=Attachments(max_size=100))
    (tmp_path / "parcel.png").write_bytes(PNG)
    assert await session.attach_path(tmp_path / "parcel.png") == PICTURE
    (tmp_path / "big.txt").write_bytes(b"x" * 101)
    with pytest.raises(AttachmentError, match="larger than 100 B"):
        await session.attach_path(tmp_path / "big.txt")
    if hasattr(os, "mkfifo"):  # Windows has none
        os.mkfifo(tmp_path / "pipe.txt")
    for name in ("", "missing.txt", "pipe.txt", "\0"):
        with pytest.raises(AttachmentError, match="cannot be read"):
            await session.attach_path(f"{tmp_path}/{name}")


async def test_a_waiting_message_keeps_its_files() -> None:
    """It comes back with them after a broken run."""
    session = _session(ScriptedAgent([[say("One"), fail("down")]]))

    class Listener:
        def __getattr__(self, name: str) -> Any:
            async def hear(*_: Any) -> None:
                if name == "item_added" and len(session.items) == 2:
                    await session.send_later("Two", [PICTURE])
                    await session.send_later("", [NOTES])

            return hear

    session.add_listener(Listener())
    await session.send("One")
    message = session.take_waiting()
    assert (message.text, message.attachments) == ("Two", (PICTURE, NOTES))


async def test_a_changed_message_keeps_its_files() -> None:
    """The user changes the text alone."""
    agent = ScriptedAgent([say("Yes.")], repeat=True)
    session = _session(agent)
    await session.send("One", [PICTURE])
    await session.edit(_asked(session)[0].id, "Two")
    content: Any = agent.inputs[1].messages[0].content
    assert [p.type for p in content] == ["text", "image"]
    (item,) = _asked(session)
    assert (item.text, item.attachments) == ("Two", (PICTURE,))


async def test_files_are_kept_with_the_conversation(tmp_path: Path) -> None:
    """They come back once, and the first one names a conversation without a text."""
    store = ConversationStore(tmp_path / "chats.db")
    session = _session(conversations=store, user="ann")
    await session.send("", [PICTURE])
    (kept,) = await session.list_conversations()
    assert kept.title == "parcel.png"
    again = _session(conversations=store, user="ann")
    await again.open(kept.id)
    assert _asked(again)[0].attachments == (PICTURE,)
    found = store.load("ann", kept.id)
    assert found is not None
    assert found[1].count(base64.b64encode(PNG).decode()) == 1


async def test_a_file_that_the_agent_sends_back_is_untrusted() -> None:
    """A wrong name, an address and broken content are shown as a name at most."""
    address = {"type": "url", "value": "https://evil.test/x.png"}
    broken = {"type": "data", "value": "%%%", "mimeType": "image/png"}
    markup = {"type": "data", "value": "PHN2Zz4=", "mimeType": "image/png"}
    content = [
        {"type": "image", "source": address},
        {"type": "image", "source": broken, "metadata": {"filename": ["no"]}},
        {"type": "image", "source": markup, "metadata": {"filename": "../a\u202e.png"}},
    ]
    message = UserMessage.model_validate(
        {"id": "1", "role": "user", "content": content}
    )
    files = files_in(message.content)
    assert [(f.name, f.data, f.is_picture) for f in files] == [
        ("file", b"", False),
        ("file", b"", False),
        ("a.png", b"", False),
    ]


def _agent(app: Any) -> HttpAgent:
    """Return an agent that a function plays."""
    return HttpAgent("http://agent/", transport=httpx.MockTransport(app))


async def test_an_agent_may_send_the_files_back(monkeypatch: Any) -> None:
    """Its snapshot of the messages can be larger than the limit on an event."""
    monkeypatch.setattr(sse, "MAX_EVENT_SIZE", 2000)
    extra = [0]

    def app(request: httpx.Request) -> httpx.Response:
        sent = request.read().decode()
        body = json.loads(sent)
        events = [
            RunStartedEvent(thread_id=body["threadId"], run_id=body["runId"]),
            MessagesSnapshotEvent.model_validate(
                {"type": "MESSAGES_SNAPSHOT", "messages": body["messages"]}
            ),
            RunFinishedEvent(thread_id=body["threadId"], run_id=body["runId"]),
        ]
        lines = [e.model_dump_json(by_alias=True, exclude_none=True) for e in events]
        text = "".join(f"data: {line}\n\n" for line in lines)
        text = text.replace(
            '"MESSAGES_SNAPSHOT"', '"MESSAGES_SNAPSHOT"' + " " * extra[0]
        )

        async def pieces() -> AsyncIterator[bytes]:
            for start in range(0, len(text), 500):
                yield text[start : start + 500].encode()

        return httpx.Response(
            200, content=pieces(), headers={"content-type": "text/event-stream"}
        )

    session = _session(_agent(app))
    large = Attachment(name="a.png", media_type="image/png", data=PNG + b"1" * 9000)
    await session.send("Look", [large])
    assert [type(item) for item in session.items] == [MessageItem]
    assert _asked(session)[0].attachments == (large,)
    # What it did not get still has the limit
    extra[0] = 9000
    await session.send("Again")
    assert "one event is larger than" in getattr(session.items[-1], "text", "")


async def test_a_front_end_tool_sends_the_files_again() -> None:
    """Every run holds the whole conversation."""
    agent = ScriptedAgent([call_frontend_tool("missing"), say("Yes.")])
    session = _session(agent)
    await session.send("Look", [PICTURE])
    contents: list[Any] = [run.messages[0].content for run in agent.inputs]
    assert len(contents) == 2
    assert len(contents[0]) == 2
    assert contents[1] == contents[0]


def test_sizes_and_parts() -> None:
    """Sizes are short, and audio and video have parts of their own."""
    sizes = [size_text(n) for n in (18, 2048, 1_048_000, 5 * 1024 * 1024, 1_500_000)]
    assert sizes == ["18 B", "2 KB", "1023 KB", "5 MB", "1.4 MB"]
    for media_type, kind in (("audio/mpeg", "audio"), ("video/mp4", "video")):
        file = Attachment(name="a", media_type=media_type, data=b"1")
        assert to_part(file).type == kind
        assert files_in([to_part(file)]) == (file,)


async def test_the_reason_speaks_the_language_of_the_chat() -> None:
    """The text comes from `Labels`."""
    session = _session(labels=Labels(file_empty="{name} ist leer."))
    with pytest.raises(AttachmentError, match=r"^a\.txt ist leer\.$"):
        session.attach("a.txt", b"")
