"""Random actions in two windows of one user, some of them given up halfway.

Hypothesis draws the actions, and prints the shortest list of them that fails.
"""

import asyncio
import tempfile
from collections.abc import Coroutine
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from hypothesis import given
from hypothesis import strategies as st

from ag_ui_kit import (
    ChatBusyError,
    ChatSession,
    ConversationStore,
    Interaction,
    ScriptedAgent,
    StoreError,
    frontend_tool,
)
from ag_ui_kit.client.items import ApprovalItem, MessageItem
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_frontend_tool,
    fail,
    finish_tool,
    say,
)
from ag_ui_kit.client.window import Rooms, Window

ANSWERS = {
    "text": [say("Hello there")],
    "question": [say("Hm"), ask_approval("delete")],
    "two questions": [ask_approval("one"), ask_approval("two")],
    "front-end tool": [call_frontend_tool("erase")],
    "error": [say("x"), fail("broke")],
}
AFTER_AN_ANSWER = {"text": [say("Done")], "result": [finish_tool("ok"), say("Fine")]}
ACTIONS = (
    *("send", "new", "agent", "stop", "open", "delete"),
    *("branch", "edit", "approve", "deny"),
)


@frontend_tool(approval=True)
def erase() -> str:
    """Erase something."""
    return "erased"


@dataclass(frozen=True)
class Action:
    """What the user does in one window."""

    name: str
    pick: int = 0
    """Which of the conversations, messages or questions."""
    pause: int = 0
    """How many steps of the event loop pass before the next action begins."""
    is_given_up: bool = False
    """Whether the caller cancels it after the pause."""


actions = st.builds(
    Action,
    name=st.sampled_from(ACTIONS),
    pick=st.integers(0, 3),
    pause=st.integers(0, 25),
    is_given_up=st.booleans(),
)
# What happens at the same time: an action in the first window, in the second, or in both
rounds = st.lists(
    st.tuples(st.none() | actions, st.none() | actions), min_size=1, max_size=12
)


@dataclass(eq=False)
class Page:
    """What a browser shows, from the messages that it gets."""

    items: list[Any] = field(default_factory=list)
    status: str = "idle"

    async def item_added(self, item: Any) -> None:
        """Show an item, after a moment in which something else can happen."""
        self.items.append(item)
        await asyncio.sleep(0)

    async def item_changed(self, item: Any) -> None:
        """Draw an item again."""
        assert item in self.items

    async def text_added(self, item: Any, delta: str) -> None:
        """Add a piece of text."""
        assert item in self.items

    async def item_removed(self, item: Any) -> None:
        """Take an item away."""
        self.items.remove(item)

    async def status_changed(self, status: str, suggestions: list[str]) -> None:
        """Keep the status."""
        self.status = status


class Chat:
    """Two windows on the same agents and the same file of conversations."""

    def __init__(self, folder: Path, answers: list[str], after: str) -> None:
        """Open both windows."""
        self.store = ConversationStore(folder / "chats.db")
        self.answers = iter(answers)
        self.after = after
        self.approved: set[str] = set()
        self.agents = {n: ScriptedAgent([self.answer], repeat=True) for n in "AB"}
        rooms = Rooms()
        self.windows = [Window(self.session, rooms=rooms) for _ in range(2)]
        self.pages = [Page(), Page()]
        for window, page in zip(self.windows, self.pages, strict=True):
            window.arrive(page)
            window.add_listener(page)

    def session(self) -> ChatSession:
        """Return a new session on the same file."""
        return ChatSession(self.agents, tools=[erase], conversations=self.store)

    def answer(self, run_input: Any) -> Any:
        """Return the next answer of the agent."""
        if run_input.resume:
            return AFTER_AN_ANSWER[self.after]
        return ANSWERS[next(self.answers, "text")]

    def begin(self, window: Window, action: Action) -> Coroutine[Any, Any, Any] | None:
        """Return the call of an action, or None when a page would not offer it."""
        saved = [entry.id for entry in self.store.list_conversations()]
        messages = [item for item in window.items if isinstance(item, MessageItem)]
        answers = [item.id for item in messages if item.role == "assistant"]
        questions = [item.id for item in messages if item.role == "user"]
        asked = [item.id for item in window.items if _is_open(item)]
        choices = {
            "open": saved,
            "delete": saved,
            "branch": answers,
            "edit": questions,
            "approve": asked,
            "deny": asked,
        }.get(action.name, [""])
        if not choices:
            return None
        chosen = choices[action.pick % len(choices)]
        match action.name:
            case "send":
                return window.send("Message")
            case "new":
                return window.new()
            case "agent":
                return window.choose_agent("AB"[action.pick % 2])
            case "stop":
                return window.stop()
            case "open":
                return window.open(chosen)
            case "delete":
                return window.delete(chosen)
            case "branch":
                return window.branch(chosen)
            case "edit":
                return window.edit(chosen, "Changed")
            case "approve":
                self.approved.add(chosen)
        return window.interact(Interaction(item_id=chosen, widget_id=action.name))

    async def act(self, both: tuple[Action | None, Action | None]) -> None:
        """Do the actions of one round, and wait until all of it has ended."""
        tasks = []
        for window, action in zip(self.windows, both, strict=True):
            call = self.begin(window, action) if action else None
            if action is None or call is None:
                continue
            task = asyncio.create_task(call)
            tasks.append(task)
            for _ in range(action.pause):
                await asyncio.sleep(0)
            if action.is_given_up:
                task.cancel()
        if tasks:
            _, unfinished = await asyncio.wait(tasks, timeout=10)
            assert not unfinished, "an action hangs"
        for task in tasks:
            error = None if task.cancelled() else task.exception()
            # What a page tells the user. Any other error is a fault
            if not isinstance(
                error, (ChatBusyError, StoreError, ValueError, type(None))
            ):
                raise error
        async with asyncio.timeout(10):
            while not self._is_quiet():
                await asyncio.sleep(0.001)

    def _is_quiet(self) -> bool:
        """Tell whether no run goes on, and each page has heard of its end."""
        return all(
            window.status != "running" and page.status == window.status
            for window, page in zip(self.windows, self.pages, strict=True)
        )

    async def check(self) -> None:
        """Compare the pages, the windows, the file and what the agents got."""
        for window, page in zip(self.windows, self.pages, strict=True):
            assert [i.id for i in page.items] == [i.id for i in window.items]
            is_asking = any(_is_open(item) for item in window.items)
            assert window.status == ("waiting" if is_asking else "idle")
            if window.thread_id in [e.id for e in self.store.list_conversations()]:
                kept = self.session()
                await kept.open(window.thread_id)
                assert _texts(kept) == _texts(window), "the file differs"
        for agent in self.agents.values():
            for entry in [e for run in agent.inputs for e in run.resume or []]:
                if entry.status == "resolved" and (entry.payload or {}).get("approved"):
                    assert any(entry.interrupt_id in chosen for chosen in self.approved)


def _is_open(item: Any) -> bool:
    return isinstance(item, ApprovalItem) and item.status == "open"


def _texts(session: ChatSession) -> list[tuple[str, str]]:
    return [(i.role, i.text) for i in session.items if isinstance(i, MessageItem)]


async def _play(answers: list[str], after: str, plan: list[Any]) -> None:
    # Windows keeps a file that SQLite has just closed for a moment
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        chat = Chat(Path(folder), answers, after)
        for both in plan:
            await chat.act(both)
            await chat.check()
        for window in chat.windows:
            await window.close()


@given(
    answers=st.lists(st.sampled_from(sorted(ANSWERS)), max_size=12),
    after=st.sampled_from(sorted(AFTER_AN_ANSWER)),
    plan=rounds,
)
def test_two_windows_agree_after_any_actions(
    answers: list[str], after: str, plan: list[Any]
) -> None:
    asyncio.run(_play(answers, after, plan))
