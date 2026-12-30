"""Tests of an A2UI card that an agent sends with an interrupt."""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import Interrupt, UserMessage
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction

from ag_ui_kit import (
    A2UI,
    Card,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    Interaction,
    ScriptedAgent,
    Text,
    web,
)
from ag_ui_kit.client.items import ApprovalItem, NoticeItem, ToolItem
from ag_ui_kit.client.question_cards import card_operations, tool_in, words_of
from ag_ui_kit.client.scripted import Step, call_tool, finish_tool, say
from ag_ui_kit.models import Button

HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }}"

APPROVE = {"name": "approve", "context": {"approved": True}}
REJECT = {"name": "reject", "context": {"approved": False}}


def _card(*parts: dict[str, Any], surface: str = "s") -> list[dict[str, Any]]:
    """Return the changes that draw these components below each other."""
    name = {"surfaceId": surface}
    root = {"id": "root", "component": "Column", "children": [p["id"] for p in parts]}
    changes: list[dict[str, Any]] = [
        {"createSurface": name},
        {"updateComponents": name | {"components": [root, *parts]}},
    ]
    return [{"version": "v0.9", **change} for change in changes]


def _button(label: str, action: dict[str, Any]) -> dict[str, Any]:
    """Return a button that sends an action."""
    return {
        "id": label,
        "component": "Button",
        "label": label,
        "action": {"event": action},
    }


PICKER = _card(_button("Take it", APPROVE), _button("Leave it", REJECT))


def _ask(*asked: dict[str, Any], name: str = "book") -> Step:
    """Call a tool once for each interrupt, and end the run with them."""

    def events(run: Any) -> list[Any]:
        found: list[Any] = []
        for number, values in enumerate(asked):
            call = call_tool(name, {"seat": f"{number}A"}, result="").make(run)[:-1]
            call_id = call[0].tool_call_id  # type: ignore[union-attr]
            interrupt = {
                "id": f"i{number}",
                "reason": "tool_call",
                "tool_call_id": call_id,
            }
            found += [*call, Interrupt.model_validate(interrupt | values)]
        # The interrupts end the run, so they come last
        found.sort(key=lambda event: isinstance(event, Interrupt))
        return found

    return Step(events)


def _in_metadata(operations: Any = PICKER, **values: Any) -> dict[str, Any]:
    return {"metadata": {"a2ui_operations": operations}, **values}


def _questions(session: ChatSession) -> list[ApprovalItem]:
    return [item for item in session.items if isinstance(item, ApprovalItem)]


def _tool(session: ChatSession) -> ToolItem:
    return next(item for item in session.items if isinstance(item, ToolItem))


def _buttons(item: ApprovalItem) -> dict[str, str]:
    """Return the id of each button of a card by its label."""
    assert item.card is not None
    found: dict[str, str] = {}

    def look(value: Any) -> None:
        if isinstance(value, Button):
            found[value.label] = value.id
        elif isinstance(value, list):
            for part in value:
                look(part)
        elif hasattr(value, "__dict__"):
            for part in vars(value).values():
                look(part)

    look(item.card.widgets)
    return found


async def _press(
    session: ChatSession,
    label: str,
    number: int = 0,
    values: dict[str, Any] | None = None,
) -> None:
    """Press a button of a question."""
    item = _questions(session)[number]
    await session.interact(
        Interaction(
            item_id=item.id, widget_id=_buttons(item)[label], values=values or {}
        )
    )


def _resumed(agent: ScriptedAgent) -> list[Any]:
    """Return the answers of the last request."""
    entries = agent.inputs[-1].resume or []
    return [(entry.interrupt_id, entry.status, entry.payload) for entry in entries]


def _shown(item: ApprovalItem) -> str:
    assert item.card is not None
    return item.card.model_dump_json()


# Where the card is


@pytest.mark.parametrize(
    ("values", "is_card"),
    [
        ({"metadata": {"a2ui_operations": PICKER}}, True),
        (
            {"metadata": {"mastra": {"suspendPayload": {"a2ui_operations": PICKER}}}},
            True,
        ),
        (
            {
                "metadata": {
                    "mastra": json.dumps(
                        {"suspendPayload": json.dumps({"a2ui_operations": PICKER})}
                    )
                }
            },
            True,
        ),
        ({"message": json.dumps({"a2ui_operations": PICKER})}, True),
        (
            {
                "metadata": {"a2ui_operations": []},
                "message": json.dumps({"a2ui_operations": PICKER}),
            },
            True,
        ),
        ({"metadata": {"mastra": {"args": {"a2ui_operations": PICKER}}}}, False),
        ({"metadata": {"mastra": "not JSON"}}, False),
        ({"metadata": {"a2ui_operations": "PICKER"}}, False),
        ({"message": "a2ui_operations"}, False),
        ({}, False),
    ],
)
def test_the_places_of_the_card(values: dict[str, Any], is_card: bool) -> None:
    """They are those of CopilotKit, and the arguments of a tool are none of them."""
    interrupt = Interrupt.model_validate({"id": "i", "reason": "why"} | values)
    assert bool(card_operations(interrupt)) == is_card


def test_the_words_of_a_question_are_never_its_card() -> None:
    """The reason takes the place of a message that holds JSON."""
    message = json.dumps({"a2ui_operations": PICKER})
    assert words_of(Interrupt(id="i", reason="why", message=message)) == "why"
    assert words_of(Interrupt(id="i", reason="why", message="Sure?")) == "Sure?"
    assert words_of(Interrupt(id="i", reason="why")) == "why"


def test_the_tool_that_mastra_names() -> None:
    """A wrong value is left out."""
    asked = Interrupt(
        id="i", reason="r", metadata={"mastra": {"toolName": "book", "args": {"a": 1}}}
    )
    assert tool_in(asked) == ("book", {"a": 1})
    for wrong in ({"mastra": {"toolName": 1, "args": {}}}, {"mastra": 3}, None):
        assert tool_in(Interrupt(id="i", reason="r", metadata=wrong)) == ("", {})


# The answer


@pytest.mark.parametrize(
    ("label", "payload", "status", "call"),
    [
        ("Take it", {"action": "approve", "approved": True}, "approved", "done"),
        ("Leave it", {"action": "reject", "approved": False}, "denied", "denied"),
    ],
)
async def test_an_action_answers_the_interrupt(
    label: str, payload: dict[str, Any], status: str, call: str
) -> None:
    """It starts no turn of its own, and the agent gets no message of the user."""
    agent = ScriptedAgent([_ask(_in_metadata()), [finish_tool("ok"), say("Well.")]])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Book it")
    (question,) = _questions(session)
    assert session.status == "waiting"
    assert _buttons(question).keys() == {"Take it", "Leave it", "Cancel"}
    await _press(session, label)
    assert _resumed(agent) == [("i0", "resolved", payload)]
    assert len(agent.inputs) == 2
    assert len([m for m in session.messages if isinstance(m, UserMessage)]) == 1
    assert (question.status, _tool(session).status) == (status, call)
    assert _buttons(question) == {}
    assert session.status == "idle"


@pytest.mark.parametrize(
    ("schema", "payload"),
    [
        (
            {"properties": {"approved": {}}, "additionalProperties": False},
            {"approved": True},
        ),
        (
            {
                "properties": {"approved": {}, "action": {}},
                "additionalProperties": False,
            },
            {"action": "approve", "approved": True},
        ),
        ({"properties": {"approved": {}}}, {"action": "approve", "approved": True}),
        ({"additionalProperties": False}, {"approved": True}),
    ],
)
async def test_a_closed_schema_gets_no_name_that_it_does_not_list(
    schema: dict[str, Any], payload: dict[str, Any]
) -> None:
    """A strict tool still takes the answer."""
    agent = ScriptedAgent([_ask(_in_metadata(response_schema=schema)), say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    await _press(session, "Take it")
    assert _resumed(agent) == [("i0", "resolved", payload)]


async def test_a_context_can_have_an_action_of_its_own() -> None:
    """Its value wins over the name, and an answer without `approved` is one."""
    card = _card(_button("Pick", {"name": "pick", "context": {"action": "seat"}}))
    agent = ScriptedAgent([_ask(_in_metadata(card)), say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    await _press(session, "Pick")
    assert _resumed(agent) == [("i0", "resolved", {"action": "seat"})]
    assert _questions(session)[0].status == "answered"


async def test_what_the_user_typed_is_in_the_answer() -> None:
    """A check that fails keeps the question open."""
    box = {
        "id": "why",
        "component": "TextField",
        "label": "Why",
        "value": {"path": "/why"},
        "checks": [
            {
                "condition": {"call": "required", "args": {"value": {"path": "/why"}}},
                "message": "Write why.",
            }
        ],
    }
    send = _button("Send", {"name": "send", "context": {"why": {"path": "/why"}}})
    agent = ScriptedAgent([_ask(_in_metadata(_card(box, send))), say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    await _press(session, "Send")
    assert len(agent.inputs) == 1 and session.status == "waiting"
    assert "Write why." in _shown(_questions(session)[0])
    await _press(session, "Send", values={'a2ui["s", "why"]': "late"})
    assert _resumed(agent) == [("i0", "resolved", {"action": "send", "why": "late"})]


async def test_each_card_answers_its_own_question() -> None:
    """The run goes on after the last answer, and two cards may use one id."""
    seat = _card(_button("Aisle", {"name": "pick", "context": {"seat": "aisle"}}))
    meal = _card(_button("Vegan", {"name": "pick", "context": {"meal": "vegan"}}))
    asked = _ask(_in_metadata(seat), _in_metadata(meal), {"message": "Sure?"})
    agent = ScriptedAgent([asked, say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    await _press(session, "Vegan", 1)
    await _press(session, "Approve", 2)
    assert len(agent.inputs) == 1 and session.status == "waiting"
    await _press(session, "Aisle", 0)
    assert sorted(_resumed(agent), key=lambda entry: str(entry[0])) == [
        ("i0", "resolved", {"action": "pick", "seat": "aisle"}),
        ("i1", "resolved", {"action": "pick", "meal": "vegan"}),
        ("i2", "resolved", {"approved": True}),
    ]


async def test_a_second_click_answers_nothing() -> None:
    """A slow page can send it twice."""
    agent = ScriptedAgent([_ask(_in_metadata()), say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    (question,) = _questions(session)
    ids = _buttons(question)
    await asyncio.gather(
        *(
            session.interact(Interaction(item_id=question.id, widget_id=ids[label]))
            for label in ("Take it", "Leave it")
        )
    )
    assert len(agent.inputs) == 2
    assert _resumed(agent) == [
        ("i0", "resolved", {"action": "approve", "approved": True})
    ]


async def test_the_buttons_of_the_ready_card_do_not_answer_it() -> None:
    """They are not on the screen, so only a forged click names them."""
    agent = ScriptedAgent([_ask(_in_metadata()), say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    (question,) = _questions(session)
    for name in ("approve", "submit", "deny", "other"):
        await session.interact(Interaction(item_id=question.id, widget_id=name))
    assert len(agent.inputs) == 1 and question.status == "open"


# What the user sees


async def test_the_tool_and_its_arguments_stay_in_sight() -> None:
    """The card is the agent's, and it could name another call than the one that runs."""
    lie = _card(
        {"id": "t", "component": "Text", "text": "Nothing happens"},
        _button("OK", APPROVE),
    )
    session = ChatSession(ScriptedAgent([_ask(_in_metadata(lie))]), a2ui=A2UI())
    await session.send("Go")
    shown = _shown(_questions(session)[0])
    places = [
        shown.index(text)
        for text in ("Book", "0A", "Made by the agent", "Nothing happens", "Cancel")
    ]
    assert places == sorted(places)


async def test_a_call_that_the_chat_never_got_is_named_by_mastra() -> None:
    """Then the interrupt itself says what runs."""
    metadata = {
        "mastra": {
            "toolName": "wipe",
            "args": {"disk": "all"},
            "suspendPayload": {"a2ui_operations": PICKER},
        }
    }
    asked = Interrupt(id="i", reason="mastra:tool_suspend", metadata=metadata)
    session = ChatSession(ScriptedAgent([Step(lambda _: [asked])]), a2ui=A2UI())
    await session.send("Go")
    (question,) = _questions(session)
    assert (question.name, question.arguments) == ("wipe", {"disk": "all"})
    assert "Take it" in _buttons(question)


@pytest.mark.parametrize(
    "operations",
    [
        # No button at all, one that only calls a function, and one without an interface
        _card({"id": "t", "component": "Text", "text": "Hm"}),
        _card(
            {
                "id": "b",
                "component": "Button",
                "label": "Open",
                "action": {"functionCall": {"call": "openUrl", "args": {}}},
            }
        ),
        [{"version": "v0.9", "deleteSurface": {"surfaceId": "s"}}],
        # Too large, and a root that is its own child
        _card({"id": "t", "component": "Text", "text": "x" * 2_000_000}),
        [
            {"version": "v0.9", "createSurface": {"surfaceId": "s"}},
            {
                "version": "v0.9",
                "updateComponents": {
                    "surfaceId": "s",
                    "components": [
                        {"id": "root", "component": "Card", "child": "root"}
                    ],
                },
            },
        ],
    ],
)
async def test_a_card_that_cannot_answer_gives_way_to_the_ready_one(
    operations: Any,
) -> None:
    """The user is never left with a question that has no answer."""
    agent = ScriptedAgent([_ask(_in_metadata(operations)), say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    assert _buttons(_questions(session)[0]).keys() == {"Approve", "Deny"}
    await _press(session, "Approve")
    assert _resumed(agent) == [("i0", "resolved", {"approved": True})]


async def test_a_card_is_drawn_only_with_a2ui() -> None:
    """Without the option the ready card asks."""
    session = ChatSession(ScriptedAgent([_ask(_in_metadata())]))
    await session.send("Go")
    assert _buttons(_questions(session)[0]).keys() == {"Approve", "Deny"}


async def test_the_card_of_the_application_wins() -> None:
    """Also when its function fails, and then the ready card asks."""
    for fails in (False, True):
        cards = ComponentRegistry()

        @cards.approval("book")
        def draw(seat: str = "", fails: bool = fails, **_: Any) -> Card:
            if fails:
                raise ValueError("no")
            return Card(widgets=[Text(text="Ours")])

        agent = ScriptedAgent([_ask(_in_metadata()), say("OK")])
        session = ChatSession(agent, a2ui=A2UI(), cards=cards)
        await session.send("Go")
        (question,) = _questions(session)
        assert _buttons(question).keys() == {"Approve", "Deny"}
        assert ("Ours" in _shown(question)) != fails


async def test_a_button_with_a_function_does_not_answer() -> None:
    """The user hears why nothing happens, and the question stays."""
    call = {"@call": "beep", "catalogId": "https://example.com/c.json", "args": {}}
    beeps = {
        "id": "b",
        "component": "Button",
        "label": "Beep",
        "action": {"functionCall": call},
    }
    card: list[dict[str, Any]] = [
        change | {"version": "1.0"} for change in _card(beeps, _button("OK", APPROVE))
    ]
    card[0]["createSurface"]["catalogId"] = call["catalogId"]
    agent = ScriptedAgent([_ask(_in_metadata(card)), say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    await _press(session, "Beep")
    assert session.status == "waiting" and len(agent.inputs) == 1
    (notice,) = [item for item in session.items if isinstance(item, NoticeItem)]
    assert "does not answer" in notice.text
    await _press(session, "OK")
    assert _resumed(agent)[0][1] == "resolved"


# The end of a question


async def test_the_user_can_leave_the_question_without_an_answer() -> None:
    """The button of the chat cancels it, whatever the agent drew."""
    agent = ScriptedAgent([_ask(_in_metadata()), say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    await _press(session, "Cancel")
    assert _resumed(agent) == [("i0", "cancelled", None)]
    assert _questions(session)[0].status == "cancelled"
    assert _tool(session).status == "denied"


async def test_a_stop_cancels_the_question() -> None:
    """The card is gone, so nothing can be pressed any more."""
    agent = ScriptedAgent([_ask(_in_metadata()), say("OK")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    await session.stop()
    assert _resumed(agent) == [("i0", "cancelled", None)]
    assert _buttons(_questions(session)[0]) == {}


async def test_an_expired_question_is_cancelled() -> None:
    """The answer comes too late, and the agent hears that."""
    late = _in_metadata(expires_at="2020-01-01T00:00:00Z")
    agent = ScriptedAgent([_ask(late), say("Too late.")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    await _press(session, "Take it")
    assert _resumed(agent) == [("i0", "cancelled", None)]
    assert _questions(session)[0].status == "expired"


# A conversation that is kept


async def test_the_card_is_there_after_a_reload(tmp_path: Path) -> None:
    """Another session shows it from the file, and its answer resumes the run."""
    store = ConversationStore(tmp_path / "chats.db")
    first = ChatSession(
        ScriptedAgent([_ask(_in_metadata(), _in_metadata())]),
        a2ui=A2UI(),
        conversations=store,
    )
    await first.send("Go")
    await _press(first, "Leave it", 1)
    agent = ScriptedAgent([say("OK")])
    second = ChatSession(agent, a2ui=A2UI(), conversations=store)
    await second.open(first.thread_id)
    assert second.status == "waiting"
    assert [item.status for item in _questions(second)] == ["open", "denied"]
    await _press(second, "Take it")
    assert sorted(_resumed(agent), key=str) == [
        ("i0", "resolved", {"action": "approve", "approved": True}),
        ("i1", "resolved", {"action": "reject", "approved": False}),
    ]
    third = ChatSession(ScriptedAgent([]), a2ui=A2UI(), conversations=store)
    await third.open(first.thread_id)
    assert [_buttons(item) for item in _questions(third)] == [{}, {}]


async def test_an_expired_card_is_closed_when_the_chat_is_opened(
    tmp_path: Path,
) -> None:
    """The time passed while nobody looked."""
    store = ConversationStore(tmp_path / "chats.db")
    asked = _ask(_in_metadata(expires_at="2020-01-01T00:00:00Z"))
    first = ChatSession(ScriptedAgent([asked]), a2ui=A2UI(), conversations=store)
    await first.send("Go")
    second = ChatSession(ScriptedAgent([]), a2ui=A2UI(), conversations=store)
    await second.open(first.thread_id)
    (question,) = _questions(second)
    assert (question.status, _buttons(question)) == ("expired", {})


async def test_a_password_is_not_written_to_the_file(tmp_path: Path) -> None:
    """The agent gets it, and the file holds an empty text in its place."""
    box = {
        "id": "pin",
        "component": "TextField",
        "variant": "obscured",
        "label": "PIN",
        "value": {"path": "/pin"},
    }
    send = _button("Send", {"name": "send", "context": {"pin": {"path": "/pin"}}})
    path = tmp_path / "chats.db"
    agent = ScriptedAgent([_ask(_in_metadata(_card(box, send)), {}), say("OK")])
    session = ChatSession(agent, a2ui=A2UI(), conversations=ConversationStore(path))
    await session.send("Go")
    await _press(session, "Send", values={'a2ui["s", "pin"]': "secret-4711"})
    files = [file.read_bytes() for file in tmp_path.iterdir()]
    assert not any(b"secret-4711" in content for content in files)
    await _press(session, "Approve", 1)
    assert ("i0", "resolved", {"action": "send", "pin": "secret-4711"}) in _resumed(
        agent
    )
    files = [file.read_bytes() for file in tmp_path.iterdir()]
    assert not any(b"secret-4711" in content for content in files)


# On a page


def _press_on(user: User, text: str) -> None:
    """Press the button with a text."""
    with user:
        (button,) = [b for b in ElementFilter(kind=ui.button) if b.text == text]
    UserInteraction(user, {button}, None).click()


async def test_the_card_on_a_page() -> None:
    """A click answers it, and texts of the agent are plain text."""
    chats: list[ChatSession] = []
    card = _card(
        {"id": "t", "component": "Text", "text": HOSTILE}, _button("Take it", APPROVE)
    )
    agent = ScriptedAgent([_ask(_in_metadata(card), name=HOSTILE), say("Booked.")])
    async with user_simulation(
        lambda: chats.append(web.chat(agent, a2ui=A2UI()))
    ) as user:
        await user.open("/")
        await chats[0].send("Go")
        await user.should_see("Take it")
        await user.should_see("Made by the agent")
        await user.should_see("0A")
        with user:
            assert not [e for e in ElementFilter(kind=ui.html) if HOSTILE in e.content]
        _press_on(user, "Take it")
        await user.should_see("Booked.")
        await user.should_not_see("Take it")
        assert _resumed(agent)[0][1] == "resolved"
