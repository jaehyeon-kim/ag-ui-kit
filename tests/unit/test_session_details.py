"""Tests of what a session keeps, restates and hands to the functions of an application."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import MessagesSnapshotEvent, ToolMessage

from ag_ui_kit import (
    A2UI,
    Apps,
    Attachments,
    Card,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    Interaction,
    Labels,
    ScriptedAgent,
    Text,
    frontend_tool,
)
from ag_ui_kit.client import store as holds
from ag_ui_kit.client.errors import AgUiKitError
from ag_ui_kit.client.items import (
    ActivityItem,
    ApprovalItem,
    Attachment,
    MessageItem,
    NoticeItem,
    StateItem,
)
from ag_ui_kit.client.scripted import (
    Step,
    ask_approval,
    call_frontend_tool,
    fail,
    say,
    set_state,
    show_activity,
)

SECRET = "hunter2"
PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def store(tmp_path: Path) -> ConversationStore:
    """Return an empty store."""
    return ConversationStore(tmp_path / "chats.db")


def _messages(session: ChatSession) -> list[MessageItem]:
    """Return the messages that the chat shows."""
    return [item for item in session.items if isinstance(item, MessageItem)]


async def _statuses(session: ChatSession) -> list[str]:
    """Return what each conversation of the list does."""
    return [entry.status for entry in await session.list_conversations()]


async def test_messages_that_the_agent_restates_are_whole() -> None:
    """A chat that never had them shows who said each, when, and with which files."""
    first = ChatSession(ScriptedAgent([say("Fine.")]), attachments=Attachments())
    file = Attachment(name="a.txt", media_type="text/plain", data=b"x")
    await first.send("Look", [file])
    restate = Step(lambda _: [MessagesSnapshotEvent(messages=first.messages)])
    before = datetime.now(UTC)
    second = ChatSession(ScriptedAgent([restate]))
    await second.send("Go on")
    shown = _messages(second)
    assert [(i.role, i.text) for i in shown] == [
        ("user", "Look"),
        ("assistant", "Fine."),
    ]
    assert [[f.name for f in i.attachments] for i in shown] == [["a.txt"], []]
    assert not any(i.pressed for i in shown)
    assert all(i.time is not None and i.time >= before for i in shown)


async def test_a_message_with_another_id_stays_in_its_place() -> None:
    """Some agents store a message under an id of their own. It is not shown twice."""

    def renames(run_input: Any) -> list[Any]:
        messages = [
            message.model_copy(update={"id": f"new-{place}"})
            for place, message in enumerate(run_input.messages)
        ]
        return [Step(lambda _: [MessagesSnapshotEvent(messages=messages)])]

    # The user and the agent say the same, so the text alone does not tell which is which
    session = ChatSession(ScriptedAgent([say("Hi"), renames]))
    await session.send("Hi")
    old = _messages(session)
    await session.send("Bye")
    new = _messages(session)
    assert [one is other for one, other in zip(old, new, strict=False)] == [True, True]
    assert [(i.id, i.role) for i in new] == [
        ("new-0", "user"),
        ("new-1", "assistant"),
        ("new-2", "user"),
    ]


async def test_the_list_says_what_each_conversation_does(
    store: ConversationStore,
) -> None:
    """One waits for the user, one goes on in another window, and one is over."""
    agent = ScriptedAgent([ask_approval("Sure?"), say("Done."), say("Yes.")])
    session = ChatSession(agent, conversations=store)
    await session.send("One")
    assert await _statuses(session) == ["waiting"]
    question = next(i for i in session.items if isinstance(i, ApprovalItem))
    await session.interact(Interaction(item_id=question.id, widget_id="approve"))
    assert await _statuses(session) == ["idle"]
    other = ChatSession(ScriptedAgent([]), conversations=store, user="ann")
    holds.hold(store, "", session.thread_id, session)
    assert await _statuses(session) == ["running"]
    assert await _statuses(other) == []
    holds.release(session)
    assert await _statuses(session) == ["idle"]


async def test_a_function_gets_the_answer_and_its_chat() -> None:
    """A rating that is taken back takes its comment with it."""
    got: list[Any] = []

    def keep(item: MessageItem, chat: Any) -> None:
        got.append((item.rating, item.comment, chat))

    agent = ScriptedAgent([say("One.")])
    session = ChatSession(agent, on_rating=keep, message_actions={"Keep": keep})
    await session.send("Hi")
    answer = session.items[-1].id
    await session.rate(answer, "down", " Wrong ")
    await session.run_message_action("Keep", answer)
    await session.rate(answer, None, "Wrong")
    assert got == [
        ("down", "Wrong", session),
        ("down", "Wrong", session),
        (None, "", session),
    ]


async def test_an_export_has_the_words_of_the_application(
    store: ConversationStore,
) -> None:
    """The labels of the chat name who speaks in the file."""
    labels = replace(Labels(), user="Kunde", agent="Hilfe")
    agent = ScriptedAgent([say("Ja.")])
    session = ChatSession(agent, conversations=store, labels=labels)
    await session.send("Hallo")
    text = (await session.export(session.thread_id)).text
    assert "Kunde" in text and "Hilfe" in text


async def test_a_branch_holds_no_password(store: ConversationStore) -> None:
    """The new conversation starts from what the file may hold."""
    path = {"path": "/code"}
    action = {"event": {"name": "go", "context": {"code": path}}}
    components = [
        {"id": "root", "component": "Column", "children": ["code", "send"]},
        {"id": "code", "component": "TextField", "variant": "obscured", "value": path},
        {"id": "send", "component": "Button", "label": "Go", "action": action},
    ]
    surface = {"surfaceId": "s"}
    operations = [
        {"version": "v0.9", "createSurface": surface},
        {"version": "v0.9", "updateComponents": surface | {"components": components}},
    ]
    form = show_activity("a2ui-surface", {"a2ui_operations": operations})
    agent = ScriptedAgent([form, say("Thanks."), say("Bye.")])
    session = ChatSession(agent, a2ui=A2UI(), conversations=store)
    await session.send("Ask me")
    (item,) = [one for one in session.items if isinstance(one, ActivityItem)]
    assert item.card is not None
    code, send = (widget.id for widget in item.card.actions())
    await session.interact(
        Interaction(item_id=item.id, widget_id=send, values={code: SECRET})
    )
    assert SECRET in agent.inputs[1].model_dump_json()
    await session.branch(_messages(session)[-1].id)
    assert SECRET not in "".join(m.model_dump_json() for m in session.messages)
    await session.send("Go on")
    assert SECRET not in agent.inputs[2].model_dump_json()
    found = store.load("", session.thread_id)
    assert found is not None and SECRET not in found[1]


async def test_each_agent_goes_on_in_its_own_file(store: ConversationStore) -> None:
    """A chat that comes back to an agent does not save its conversation as a copy."""
    agents = {name: ScriptedAgent([say(name)], repeat=True) for name in "AB"}
    session = ChatSession(agents, conversations=store)
    await session.send("One")
    first = session.thread_id
    await session.choose_agent("B")
    await session.send("Two")
    await session.choose_agent("A")
    await session.send("Three")
    assert session.thread_id == first
    assert not [i for i in session.items if isinstance(i, NoticeItem)]
    assert [entry.agent for entry in await session.list_conversations()] == ["A", "B"]


async def test_the_agent_hears_that_its_drawing_is_shown() -> None:
    """A second drawing with the same name in one turn takes the place of the first."""

    def draw(text: str) -> Step:
        parts = [{"id": "root", "component": "Text", "text": text}]
        return call_frontend_tool(
            "render_a2ui", {"surfaceId": "s", "components": parts}
        )

    agent = ScriptedAgent([draw("One"), draw("Two"), say("There."), draw("Three")])
    session = ChatSession(agent, a2ui=A2UI(tool=True))
    await session.send("Draw")
    drawn = [i for i in session.items if isinstance(i, ActivityItem)]
    assert len(drawn) == 1 and "Two" in str(drawn[0].card)
    answers = [m.content for m in session.messages if isinstance(m, ToolMessage)]
    assert answers == ['{"status":"rendered"}'] * 2
    (tool,) = agent.inputs[0].tools or []
    assert "surfaceId" in str(tool.parameters) and tool.description
    # A later question gets a drawing of its own
    await session.send("Again")
    assert len([i for i in session.items if isinstance(i, ActivityItem)]) == 2


async def test_the_agent_hears_that_its_page_is_shown() -> None:
    """The title and the text stay with the page, for who cannot see it."""
    page = {"title": "Times", "html": "<p>x</p>", "text": "A drawing"}
    agent = ScriptedAgent([call_frontend_tool("show_html", page), say("There.")])
    session = ChatSession(agent, apps=Apps(tool=True))
    await session.send("Draw it")
    (item,) = [i for i in session.items if isinstance(i, ActivityItem)]
    assert item.data == page
    assert item.card is not None and "Times" in str(item.card)
    (answer,) = [m for m in session.messages if isinstance(m, ToolMessage)]
    assert answer.content == '{"status":"shown"}'
    (tool,) = agent.inputs[0].tools or []
    assert tool.description


async def test_only_a_broken_run_can_be_tried_again() -> None:
    """The notice of an error has the button, and it goes with the new answer."""
    session = ChatSession(ScriptedAgent([fail("broke"), say("Fine.")]))
    await session.send("Hi")
    (notice,) = [i for i in session.items if isinstance(i, NoticeItem)]
    assert (notice.level, notice.retry) == ("error", True)
    await session.retry()
    assert not [i for i in session.items if isinstance(i, NoticeItem) and i.retry]
    assert _messages(session)[-1].text == "Fine."


async def test_an_age_is_counted_from_the_last_change(
    store: ConversationStore,
) -> None:
    """A conversation of today is not older than an hour, and is older than nothing."""
    session = ChatSession(ScriptedAgent([say("Yes.")]), conversations=store)
    await session.send("One")
    assert await session.delete_all(older_than=timedelta(hours=1)) == 0
    assert await session.delete_all(older_than=timedelta(0)) == 1


async def test_a_message_holds_as_many_files_as_allowed_and_no_more() -> None:
    """The type that the browser names counts for a file without an ending."""
    limits = Attachments(types=["image/png"], max_count=2)
    agent = ScriptedAgent([say("Nice.")])
    session = ChatSession(agent, attachments=limits)
    file = Attachment(name="photo", media_type="image/png", data=PNG)
    with pytest.raises(AgUiKitError):
        await session.send("Look", [file] * 3)
    await session.send("Look", [file] * 2)
    assert [len(i.attachments) for i in _messages(session)] == [2, 0]
    assert session.file_refusal("photo", "image/png", 1) == ""
    assert session.file_refusal("photo", "text/plain", 1) != ""


async def test_each_part_of_the_state_has_its_own_card() -> None:
    """A part that is missing, unchanged or changed does not hide those after it."""
    cards = ComponentRegistry()
    for path in ("/a", "/b", "/c"):
        cards.state(path)(lambda value: Card(widgets=[Text(text=str(value))]))
    states: list[dict[str, int]] = [{"b": 1}, {"b": 1, "c": 2}, {"b": 3, "c": 4}]
    agent = ScriptedAgent([set_state(state) for state in states])
    session = ChatSession(agent, cards=cards)
    for state in states:
        await session.send("Go")
        shown = [i for i in session.items if isinstance(i, StateItem)]
        assert {i.name.strip("/"): i.data for i in shown} == state


async def test_the_question_before_a_function_runs_says_what_it_does() -> None:
    """The user reads the description of the function."""

    @frontend_tool(approval=True)
    def wipe() -> str:
        """Delete all notes."""
        return "gone"

    session = ChatSession(ScriptedAgent([call_frontend_tool("wipe")]), tools=[wipe])
    await session.send("Go")
    (question,) = [i for i in session.items if isinstance(i, ApprovalItem)]
    assert question.message == "Delete all notes."
