"""Tests of the tokens that a chat counts."""

import asyncio
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import TokenUsage
from nicegui import ElementFilter
from nicegui.testing import user_simulation
from nicegui.testing.user_interaction import UserInteraction

from ag_ui_kit import (
    ChatSession,
    ConversationStore,
    Interaction,
    Labels,
    ScriptedAgent,
    StoreError,
    Usage,
    frontend_tool,
    web,
)
from ag_ui_kit.client.items import MessageItem
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_frontend_tool,
    fail,
    finish_tool,
    report_usage,
    say,
)
from ag_ui_kit.client.usage import usage_of_run

HOSTILE = "<img src=x onerror=alert(1)>"


def _counts(usage: Usage | None) -> tuple[int | None, int | None, int | None, bool]:
    """Return the three counts, and whether they are complete."""
    assert usage is not None
    return (
        usage.input_tokens,
        usage.output_tokens,
        usage.total_tokens,
        usage.is_complete,
    )


def _answers(session: ChatSession) -> list[MessageItem]:
    """Return the messages of the agent."""
    return [
        item
        for item in session.items
        if isinstance(item, MessageItem) and item.role == "assistant"
    ]


async def test_runs_add_up_and_reach_the_application() -> None:
    """Each run is reported once, and the conversation has the sum."""
    heard: list[tuple[int | None, str]] = []
    agent = ScriptedAgent(
        [
            [say("One"), report_usage(100, 20, model="small")],
            [say("Two"), report_usage(5, 1, model="small"), report_usage(7, 2)],
        ]
    )

    async def hear(usage: Usage, session: ChatSession) -> None:
        heard.append((usage.total_tokens, session.user))

    session = ChatSession(agent, on_usage=hear, user="ada")
    await session.send("Go")
    await session.send("Go")
    assert heard == [(120, "ada"), (15, "ada")]
    assert _counts(session.usage) == (112, 23, 135, True)
    assert [entry.model for entry in session.usage.entries] == ["small", None]
    assert [_counts(item.usage)[2] for item in _answers(session)] == [120, 15]


async def test_a_missing_count_is_unknown_and_not_nought() -> None:
    """An agent that says nothing makes the sum the least it can be."""
    heard: list[Usage] = []
    agent = ScriptedAgent(
        [say("One"), [say("Two"), report_usage(5, 1)], [say("3"), report_usage(9)]]
    )
    session = ChatSession(agent, on_usage=lambda usage, _: heard.append(usage))
    await session.send("Go")
    assert _counts(session.usage) == (None, None, None, False)
    assert heard == []
    assert session.labels.usage(session.usage) == "unknown"
    await session.send("Go")
    assert _counts(session.usage) == (5, 1, 6, False)
    assert _counts(_answers(session)[1].usage) == (5, 1, 6, True)
    await session.send("Go")
    # The output of the third run is not known, so that of all is not known
    assert _counts(session.usage) == (14, None, 15, False)
    assert session.labels.usage(session.usage) == "at least 15"


async def test_a_run_after_a_question_reports_only_its_own_calls() -> None:
    """The answer to one message has the tokens of all its runs, at its last text."""
    agent = ScriptedAgent(
        [
            [say("Wait"), ask_approval("cancel"), report_usage(10, 1)],
            [finish_tool("ok"), say("Done"), report_usage(20, 2)],
        ]
    )
    session = ChatSession(agent)
    await session.send("Go")
    question = session.items[-1]
    assert _counts(_answers(session)[0].usage) == (10, 1, 11, True)
    await session.interact(Interaction(item_id=question.id, widget_id="approve"))
    first, second = _answers(session)
    assert first.usage is None
    assert _counts(second.usage) == (30, 3, 33, True)
    assert _counts(session.usage) == (30, 3, 33, True)


async def test_a_front_end_tool_starts_a_run_that_counts_too() -> None:
    """The run that only calls a tool has no text, and its tokens go to the answer."""

    @frontend_tool
    def open_page() -> str:
        """Open a page."""
        return "open"

    agent = ScriptedAgent(
        [
            [call_frontend_tool("open_page"), report_usage(10, 1)],
            [say("Done"), report_usage(20, 2)],
        ]
    )
    session = ChatSession(agent, tools=[open_page])
    await session.send("Go")
    assert _counts(_answers(session)[0].usage) == (30, 3, 33, True)


async def test_a_failed_run_counts() -> None:
    """RUN_ERROR reports what the run took before it failed."""
    agent = ScriptedAgent([[report_usage(10, 1), fail("no model")]])
    session = ChatSession(agent)
    await session.send("Go")
    assert _counts(session.usage) == (10, 1, 11, True)


async def test_a_stopped_run_leaves_the_sum_open() -> None:
    """Nobody knows what a run took that the user stopped."""
    agent = ScriptedAgent(
        [[say("One"), report_usage(10, 1)], [say("a b c d e f"), report_usage(5, 1)]]
    )
    session = ChatSession(agent)
    await session.send("Go")
    agent._delay = 0.05
    run = asyncio.create_task(session.send("Go"))
    while len(_answers(session)) < 2:
        await asyncio.sleep(0.01)
    await session.stop()
    await run
    assert _counts(session.usage) == (10, 1, 11, False)


async def test_an_agent_out_of_reach_changes_no_count() -> None:
    """A run that never started took nothing."""
    session = ChatSession(ScriptedAgent([]))
    await session.send("Go")
    assert session.usage == Usage()


async def test_a_broken_function_is_reported_and_the_answer_stays() -> None:
    """The user sees the answer, and the application its error."""
    errors: list[Exception] = []

    def broken(usage: Usage, session: ChatSession) -> None:
        raise ValueError("no database")

    agent = ScriptedAgent([[say("One"), report_usage(10, 1)]])
    session = ChatSession(agent, on_usage=broken, on_error=errors.append)
    await session.send("Go")
    assert [str(error) for error in errors] == ["no database"]
    assert [item.kind for item in session.items] == ["message", "message"]
    assert session.status == "idle"


async def test_the_sums_are_kept_with_the_conversation(tmp_path: Path) -> None:
    """They go on after a restart, and each conversation has its own."""
    store = ConversationStore(tmp_path / "chats.db")
    script: list[Any] = [
        [say("One"), report_usage(10, 1, model="small", cached_input_tokens=4)],
        [say("Two"), report_usage(20, 2, model="small")],
    ]
    agent = ScriptedAgent(script, repeat=True)
    first = ChatSession(agent, conversations=store, user="ada")
    await first.send("Go")
    second = ChatSession(agent, conversations=store, user="ada")
    await second.open(first.thread_id)
    assert _counts(_answers(second)[0].usage) == (10, 1, 11, True)
    await second.send("Go")
    assert _counts(second.usage) == (30, 3, 33, True)
    assert second.usage.entries[0].cached_input_tokens == 4
    await second.new()
    assert second.usage == Usage()


async def test_a_file_without_sums_and_a_damaged_one(tmp_path: Path) -> None:
    """A conversation of an older version opens, and wrong counts are refused."""
    store = ConversationStore(tmp_path / "chats.db")
    session = ChatSession(
        ScriptedAgent([[say("One"), report_usage(10, 1)]]), conversations=store
    )
    await session.send("Go")

    def change(value: Any) -> None:
        with sqlite3.connect(store.path) as file:
            (content,) = file.execute("SELECT content FROM conversation").fetchone()
            values = json.loads(content)
            values["usage"] = value
            for item in values["items"]:
                item.pop("usage", None)
            file.execute("UPDATE conversation SET content = ?", (json.dumps(values),))

    change(None)
    other = ChatSession(ScriptedAgent([]), conversations=store)
    await other.open(session.thread_id)
    assert other.usage == Usage()
    change({"entries": [{"inputTokens": -5}]})
    with pytest.raises(StoreError, match="cannot be read"):
        await other.open(session.thread_id)


async def test_an_answer_again_starts_its_count_again() -> None:
    """The new answer has its own tokens, and the conversation those of both."""
    agent = ScriptedAgent([[say("One"), report_usage(10, 1)]], repeat=True)
    session = ChatSession(agent)
    await session.send("Go")
    await session.regenerate()
    assert _counts(_answers(session)[0].usage) == (10, 1, 11, True)
    assert _counts(session.usage) == (20, 2, 22, True)


def test_an_agent_cannot_fill_the_file_with_names() -> None:
    """Names are cut, and after a limit the rest is counted without a name."""
    usage = Usage()
    for number in range(50):
        name = f"{number}" + "x" * 1000
        entry = TokenUsage(model=name, input_tokens=1, output_tokens=1)
        usage = usage.plus(usage_of_run([entry]))
    assert len(usage.entries) == 21
    assert max(len(entry.model or "") for entry in usage.entries) == 100
    assert usage.entries[-1].model is None
    assert usage.total_tokens == 100


def test_a_count_stays_in_the_range_of_the_protocol() -> None:
    """Two large counts do not break the end of a run."""
    most = 2**53 - 1
    run = usage_of_run([TokenUsage(input_tokens=most, output_tokens=most)])
    assert run.plus(run).total_tokens == most


def test_the_words_of_a_count() -> None:
    """The parts stand behind the total, and one that is missing is not shown."""
    labels = Labels()
    usage = usage_of_run(
        [
            TokenUsage(
                provider="openai",
                model="small",
                input_tokens=12000,
                output_tokens=34,
                cached_input_tokens=9000,
                reasoning_tokens=0,
            ),
            TokenUsage(model="big", total_tokens=5),
            TokenUsage(provider="silent"),
        ]
    )
    assert labels.usage(usage) == "at least 12\xa0039"
    assert labels.usage_of_models(usage) == [
        (
            "openai small · Tokens: at least 12\xa0034 "
            "(12\xa0000 in, 34 out, 9\xa0000 from the cache)"
        ),
        "big · Tokens: at least 5",
    ]
    assert labels.usage_of_models(usage_of_run(None)) == ["Tokens: unknown"]


@pytest.mark.parametrize("shown", [False, True])
async def test_the_line_below_an_answer_is_a_setting(shown: bool) -> None:
    """A page shows it only when the application asks for it."""
    chats: list[ChatSession] = []
    agent = ScriptedAgent([[say("One"), report_usage(10, 1)]])
    options: dict[str, Any] = {"show_usage": True} if shown else {}
    async with user_simulation(
        lambda: chats.append(web.chat(agent, **options))
    ) as user:
        await user.open("/")
        await chats[0].send("Go")
        await user.should_see(content="One")
        with user:
            lines = [
                getattr(element, "text", "")
                for element in ElementFilter()
                if "agk-usage" in element.classes
            ]
        assert lines == (["Tokens: 11 (10 in, 1 out)"] if shown else [])


async def test_the_inspector_shows_the_tokens_of_a_run() -> None:
    """One line for each model, one for the conversation, and names as plain text."""
    chats: list[ChatSession] = []
    agent = ScriptedAgent(
        [[say("One"), report_usage(10, 1, model=HOSTILE)], [say("Two")]]
    )
    async with user_simulation(
        lambda: chats.append(web.chat(agent, inspector=True))
    ) as user:
        await user.open("/")
        await chats[0].send("Go")
        with user:
            named = {
                element
                for element in ElementFilter()
                if element.props.get("aria-label") == "Inspector"
                and element.tag == "q-btn"
            }
        UserInteraction(user, named, None).click()
        await user.should_see(f"{HOSTILE} · Tokens: 11 (10 in, 1 out)")
        await user.should_see("In this conversation: 11 (10 in, 1 out)")
        await chats[0].send("Go")
        await user.should_see("Tokens: unknown", retries=10)
        await user.should_see("In this conversation: at least 11 (10 in, 1 out)")
