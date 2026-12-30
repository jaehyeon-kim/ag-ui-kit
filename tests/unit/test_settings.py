"""Tests of the settings of an agent, of fixed values, and of headers that a function gives."""

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation

from ag_ui_kit import (
    Actions,
    Button,
    Card,
    ChatSession,
    Checkbox,
    ConversationStore,
    Input,
    Labels,
    NumberInput,
    Option,
    PasswordInput,
    Rating,
    ScriptedAgent,
    Select,
    Slider,
    TagsInput,
    Text,
    web,
)
from ag_ui_kit.client.agent import HttpAgent
from ag_ui_kit.client.errors import AgentError
from ag_ui_kit.client.items import ApprovalItem, Interaction, NoticeItem
from ag_ui_kit.client.scripted import ask_approval, say

SECRET = "tok-7f3a9c0d1e2b4f5a6c7d"
HOSTILE = "<img src=x onerror=alert(1)>"


def _card(*models: str, value: str = "fast") -> Card:
    """The settings of an agent with two models, or with others."""
    options = [Option(label=m.title(), value=m) for m in models or ("fast", "deep")]
    return Card(
        widgets=[
            Select(id="model", label="Model", options=options, value=value),
            Checkbox(id="short", label="Short answers"),
        ]
    )


def _agent(count: int = 5) -> ScriptedAgent:
    return ScriptedAgent([say(f"Answer {number}") for number in range(count)])


async def test_the_agent_gets_the_settings_with_each_run() -> None:
    """The first values from the card on, and fixed ones beside them."""
    agent = _agent()
    session = ChatSession(
        agent, settings=_card(), forwarded_props={"shop": {"id": 7}, "tone": "calm"}
    )
    await session.send("One")
    fixed = {"shop": {"id": 7}, "tone": "calm"}
    assert agent.inputs[0].forwarded_props == {**fixed, "model": "fast", "short": False}
    await session.set_settings({"model": "deep"})
    await session.send("Two")
    assert agent.inputs[1].forwarded_props == {**fixed, "model": "deep", "short": False}
    # An answer again takes the new choice too
    await session.set_settings({"short": True})
    await session.regenerate()
    assert agent.inputs[2].forwarded_props == {**fixed, "model": "deep", "short": True}


async def test_a_chat_without_settings_sends_none() -> None:
    """As before, and nothing is there to open."""
    agent = _agent()
    session = ChatSession(agent)
    await session.send("One")
    assert agent.inputs[0].forwarded_props == {}
    assert (session.has_settings, session.settings) == (False, {})


async def test_an_agent_cannot_change_a_fixed_value() -> None:
    """Every run gets a copy, because an application shares the value between users."""
    fixed = {"shop": {"id": 7}}
    agent = _agent()
    session = ChatSession(agent, forwarded_props=fixed)
    await session.send("One")
    got: Any = agent.inputs[0].forwarded_props
    got["shop"]["id"] = 8
    await session.send("Two")
    assert agent.inputs[1].forwarded_props == {"shop": {"id": 7}}
    assert fixed == {"shop": {"id": 7}}


@pytest.mark.parametrize(
    "values",
    [
        {"model": "gone"},
        {"model": None, "short": True, "other": 1},
        {"short": "yes"},
        {"count": 11},
        {"count": "x"},
        {"stars": 9},
        {"stars": True},
        {"note": {"a": 1}},
        {"tags": 3},
        {"level": [1, 2]},
        {"many": "fast"},
        {"many": ["fast", "gone"]},
    ],
)
async def test_a_wrong_value_changes_nothing(values: dict[str, Any]) -> None:
    """A page could send anything, and so could a file that somebody changed."""
    session = ChatSession(_agent(), settings=_every_box())
    before = session.settings
    with pytest.raises(ValueError):
        await session.set_settings({"note": "new", **values})
    assert session.settings == before


def _every_box() -> Card:
    return Card(
        widgets=[
            *_card().widgets,
            NumberInput(id="count", label="Count", value=3, max=10, unit="rows"),
            Rating(id="stars", label="Stars"),
            Input(id="note", label="Note", value=""),
            TagsInput(id="tags", label="Tags", value=["a", "b"]),
            Slider(id="level", label="Level", min=0, max=5, value=2),
            Select(
                id="many",
                label="Many",
                multiple=True,
                options=[Option(label="Fast", value="fast")],
            ),
        ]
    )


async def test_the_words_beside_the_box_say_what_is_chosen() -> None:
    """The option of a list, a ticked box by its name, and any other answer behind its box."""
    session = ChatSession(_agent(), settings=_every_box())
    assert session.settings_summary() == "Fast · Count: 3 rows · Tags: a, b · Level: 2"
    await session.set_settings({"short": True, "tags": [], "note": "one\n two"})
    assert session.settings_summary() == (
        "Fast · Short answers · Count: 3 rows · Note: one two · Level: 2"
    )


@pytest.mark.parametrize(
    ("card", "words"),
    [
        (Card(widgets=[Text(text="Nothing")]), "without a box"),
        (
            Card(
                widgets=[*_card().widgets, Actions(items=[Button(id="x", label="Go")])]
            ),
            "the button 'x'",
        ),
        (Card(widgets=[PasswordInput(id="key", label="Key")]), "headers"),
        (
            Card(widgets=[Input(id="name", label="Name", required=True)]),
            "Name is missing",
        ),
        (
            Card(widgets=[NumberInput(id="n", label="N", value=9, max=5)]),
            "must be 5 or less",
        ),
        (Card(widgets=[Input(id="shop", label="Shop")]), "forwarded_props"),
    ],
)
def test_a_card_that_cannot_work_is_refused_at_once(card: Card, words: str) -> None:
    """The developer sees it at the start, and no user a chat that cannot send."""
    with pytest.raises(ValueError, match=words):
        ChatSession(_agent(), settings=card, forwarded_props={"shop": 1})


async def test_the_settings_stay_with_their_conversation(tmp_path: Path) -> None:
    """Also after a second start, and a new conversation begins with the last choice."""
    store = ConversationStore(tmp_path / "chats.db")
    session = ChatSession(_agent(), settings=_card(), conversations=store, user="ann")
    await session.set_settings({"model": "deep"})
    await session.send("One")
    first = session.thread_id
    await session.new()
    assert session.settings["model"] == "deep"
    await session.set_settings({"model": "fast", "short": True})
    await session.send("Two")
    await session.open(first)
    assert session.settings == {"model": "deep", "short": False}
    # A change after the answer is kept too
    await session.set_settings({"short": True})

    agent = _agent()
    later = ChatSession(agent, settings=_card(), conversations=store, user="ann")
    assert later.settings == {"model": "fast", "short": False}
    await later.open(first)
    assert later.settings == {"model": "deep", "short": True}
    await later.send("Three")
    assert agent.inputs[0].forwarded_props == {"model": "deep", "short": True}


async def test_a_model_that_is_gone_gives_way_to_the_first_one(tmp_path: Path) -> None:
    """The other settings of the conversation stay, and an unknown one is left out."""
    store = ConversationStore(tmp_path / "chats.db")
    session = ChatSession(_agent(), settings=_card(), conversations=store)
    await session.set_settings({"model": "deep", "short": True})
    await session.send("One")
    changed = Card(widgets=_card("small", "large", value="large").widgets)
    later = ChatSession(_agent(), settings=changed, conversations=store)
    await later.open(session.thread_id)
    assert later.settings == {"model": "large", "short": True}
    # An application that has no settings any more
    without = ChatSession(_agent(), conversations=store)
    await without.open(session.thread_id)
    assert without.settings == {}


async def test_a_change_during_a_run_counts_for_the_next_one(tmp_path: Path) -> None:
    """The run that is going keeps what it was given, and its end saves the change."""
    store = ConversationStore(tmp_path / "chats.db")
    agent = ScriptedAgent([say("word " * 40), say("Two")], delay=0.005)
    session = ChatSession(agent, settings=_card(), conversations=store)
    run = asyncio.create_task(session.send("One"))
    async with asyncio.timeout(5):
        while not agent.inputs:
            await asyncio.sleep(0.001)
    await session.set_settings({"model": "deep"})
    assert session.status == "running"
    await run
    assert agent.inputs[0].forwarded_props == {"model": "fast", "short": False}
    later = ChatSession(_agent(), settings=_card(), conversations=store)
    await later.open(session.thread_id)
    assert later.settings["model"] == "deep"


async def test_an_answer_to_a_question_takes_the_settings() -> None:
    """The run that goes on after an approval is a run as any other."""
    agent = ScriptedAgent([ask_approval("cancel_order", {"order_id": 1}), say("Done")])
    session = ChatSession(agent, settings=_card())
    await session.send("Cancel")
    assert session.status == "waiting"
    await session.set_settings({"model": "deep"})
    assert session.status == "waiting"
    (item,) = [i for i in session.items if isinstance(i, ApprovalItem)]
    await session.interact(Interaction(item_id=item.id, widget_id="approve"))
    assert agent.inputs[1].resume
    assert agent.inputs[1].forwarded_props == {"model": "deep", "short": False}


async def test_two_users_have_settings_of_their_own() -> None:
    """The application gives one card to the chat of everybody."""
    card = _card()
    ann, bob = (ChatSession(_agent(), settings=card, user=u) for u in ("ann", "bob"))
    await ann.set_settings({"model": "deep"})
    assert bob.settings["model"] == "fast"
    ann.settings["model"] = "x"
    assert ann.settings["model"] == "deep"


# On the web


def _elements(user: User, kind: type[Any]) -> list[Any]:
    with user:
        return sorted(ElementFilter(kind=kind), key=lambda element: element.id)


def _settings_button(user: User) -> Any:
    (button,) = [
        b for b in _elements(user, ui.button) if "agk-settings-button" in b.classes
    ]
    return button


def _press(user: User, button: Any) -> None:
    user.find(button)
    with user:
        for listener in button._event_listeners.values():
            if listener.type == "click":
                button._handle_event({"listener_id": listener.id, "args": {}})


async def test_the_web_opens_the_card_and_keeps_the_choice() -> None:
    """The button says what is chosen, and only Save changes something."""
    agent = _agent()
    sessions: list[ChatSession] = []
    async with user_simulation(
        lambda: sessions.append(web.chat(agent, settings=_card()))
    ) as user:
        await user.open("/")
        (session,) = sessions
        button = _settings_button(user)
        assert button.text == "Fast"
        assert button.props["aria-label"] == "Settings: Fast"
        assert button.props["aria-expanded"] == "false"
        await user.should_not_see("Short answers")
        user.find(content="Fast").click()
        await user.should_see("Short answers")
        assert button.props["aria-expanded"] == "true"
        user.find(ui.checkbox).click()
        # Closed without Save
        user.find(content="Fast").click()
        await user.should_not_see("Short answers")
        assert session.settings["short"] is False
        user.find(content="Fast").click()
        await user.should_see("Short answers")
        user.find(ui.checkbox).click()
        user.find("Save").click()
        await user.should_see("Fast · Short answers")
        assert session.settings["short"] is True
        assert button.props["aria-expanded"] == "false"
        # The card opens again with what was saved
        user.find(content="Fast · Short answers").click()
        await user.should_see("Save")
        assert _elements(user, ui.checkbox)[0].value is True


async def test_the_web_closes_the_card_with_another_conversation() -> None:
    """Its values belong to the one before."""
    sessions: list[ChatSession] = []
    async with user_simulation(
        lambda: sessions.append(web.chat(_agent(), settings=_card()))
    ) as user:
        await user.open("/")
        user.find(content="Fast").click()
        await user.should_see("Short answers")
        with user:
            await sessions[0].new()
        await user.should_not_see("Short answers")


async def test_a_chat_without_settings_has_no_button() -> None:
    """Nothing changes for an application that gives none."""
    async with user_simulation(lambda: web.chat(_agent())) as user:
        await user.open("/")
        assert not [
            b for b in _elements(user, ui.button) if "agk-settings-button" in b.classes
        ]


async def test_the_web_shows_a_hostile_choice_as_text() -> None:
    """The words of the button come from what a user typed."""
    card = Card(widgets=[Input(id="n", label="Name", value=HOSTILE)])
    labels = Labels(settings=HOSTILE)
    async with user_simulation(
        lambda: web.chat(_agent(), settings=card, labels=labels)
    ) as user:
        await user.open("/")
        button = _settings_button(user)
        assert button.text == f"Name: {HOSTILE}"
        assert "innerHTML" not in button.props


# Headers that a function gives


def _served(seen: list[str | None], status: int = 200) -> httpx.MockTransport:
    async def answer(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("authorization"))
        body = json.loads(request.content or b"{}")
        if request.url.path == "/capabilities":
            return httpx.Response(200, json={"identity": {"name": "Shop"}})
        if status != 200:
            return httpx.Response(status, text=f"no: {seen[-1]}")
        events = [
            {"type": "RUN_STARTED", "threadId": body["threadId"], "runId": "r"},
            {"type": "RUN_FINISHED", "threadId": body["threadId"], "runId": "r"},
        ]
        text = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
        headers = {"content-type": "text/event-stream"}
        return httpx.Response(200, text=text, headers=headers)

    return httpx.MockTransport(answer)


@pytest.mark.parametrize("is_async", [True, False])
async def test_a_function_gives_the_headers_of_each_request(is_async: bool) -> None:
    """So a token that runs out is renewed without a new chat."""
    seen: list[str | None] = []
    tokens = iter(range(9))

    def headers() -> dict[str, str]:
        return {"Authorization": f"Bearer {next(tokens)}"}

    async def later() -> dict[str, str]:
        await asyncio.sleep(0)
        return headers()

    agent = HttpAgent(
        "http://agent.test/",
        headers=later if is_async else headers,
        capabilities_url="http://agent.test/capabilities",
        transport=_served(seen),
    )
    session = ChatSession(agent)
    await session.send("One")
    await session.send("Two")
    assert seen == ["Bearer 0", "Bearer 1", "Bearer 2"]


async def test_each_user_has_a_token_of_their_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The function of a chat takes the session, which knows the user."""
    seen: list[str | None] = []
    monkeypatch.setattr(
        HttpAgent,
        "_client",
        lambda self: httpx.AsyncClient(transport=_served(seen)),
    )

    async def headers(session: ChatSession) -> dict[str, str]:
        return {"Authorization": f"Bearer of {session.user}"}

    chats = [
        ChatSession("http://agent.test/", headers=headers, user=user)
        for user in ("ann", "bob")
    ]
    await asyncio.gather(*(chat.send("Hi") for chat in chats))
    assert sorted(map(str, seen)) == ["Bearer of ann", "Bearer of bob"]


async def test_the_error_shows_no_token_of_a_function() -> None:
    """Neither the present one, nor the one before it that the agent repeats."""
    seen: list[str | None] = []
    tokens = iter([SECRET, f"{SECRET}-second"])
    agent = HttpAgent(
        "http://agent.test/",
        headers=lambda: {"Authorization": f"Bearer {next(tokens)}"},
        transport=_served(seen, status=401),
    )
    session = ChatSession(agent)
    for _ in range(2):
        await session.send("One")
    texts = [i.text for i in session.items if isinstance(i, NoticeItem)]
    assert len(texts) == 2
    assert all("[hidden]" in text and SECRET not in text for text in texts)
    assert SECRET not in agent._hide(f"old {SECRET} new {SECRET}-second")


@pytest.mark.parametrize("kind", ["raises", "none", "number"])
async def test_a_function_that_fails_ends_the_run_with_words(
    kind: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The user can try again, and the words of the error stay with the application."""
    errors: list[Exception] = []
    seen: list[str | None] = []

    def headers() -> Any:
        if kind == "raises":
            raise RuntimeError(f"cannot renew {SECRET}")
        return None if kind == "none" else {"X-Key": 3}

    agent = HttpAgent("http://agent.test/", headers=headers, transport=_served(seen))
    session = ChatSession(agent, on_error=errors.append)
    await session.send("One")
    (notice,) = [i for i in session.items if isinstance(i, NoticeItem)]
    assert "headers of the agent" in notice.text
    assert notice.retry
    assert SECRET not in notice.text + caplog.text
    assert (seen, session.status) == ([], "idle")
    (error,) = errors
    assert isinstance(error, AgentError)
    assert (error.__cause__ is None) == (kind == "number")


async def test_a_function_that_waits_can_be_stopped() -> None:
    """The user presses Stop while the token is fetched."""
    started = asyncio.Event()

    async def headers() -> dict[str, str]:
        started.set()
        await asyncio.Event().wait()
        return {}

    agent = HttpAgent("http://agent.test/", headers=headers, transport=_served([]))
    session = ChatSession(agent)
    run = asyncio.create_task(session.send("One"))
    await asyncio.wait_for(started.wait(), 2)
    await session.stop()
    await asyncio.wait_for(run, 2)
    assert session.status == "idle"


def test_a_function_of_headers_needs_an_address() -> None:
    """As a mapping does."""
    with pytest.raises(ValueError, match="`headers` needs the agent as an address"):
        ChatSession(_agent(), headers=lambda session: {})
