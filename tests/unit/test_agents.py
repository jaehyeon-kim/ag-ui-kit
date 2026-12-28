"""Tests of a chat with several agents to choose from."""

import asyncio
from pathlib import Path

import pytest
from ag_ui.core import AgentCapabilities, IdentityCapabilities, ToolsCapabilities

from ag_ui_kit import (
    ChatBusyError,
    ChatSession,
    ConversationStore,
    HttpAgent,
    Interaction,
    ScriptedAgent,
    StoreError,
    frontend_tool,
)
from ag_ui_kit.client.items import ApprovalItem, MessageItem
from ag_ui_kit.client.scripted import ask_approval, finish_tool, say, set_state


def _texts(session: ChatSession) -> list[str]:
    """Return the messages that the chat shows."""
    return [item.text for item in session.items if isinstance(item, MessageItem)]


@pytest.fixture
def store(tmp_path: Path) -> ConversationStore:
    """Return an empty store."""
    return ConversationStore(tmp_path / "chats.db")


async def test_each_agent_has_its_own_conversation() -> None:
    """Neither agent receives a message, a state or a thread of the other."""
    shop = ScriptedAgent([[set_state({"secret": 1}), say("Shop 1")], say("Shop 2")])
    services = ScriptedAgent([say("Services 1")])
    session = ChatSession({"Shop": shop, "Services": services}, state={"start": True})
    assert session.agent_names == ["Shop", "Services"]
    assert (session.agent_name, session.title) == ("Shop", "Shop")
    await session.send("Hello, shop")
    await session.choose_agent("Services")
    assert (session.agent_name, session.title, session.items) == (
        "Services",
        "Services",
        [],
    )
    await session.send("Hello, services")
    await session.choose_agent("Shop")
    assert _texts(session) == ["Hello, shop", "Shop 1"]
    assert session.state == {"secret": 1}
    await session.send("Again")

    (sent,) = services.inputs
    assert [message.content for message in sent.messages] == ["Hello, services"]
    assert sent.state == {"start": True}
    first, second = shop.inputs
    assert first.thread_id == second.thread_id != sent.thread_id
    assert second.state == {"secret": 1}
    assert [message.content for message in second.messages] == [
        "Hello, shop",
        "Shop 1",
        "Again",
    ]


async def test_a_question_waits_for_the_way_back() -> None:
    """The other agent takes messages meanwhile, and the answer goes to the right one."""
    shop = ScriptedAgent([ask_approval("refund"), [finish_tool("Paid"), say("Paid.")]])
    services = ScriptedAgent([say("Up.")])
    session = ChatSession({"Shop": shop, "Services": services})
    await session.send("Refund it")
    assert session.status == "waiting"
    await session.choose_agent("Services")
    assert session.status == "idle"
    await session.send("Is all up?")
    await session.choose_agent("Shop")
    assert session.status == "waiting"
    question = next(item for item in session.items if isinstance(item, ApprovalItem))
    await session.interact(Interaction(item_id=question.id, widget_id="approve"))
    assert _texts(session) == ["Refund it", "Paid."]
    assert shop.inputs[1].resume
    assert len(services.inputs) == 1


async def test_no_change_during_a_run() -> None:
    """The answer would end up in the wrong conversation."""
    session = ChatSession(
        {
            "Slow": ScriptedAgent([say("One two three")], delay=0.02),
            "Other": ScriptedAgent([]),
        }
    )
    run = asyncio.create_task(session.send("Go"))
    await asyncio.sleep(0.03)
    with pytest.raises(ChatBusyError):
        await session.choose_agent("Other")
    await run
    assert session.agent_name == "Slow"
    assert _texts(session) == ["Go", "One two three"]


async def test_names_that_are_not_there() -> None:
    """A wrong name changes nothing, and a chat with one agent has no choice."""
    session = ChatSession({"Shop": ScriptedAgent([])})
    with pytest.raises(ValueError, match="'Other'"):
        await session.choose_agent("Other")
    await session.choose_agent("Shop")
    single = ChatSession(ScriptedAgent([]))
    assert (single.agent_names, single.agent_name) == ([], "")
    with pytest.raises(ValueError, match="no agent"):
        await single.choose_agent("")
    with pytest.raises(ValueError, match="without an agent"):
        ChatSession({})


async def test_headers_go_to_addresses_only() -> None:
    """An agent of its own keeps the headers it has."""
    own = HttpAgent("http://b.example/", headers={"x": "own"})
    session = ChatSession({"A": "http://a.example/", "B": own}, headers={"x": "shared"})
    assert isinstance(session.agent, HttpAgent)
    assert session.agent.headers == {"x": "shared"}
    await session.choose_agent("B")
    assert session.agent is own
    assert own.headers == {"x": "own"}
    with pytest.raises(ValueError, match="headers"):
        ChatSession({"B": own}, headers={"x": "shared"})


async def test_front_end_tools_for_each_agent() -> None:
    """An agent that takes none does not take them from the others."""

    @frontend_tool
    def show_map() -> str:
        """Show a map."""
        return "shown"

    refuses = ScriptedAgent(
        [say("a")],
        capabilities=AgentCapabilities(
            identity=IdentityCapabilities(name="Its own name"),
            tools=ToolsCapabilities(client_provided=False),
        ),
    )
    takes = ScriptedAgent([say("b")])
    session = ChatSession({"A": refuses, "B": takes}, tools=[show_map])
    await session.send("Go")
    assert session.title == "A"
    await session.choose_agent("B")
    await session.send("Go")
    assert refuses.inputs[0].tools == []
    assert [tool.name for tool in takes.inputs[0].tools or []] == ["show_map"]


async def test_the_list_opens_a_conversation_with_its_agent(
    store: ConversationStore,
) -> None:
    """A conversation of the other agent goes to that agent, also after a restart."""
    names = {
        "Shop": ScriptedAgent([say("Shop")], repeat=True),
        "Services": ScriptedAgent([say("Services")], repeat=True),
    }
    first = ChatSession(names, conversations=store)
    await first.send("One")
    shop = first.thread_id
    await first.choose_agent("Services")
    await first.send("Two")
    listed = {c.title: c.agent for c in await first.list_conversations()}
    assert listed == {"One": "Shop", "Two": "Services"}

    second = ChatSession(names, conversations=store)
    await second.choose_agent("Services")
    await second.send("Three")
    await second.open(shop)
    assert second.agent_name == "Shop"
    await second.send("Four")
    assert _texts(second) == ["One", "Shop", "Four", "Shop"]
    await second.choose_agent("Services")
    assert _texts(second) == ["Three", "Services"]


async def test_an_agent_that_is_gone(store: ConversationStore) -> None:
    """Its conversations stay in the file, and none goes to another agent."""
    both = {"Shop": ScriptedAgent([say("a")]), "Old": ScriptedAgent([say("b")])}
    first = ChatSession(both, conversations=store)
    await first.choose_agent("Old")
    await first.send("Hello")
    second = ChatSession({"Shop": both["Shop"]}, conversations=store)
    with pytest.raises(StoreError, match="'Old', which is not here"):
        await second.open(first.thread_id)
    assert (second.agent_name, second.items, second.status) == ("Shop", [], "idle")


async def test_a_chat_that_had_one_agent_before(store: ConversationStore) -> None:
    """Its conversations have no name of an agent, and belong to the first one."""
    single = ChatSession(ScriptedAgent([say("a")]), conversations=store)
    await single.send("Hello")
    several = ChatSession(
        {"Shop": ScriptedAgent([]), "New": ScriptedAgent([])}, conversations=store
    )
    await several.choose_agent("New")
    await several.open(single.thread_id)
    assert several.agent_name == "Shop"


async def test_a_deleted_conversation_does_not_come_back(
    store: ConversationStore,
) -> None:
    """Also when it is the one of the agent that is not chosen."""
    session = ChatSession(
        {"A": ScriptedAgent([say("a")]), "B": ScriptedAgent([])}, conversations=store
    )
    await session.send("Private")
    gone = session.thread_id
    await session.choose_agent("B")
    await session.delete(gone)
    await session.choose_agent("A")
    assert session.items == []
    assert session.thread_id != gone


async def test_users_with_the_same_agents(store: ConversationStore) -> None:
    """The name of an agent does not open the conversations of another user."""
    names = {"A": ScriptedAgent([say("a")], repeat=True), "B": ScriptedAgent([])}
    ann = ChatSession(names, conversations=store, user="ann")
    await ann.send("Private")
    bob = ChatSession(names, conversations=store, user="bob")
    await bob.choose_agent("B")
    await bob.choose_agent("A")
    assert await bob.list_conversations() == []
    with pytest.raises(StoreError, match="no conversation"):
        await bob.open(ann.thread_id)
    with pytest.raises(StoreError, match="no conversation"):
        store.agent_of("bob", ann.thread_id)
