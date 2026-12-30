"""The conversations that go on in this program, and the windows that look at them.

A `ChatSession` is one conversation. A `Window` is what a page or a terminal app holds as its
session. It shows one conversation after the other, and the ones that it leaves go on.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Coroutine,
    Iterable,
)
from contextlib import AbstractContextManager, asynccontextmanager, nullcontext
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import Any, Literal
from weakref import WeakSet

from ag_ui_kit.client import a2ui as interfaces
from ag_ui_kit.client import apps as pages
from ag_ui_kit.client.errors import ChatBusyError, StoreError
from ag_ui_kit.client.items import (
    Item,
    MessageItem,
    ReasoningItem,
    ToolGroup,
    WaitingMessage,
)
from ag_ui_kit.client.json_text import replace_halves
from ag_ui_kit.client.session import (
    ChatSession,
    SessionListener,
    Status,
    acts_for,
    start_for_caller,
    tell_all,
)
from ag_ui_kit.client.store import Conversation, Store

_log = logging.getLogger("ag_ui_kit.client")

News = Literal["done", "asks"]
"""What became of a run: the answer is ready, or the agent asks the user."""

Inside = Callable[[], AbstractContextManager[Any]]
"""What the functions of the application run in, so that they find their page."""

_FUNCTIONS = (
    "cards",
    "components",
    "labels",
    "attachments",
    "message_actions",
    "on_rating",
    "a2ui",
    "apps",
    "media",
    "_tools",
    "_drawing",
    "_commands",
    "_suggest",
    "_context",
    "_actions",
    "_on_error",
    "_on_usage",
    "show_usage",
)
"""What a session gets from the application, and what each page may give in its own way."""

_ACTIONS = frozenset(
    {
        "send",
        "enter",
        "send_later",
        "edit",
        "regenerate",
        "retry",
        "interact",
        "rate",
        "run_message_action",
        "set_state",
        "stop",
        "set_settings",
    }
)
"""What the user does in a window. The conversation then takes the functions of that window."""


class Room:
    """One conversation, with the windows that show it."""

    def __init__(self, rooms: Rooms, session: ChatSession, functions: object) -> None:
        """Follow a session. `Rooms.add` makes the room known.

        Args:
            rooms: All conversations of the program.
            session: The conversation.
            functions: Says whose functions the session has.
        """
        self.session = session
        self.functions = functions
        self.windows: list[Window] = []
        """The windows whose user can see the conversation now."""
        self.expected = 0
        """How many windows are on their way to it."""
        self.acting: Window | None = None
        """The window in which the user did something last."""
        self.timer: asyncio.TimerHandle | None = None
        """Ends a run that nobody looks at, or drops the messages that still wait."""
        self.limit: float | None = None
        """How many seconds a run goes on that nobody looks at. None sets no limit."""
        self.left_at = 0.0
        """When the last window went away, on the clock of the event loop."""
        self.is_deleted = False
        self.last_status: Status = session.status
        self.last_run = session._runs
        self.is_listed = False
        """Whether the windows know that the store has the conversation."""
        self._rooms = rooms
        session._inside = self._inside
        session._shown_as = self._shown_as
        session.add_listener(self)

    def _inside(self) -> AbstractContextManager[Any]:
        """Return the page of the user who acted last, or another one that is open."""
        window = self.acting
        if window is None or (window not in self.windows and self.windows):
            window = self.windows[-1] if self.windows else None
        return window._page_inside() if window is not None else nullcontext()

    def _shown_as(self) -> ChatSession:
        """Return what a function of the application gets as the session.

        With the window it can open another conversation, as the user can.
        """
        window = self.acting
        if window is not None and window.shown is self:
            return window
        return self.session

    async def item_added(self, item: Item) -> None:
        """Ignore an item, which the windows hear of themselves.

        Args:
            item: The item.
        """

    async def item_changed(self, item: Item) -> None:
        """Ignore a change.

        Args:
            item: The item.
        """

    async def text_added(self, item: MessageItem | ReasoningItem, delta: str) -> None:
        """Ignore a piece of text.

        Args:
            item: The item.
            delta: The piece.
        """

    async def item_removed(self, item: Item) -> None:
        """Ignore an item that is gone.

        Args:
            item: The item.
        """

    async def status_changed(self, status: Status, suggestions: list[str]) -> None:
        """Keep a conversation while it works, and tell the lists of the user.

        Args:
            status: What the session does now.
            suggestions: The messages to offer.
        """
        self._rooms.follow(self, status)


class Rooms:
    """The conversations that the windows of this program work on.

    A conversation belongs to one user and one store, and nobody else finds it.
    """

    def __init__(self) -> None:
        """Start without a conversation."""
        # A tab of a browser that is reloaded later may hold a room that nobody shows
        self._known: WeakSet[Room] = WeakSet()
        self._windows: WeakSet[Window] = WeakSet()
        # Those that go on although nobody else holds them
        self._kept: set[Room] = set()
        self._tasks: set[asyncio.Task[None]] = set()

    def add(self, session: ChatSession, functions: object) -> Room:
        """Make a conversation known.

        Args:
            session: The conversation.
            functions: Says whose functions the session has.

        Returns:
            Its room.
        """
        room = Room(self, session, functions)
        self._known.add(room)
        return room

    def add_window(self, window: Window) -> None:
        """Make a window known, so that it hears of the conversations of its user.

        Args:
            window: The window.
        """
        self._windows.add(window)

    def find(self, store: Store | None, user: str, conversation_id: str) -> Room | None:
        """Find a conversation of a user that this program works on.

        Args:
            store: Where the conversation is kept. Without a store, nothing is found.
            user: The user it belongs to.
            conversation_id: The conversation.

        Returns:
            Its room, or None.
        """
        return next(
            (
                room
                for room in self.of(store, user)
                if room.session.thread_id == conversation_id
            ),
            None,
        )

    def of(self, store: Store | None, user: str) -> list[Room]:
        """List the conversations of a user that this program works on.

        Args:
            store: Where the conversations are kept. Without a store, none is listed.
            user: The user.

        Returns:
            Their rooms.
        """
        if store is None:
            return []
        return [
            room
            for room in self._known
            if room.session.conversations is store
            and room.session.user == user
            and not room.is_deleted
            and not room.session._is_closed
        ]

    def enter(self, room: Room, window: Window) -> None:
        """Note that a user sees a conversation.

        Args:
            room: The conversation.
            window: The window that shows it.
        """
        if window not in room.windows:
            room.windows.append(window)
        self._settle(room)

    def leave(self, room: Room, window: Window) -> None:
        """Note that a window does not show a conversation any more.

        Args:
            room: The conversation.
            window: The window that showed it.
        """
        if window in room.windows:
            room.windows.remove(window)
        if not room.windows:
            # What an app of the agent shows is no news once nobody sees it
            room.session._page_contexts.clear()
        room.limit = window.keep_running
        room.left_at = asyncio.get_running_loop().time()
        self._settle(room)

    def follow(self, room: Room, status: Status) -> None:
        """Take a new status of a conversation.

        Args:
            room: The conversation.
            status: What it does now.
        """
        self._settle(room)
        is_listed = bool(room.session._revision)
        if status == room.last_status and is_listed == room.is_listed:
            return
        room.last_status, room.is_listed = status, is_listed
        # Opening a conversation looks like a run too, and is no news
        has_run = status != "running" and room.session._runs != room.last_run
        if has_run:
            room.last_run = room.session._runs
        for window in self._concerned(room):
            if window.shown is not room:
                self.start(window.tell_status())
            if has_run:
                window.tell_news(
                    room.session, "asks" if status == "waiting" else "done"
                )

    def tell_lists(self, store: Store | None, user: str, but: Window) -> None:
        """Tell the other windows of a user that the list of conversations changed.

        Args:
            store: Where the conversations are kept.
            user: The user.
            but: The window that knows it already.
        """
        for window in list(self._windows):
            if window is not but and window.sees(store, user):
                self.start(window.tell_status())

    async def forget(self, room: Room) -> None:
        """Give each window that shows a deleted conversation a new one.

        Args:
            room: The conversation.
        """
        room.is_deleted = True
        is_given_up = False
        failed: list[Exception] = []

        async def lose(window: Window) -> None:
            try:
                await window.lose(room)
            except Exception as error:  # noqa: BLE001 - a page of the application
                failed.append(error)

        # After an error too, because no window may keep it on the screen
        for window in list(self._windows):
            try:
                await lose(window)
            except asyncio.CancelledError:
                is_given_up = True
                await lose(window)
        self._settle(room)
        if is_given_up:
            raise asyncio.CancelledError
        if failed:
            raise failed[0]

    def start(self, work: Coroutine[Any, Any, None]) -> None:
        """Do something in the background.

        Args:
            work: What to do.
        """
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._end_task)

    def _end_task(self, task: asyncio.Task[None]) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and (error := task.exception()):
            _log.error("a window could not be brought up to date", exc_info=error)

    def _concerned(self, room: Room) -> list[Window]:
        """List the windows whose user can go to a conversation."""
        session = room.session
        return [
            window
            for window in list(self._windows)
            if window.holds(room) or window.sees(session.conversations, session.user)
        ]

    def _settle(self, room: Room) -> None:
        """Keep a conversation as long as somebody needs it, and end what nobody watches."""
        works = room.session.status == "running" and not room.session._is_closed
        # A message that waits after a broken run is in no file. Without a store, nothing
        # leads back to it
        waits = bool(room.session.waiting) and room.session.conversations is not None
        if (room.windows or works or waits) and not room.is_deleted:
            self._kept.add(room)
        else:
            self._kept.discard(room)
        if room.windows or not (works or waits):
            if room.timer is not None:
                room.timer.cancel()
                room.timer = None
            return
        if room.timer is None and room.limit is not None:
            loop = asyncio.get_running_loop()
            room.timer = loop.call_at(room.left_at + room.limit, self._end_alone, room)

    def _end_alone(self, room: Room) -> None:
        """Stop a run that nobody has looked at for long enough, or drop what waits."""
        room.timer = None
        if room.windows:
            return
        if room.session.status == "running":
            self.start(room.session._stop_alone())
        else:
            room.session.waiting.clear()
            self._settle(room)


ROOMS = Rooms()
"""All conversations of this program."""


@dataclass(frozen=True, kw_only=True)
class _Page:
    """One page that shows a window. During a reload there are two."""

    inside: Inside
    on_news: Callable[[ChatSession, News], None] | None
    before_leaving: Callable[[], Awaitable[None]] | None


class _Ear:
    """Passes the changes of one conversation on to the window that shows it."""

    def __init__(self, window: Window, room: Room) -> None:
        self._window = window
        self._room = room

    async def item_added(self, item: Item) -> None:
        await self._pass("item_added", item)

    async def item_changed(self, item: Item) -> None:
        await self._pass("item_changed", item)

    async def text_added(self, item: MessageItem | ReasoningItem, delta: str) -> None:
        await self._pass("text_added", item, delta)

    async def item_removed(self, item: Item) -> None:
        await self._pass("item_removed", item)

    async def status_changed(self, status: Status, suggestions: list[str]) -> None:
        await self._pass("status_changed", status, suggestions)

    async def _pass(self, change: str, *what: Any) -> None:
        window, room = self._window, self._room
        try:
            await window.hear(room, change, *what)
        except Exception:
            # The page of somebody who only looks must not end the run of another one
            is_acting = room.acting is window and window in room.windows
            if is_acting or room.windows == [window]:
                raise
            _log.exception("a window could not show a change")


class Window(ChatSession):
    """The session of a page or a terminal app, which goes from conversation to conversation.

    It has all that a `ChatSession` has, and that is always the one of the open conversation.
    A listener hears of another conversation as if the items of the first one were removed
    and those of the second one added.
    """

    def __init__(
        self,
        make: Callable[[], ChatSession],
        *,
        functions: object = None,
        keep_running: float | None = None,
        goes_on: bool = True,
        rooms: Rooms = ROOMS,
    ) -> None:
        """Start with a new conversation.

        Args:
            make: Makes a session with the options of the application.
            functions: Says whose functions these sessions have. Two windows with the same
                object have the same functions.
            keep_running: How many seconds a run goes on that nobody looks at. None sets no
                limit.
            goes_on: Whether the conversation outlives its page.
            rooms: All conversations of the program.
        """
        self._make = make
        self._rooms = rooms
        self.keep_running = keep_running
        self.goes_on = goes_on
        self._functions_id = functions if functions is not None else object()
        self._first = make()
        # Another window can give this session its own functions
        self._functions = {name: getattr(self._first, name) for name in _FUNCTIONS}
        self._room = rooms.add(self._first, self._functions_id)
        self._ear: _Ear | None = None
        self._watchers: list[SessionListener] = []
        self._pages: dict[object, _Page] = {}
        self._last_page: Inside = nullcontext
        self._turn = asyncio.Lock()
        self._holder: asyncio.Task[Any] | None = None
        # The task that has begun to show another conversation
        self._changer: asyncio.Task[Any] | None = None
        # What the other agents of the window were asked last
        self._of_agent: dict[str, Room] = {}
        # The messages that waited in a conversation that the user has left
        self._carried: list[WaitingMessage] = []
        # The items that still stand in the window while it goes to another conversation
        self._leaving: list[Item] | None = None
        # How many times the listeners were told a status
        self._statuses = 0
        rooms.add_window(self)

    def __getattribute__(self, name: str) -> Any:
        """Read a name of the window itself, and any other one of the open conversation."""
        if name in _OWN or name.startswith("__"):
            return super().__getattribute__(name)
        if name in _ACTIONS:
            # Whoever takes one of these methods calls it
            self._act()
        return getattr(self._room.session, name)

    def __setattr__(self, name: str, value: Any) -> None:
        """Set a name of the window itself, and any other one of the open conversation."""
        if name in _OWN:
            super().__setattr__(name, value)
        else:
            setattr(self._room.session, name, value)

    # What the pages do

    def arrive(
        self,
        page: object,
        inside: Inside = nullcontext,
        on_news: Callable[[ChatSession, News], None] | None = None,
        before_leaving: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        """Note that a page shows the window.

        Args:
            page: The page, for `depart`.
            inside: What the functions of the application run in.
            on_news: Hears that an answer is ready, or that the agent asks. It is about any
                conversation of the user.
            before_leaving: Lets the apps of the agent save their work, before the
                window shows another conversation.
        """
        self._pages[page] = _Page(
            inside=inside, on_news=on_news, before_leaving=before_leaving
        )
        self._last_page = inside
        if self._room.is_deleted:
            self._room = self._new_room(self._room.session.agent_name)
        self._listen()

    def depart(self, page: object) -> None:
        """Note that a page is gone. The conversation goes on without it, or ends.

        Args:
            page: The page, as `arrive` took it.
        """
        if self._pages.pop(page, None) is None:
            return
        if self._pages:
            self._last_page = list(self._pages.values())[-1].inside
            return
        self._watchers.clear()
        if not self.goes_on:
            self._rooms.start(self.close())
            return
        self._deafen()
        self._rooms.leave(self._room, self)

    def take_over(self, other: Window) -> None:
        """Go on with what another window of the same tab showed before the page was loaded.

        Args:
            other: The window of the page before. Nothing changes when the user or the
                application has begun a conversation in this one already.
        """
        if self._room.session.items or self._room.session.status != "idle":
            return
        if other._room.is_deleted or other._room.session._is_closed:
            return
        self._deafen()
        before, self._room = self._room, other._room
        self._rooms.leave(before, self)
        self._of_agent = other._of_agent
        self._carried = other._carried
        # The page of the other window is gone, even if the server does not know it yet
        other._watchers.clear()
        other._deafen()
        if self._pages:
            self._listen()
        self._give_functions()
        self._rooms.leave(self._room, other)

    def _page_inside(self) -> AbstractContextManager[Any]:
        """Return what the functions of the application run in."""
        return self._last_page()

    def _listen(self) -> None:
        """Hear of every change of the open conversation from now on."""
        if self._ear is None:
            self._ear = _Ear(self, self._room)
            self._room.session.add_listener(self._ear)
        self._rooms.enter(self._room, self)
        if self._room.acting not in self._room.windows:
            # The page whose functions a run uses is gone, and this one is there
            self._give_functions()

    def _deafen(self) -> None:
        """Hear of no more changes of the open conversation."""
        if self._ear is not None:
            self._room.session.remove_listener(self._ear)
            self._ear = None

    def _act(self) -> None:
        """Note that the user does something here, whose functions the next run then uses."""
        if self._room.session.status == "running":
            self._room.acting = self
        else:
            self._give_functions()

    def _give_functions(self) -> None:
        """Give the conversation the functions of the application for this window."""
        room = self._room
        room.acting = self
        session = room.session
        if room.functions is self._functions_id:
            return
        room.functions = self._functions_id
        for name, value in self._functions.items():
            setattr(session, name, value)
        # The tools of the kit draw into the session that they belong to
        session._tools = dict(session._tools)
        session._agent_calls.catalog = (
            session.a2ui.catalog if session.a2ui is not None else None
        )
        if session.a2ui is not None and session.a2ui.tool:
            session._tools[interfaces.TOOL_NAME] = session._drawing_tool()
        if session.apps is not None and session.apps.tool:
            session._tools[pages.TOOL_NAME] = session._page_tool()

    # What the rooms tell

    @property
    def shown(self) -> Room:
        """The conversation that the window shows."""
        return self._room

    def holds(self, room: Room) -> bool:
        """Tell whether the window shows a conversation, or kept it for one of its agents.

        Args:
            room: The conversation.

        Returns:
            True when the user can go to it, also without a list.
        """
        return room is self._room or room in self._of_agent.values()

    def sees(self, store: Store | None, user: str) -> bool:
        """Tell whether the window lists the conversations of a user.

        Args:
            store: Where they are kept.
            user: The user.

        Returns:
            False for another store and another user, and without a store.
        """
        session = self._room.session
        return (
            store is not None
            and session.conversations is store
            and session.user == user
        )

    async def hear(self, room: Room, change: str, *what: Any) -> None:
        """Take a change of a conversation, and pass it on when the window shows it.

        Args:
            room: The conversation.
            change: The method of the listeners.
            what: What the method takes.
        """
        had_to_wait = self._turn.locked() and not acts_for(self._holder)
        async with self._in_turn():
            if room is not self._room or self._ear is None:
                return
            if change == "text_added" and had_to_wait:
                # The item may have been shown with this piece already
                change, what = "item_changed", what[:1]
            await self._tell(change, *what)

    async def tell_status(self) -> None:
        """Tell the listeners the status again, because the list of conversations changed."""
        async with self._in_turn():
            session = self._room.session
            await self._tell("status_changed", session.status, session.suggestions)

    def tell_news(self, session: ChatSession, news: News) -> None:
        """Tell the pages what became of a run.

        Args:
            session: The conversation.
            news: What became of it.
        """
        for page in list(self._pages.values()):
            if page.on_news is not None:
                with page.inside():
                    page.on_news(session, news)

    async def lose(self, room: Room) -> None:
        """Start a new conversation in place of one that was deleted.

        Args:
            room: The conversation that is gone. Another one changes nothing.
        """
        self._of_agent = {
            name: other for name, other in self._of_agent.items() if other is not room
        }
        if room is self._room and self._pages:
            await self._start_new(room.session.agent_name)

    async def _tell(self, change: str, *what: Any) -> None:
        if change == "status_changed":
            self._room.session._told_status = what[0]
            self._statuses += 1
        room, count = self._room, self._statuses
        # A listener can open another conversation or change the status, which all of them
        # then know already
        listeners = (
            one
            for one in tuple(self._watchers)
            if self._room is room
            and (change != "status_changed" or self._statuses == count)
        )
        with self._page_inside():
            await tell_all(listeners, change, *what)

    @asynccontextmanager
    async def _in_turn(self) -> AsyncIterator[None]:
        """Pass one change on at a time. A listener that causes another one has its turn."""
        if acts_for(self._holder):
            yield
            return
        async with self._turn:
            self._holder = asyncio.current_task()
            try:
                yield
            finally:
                self._holder = None

    # What a window does in its own way

    @property
    def items(self) -> list[Item]:  # type: ignore[override]
        """What the window shows, from top to bottom."""
        return self._room.session.items if self._leaving is None else self._leaving

    @property
    def waiting(self) -> list[WaitingMessage]:  # type: ignore[override]
        """The messages that go out when the run ends, and those that come back."""
        return [*self._carried, *self._room.session.waiting]

    def take_waiting(self) -> WaitingMessage:
        """Return the messages that come back into the message box of this window.

        Returns:
            Those of a conversation that the user has left, and those that a broken run left
            behind. The latter go to the window in which the user wrote last.
        """
        room = self._room
        messages, self._carried = self._carried, []
        others = [window for window in room.windows if window is not self]
        is_for_another = room.acting is not None and room.acting in others
        if room.session.status == "idle" and not is_for_another:
            messages += room.session.waiting
            room.session.waiting.clear()
            for window in others:
                self._rooms.start(window.tell_status())
        texts = [message.text for message in messages if message.text.strip()]
        files = tuple(file for message in messages for file in message.attachments)
        return WaitingMessage(id="", text="\n\n".join(texts), attachments=files)

    def tool_groups(self) -> list[ToolGroup]:
        """List the tool calls that a channel shows as one line.

        Returns:
            The groups, from top to bottom.
        """
        return super().tool_groups()

    def add_listener(self, listener: SessionListener) -> None:
        """Tell a listener about every change of the open conversation from now on.

        Args:
            listener: The listener. It goes along to another conversation.
        """
        self._watchers.append(listener)

    def remove_listener(self, listener: SessionListener) -> None:
        """Stop telling a listener.

        Args:
            listener: The listener. One that was never added is ignored.
        """
        if listener in self._watchers:
            self._watchers.remove(listener)

    async def list_conversations(
        self, *, limit: int | None = None, search: str = ""
    ) -> list[Conversation]:
        """List the conversations of the user, with what each of them does now.

        Args:
            limit: How many to return at most. None returns all.
            search: Words that the title or a message has to hold. An empty text finds all.

        Returns:
            The conversations, empty for a session that keeps none.

        Raises:
            StoreError: The file cannot be read.
        """
        session = self._room.session
        found = await session.list_conversations(limit=limit, search=search)
        rooms = {
            room.session.thread_id: room.session.status
            for room in self._rooms.of(session.conversations, session.user)
        }
        return [
            replace(entry, status=rooms.get(entry.id, entry.status)) for entry in found
        ]

    async def new(self) -> None:
        """Start another conversation. A run in the open one goes on.

        Raises:
            ChatBusyError: A run is going, and without a store nothing leads back to it.
        """
        session = self._room.session
        if session.conversations is None:
            session._check_not_running()
        await self._start_new(session.agent_name)

    async def choose_agent(self, name: str) -> None:
        """Talk to another agent, and go on with the conversation that it had.

        Args:
            name: The agent, from `agent_names`.

        Raises:
            ValueError: No agent has this name.
        """
        session = self._room.session
        if name not in session.agent_names:
            raise ValueError(f"no agent is named {name!r}")
        if name == session.agent_name:
            return
        room = self._of_agent.get(name)
        if room is None or room.session._is_closed:
            await self._start_new(name)
        else:
            await self._go_to(room)

    async def open(self, conversation_id: str) -> None:
        """Show an earlier conversation of the user. A run in the open one goes on.

        When another window works on the conversation, this one follows it.

        Args:
            conversation_id: The conversation, as `list_conversations` names it.

        Raises:
            StoreError: The user has no such conversation, it cannot be read, or its agent
                is not one of `agent_names`.
        """
        now = self._room.session
        store, user = now._store(), now.user
        room = self._rooms.find(store, user, conversation_id)
        if room is None:
            session = self._new_session(now.agent_name)
            saved = await session._read_saved(conversation_id)
            # Another window may have been faster while the file was read
            room = self._rooms.find(store, user, conversation_id)
            if room is None:
                session.thread_id, session.agent_name = conversation_id, saved.agent
                room = self._rooms.add(session, self._functions_id)
                room.acting = self
                try:
                    await session._switch(saved.chat, conversation_id, saved.revision)
                    # It may have been deleted before this window made it known
                    await asyncio.to_thread(store.find, user, conversation_id)
                except StoreError:
                    await self._rooms.forget(room)
                    raise
                except BaseException:
                    # Nobody needs it, unless another window goes to it meanwhile
                    room.is_deleted = not (room.windows or room.expected)
                    raise
                await self._go_to(room)
                return
        if room is not self._room:
            await self._go_to(room)
        if room is self._room:
            # Another program may have changed the file meanwhile
            await room.session._look_again()

    async def rename(self, conversation_id: str, title: str) -> None:
        """Give a conversation another title.

        Args:
            conversation_id: The conversation.
            title: The new title.

        Raises:
            StoreError: The user has no such conversation, or the file cannot be written.
            ValueError: The title is empty.
        """
        session = self._room.session
        store, user = session._store(), session.user
        title = replace_halves(title)
        await asyncio.to_thread(store.rename, user, conversation_id, title)
        self._rooms.tell_lists(store, user, self)
        await self.tell_status()

    async def delete(self, conversation_id: str) -> None:
        """Delete a conversation. Each window that shows it starts a new one.

        Args:
            conversation_id: The conversation.

        Raises:
            ChatBusyError: A run of this conversation is going.
            StoreError: The file cannot be written.
        """
        session = self._room.session
        store, user = session._store(), session.user
        room = self._rooms.find(store, user, conversation_id)
        if room is not None:
            await room.session._after_change()
            room.session._check_not_running()
        try:
            if not await session._delete_held(conversation_id, self._forget):
                raise ChatBusyError(session.labels.busy_elsewhere)
        finally:
            # Also after a page failed, because the conversation is gone all the same
            self._rooms.tell_lists(store, user, self)
            await self.tell_status()

    async def pin(self, conversation_id: str, pinned: bool = True) -> None:
        """Keep a conversation at the top of the list, or let go of it.

        Args:
            conversation_id: The conversation.
            pinned: Whether it is at the top from now on.

        Raises:
            StoreError: The user has no such conversation, or it cannot be written.
        """
        session = self._room.session
        store, user = session._store(), session.user
        await asyncio.to_thread(store.pin, user, conversation_id, pinned)
        self._rooms.tell_lists(store, user, self)
        await self.tell_status()

    async def delete_all(self, *, older_than: timedelta | None = None) -> int:
        """Delete the conversations of the user, all or the older ones.

        Those that the agent works on stay. A window that shows a deleted one starts a new
        one.

        Args:
            older_than: Deletes only what had no change for so long, and leaves pinned ones.
                Without it, pinned ones go too.

        Returns:
            How many were deleted.

        Raises:
            StoreError: The conversations cannot be read or deleted.
        """
        session = self._room.session
        try:
            return await session._delete_many(older_than, self._forget)
        finally:
            self._rooms.tell_lists(session.conversations, session.user, self)
            await self.tell_status()

    async def _forget(self, conversation_id: str) -> None:
        """Give each window that shows a deleted conversation a new one."""
        session = self._room.session
        room = self._rooms.find(session.conversations, session.user, conversation_id)
        if room is not None:
            await self._rooms.forget(room)

    async def branch(self, message_id: str) -> WaitingMessage:
        """Go on from a message in a new conversation. The open one stays as it is.

        Args:
            message_id: The answer, or a message of the user.

        Returns:
            The message of the user for the message box, in which they change it. It is empty
            after an answer.

        Raises:
            ChatBusyError: A run is going or an approval is open.
            StoreError: The chat keeps no conversations, or they cannot be read.
            ValueError: No message has this id.
        """
        session = self._room.session
        part, title, message = await session._part_until(message_id)
        room = self._new_room(session.agent_name)
        room.acting = self
        await room.session._take_part(part, title)
        await self._go_to(room)
        return message

    async def close(self) -> None:
        """Stop the runs that no other window shows, without telling the agent."""
        self._watchers.clear()
        self._pages.clear()
        self._deafen()
        session = self._room.session
        rooms = {self._room, *self._of_agent.values()}
        rooms |= {
            room
            for room in self._rooms.of(session.conversations, session.user)
            if room.acting is self
        }
        self._rooms.leave(self._room, self)
        for room in rooms:
            if not room.windows:
                await room.session.close()
                self._rooms.leave(room, self)

    async def _start_new(self, agent_name: str) -> None:
        """Show a new conversation with an agent."""
        room = self._new_room(agent_name)
        try:
            await self._go_to(room)
        finally:
            # Also when whoever wanted it is given up, or a page failed
            if self._room is room:
                await room.session.new()

    def _new_room(self, agent_name: str) -> Room:
        """Make an empty conversation."""
        return self._rooms.add(self._new_session(agent_name), self._functions_id)

    def _new_session(self, agent_name: str) -> ChatSession:
        """Make a session that shares with the first one what does not depend on it."""
        first, session = self._first, self._make()
        # What an agent supports is asked once for a window
        session._seats = first._seats
        session.agent_name = agent_name
        session._hidden = first._hidden
        session.inspector = first.inspector
        # Who chose a model wants it for the next question too
        session._settings.restore(self._room.session.settings)
        return session

    async def _go_to(self, room: Room) -> None:
        """Show another conversation, and let the one before go on."""
        room.expected += 1
        is_given_up = False
        try:
            if room is not self._room and not self._room.is_deleted:
                leaving = [page.before_leaving for page in self._pages.values()]
                await asyncio.gather(*(leave() for leave in leaving if leave))
            await self._change_whole(room)
        except asyncio.CancelledError:
            is_given_up = True
            raise
        finally:
            room.expected -= 1
            if room.is_deleted and room is self._room and self._pages:
                # Another window has deleted it meanwhile
                try:
                    await self._start_new(room.session.agent_name)
                except Exception:
                    if not is_given_up:
                        raise
                    _log.exception("a window could not show a change")

    async def _change_whole(self, room: Room) -> None:
        """Change the conversation, and give up before that or after it.

        A window that gave up in the middle would hear of neither conversation.
        """
        work = start_for_caller(self._change_room(room))
        is_given_up = False
        while not work.done():
            try:
                await asyncio.wait({work})
            except asyncio.CancelledError:
                is_given_up = True
                if self._changer is not work:
                    # It still waits for its turn
                    work.cancel()
        if is_given_up:
            if not work.cancelled() and (error := work.exception()):
                _log.error("a window could not show a change", exc_info=error)
            raise asyncio.CancelledError
        work.result()

    async def _change_room(self, room: Room) -> None:  # noqa: C901
        """Take the items of the open conversation away, and show those of another one.

        After a page that failed, the change goes on, and its first error is raised at the
        end. The window would otherwise hear of no conversation any more. A page can also
        change the conversation itself when it hears of this change, which then ends.
        """
        failed: list[Exception] = []

        async def tell(change: str, *what: Any) -> None:
            try:
                await self._tell(change, *what)
            except Exception as error:  # noqa: BLE001 - a page of the application
                failed.append(error)

        async with self._in_turn():
            before = self._room
            if room is before:
                return
            self._changer = mine = asyncio.current_task()
            session = before.session
            if session.status != "running" and before.windows == [self]:
                # No run will send them, and the user may want them elsewhere
                self._carried += session.waiting
                session.waiting.clear()
            self._deafen()
            if self._watchers:
                self._leaving = list(session.items)
                try:
                    while self._leaving:
                        await tell("item_removed", self._leaving.pop())
                finally:
                    self._leaving = None
            if self._changer is not mine:
                if failed:
                    raise failed[0]
                return
            if not before.is_deleted:
                self._of_agent[session.agent_name] = before
            self._of_agent.pop(room.session.agent_name, None)
            self._room = room
            self._rooms.leave(before, self)
            if self._pages:
                self._listen()
                for item in list(room.session.items):
                    if self._changer is mine:
                        await tell("item_added", item)
                if self._changer is mine:
                    status, suggestions = room.session.status, room.session.suggestions
                    await tell("status_changed", status, suggestions)
        if failed:
            raise failed[0]


def _own_names(kind: type, fields: Iterable[str]) -> frozenset[str]:
    """List what a window has itself, and does not ask the open conversation for."""
    return frozenset({*vars(kind), *fields})


_OWN = _own_names(
    Window,
    (
        "keep_running",
        "goes_on",
        "_make",
        "_rooms",
        "_functions_id",
        "_first",
        "_functions",
        "_room",
        "_ear",
        "_watchers",
        "_pages",
        "_last_page",
        "_turn",
        "_holder",
        "_changer",
        "_of_agent",
        "_carried",
        "_leaving",
        "_statuses",
    ),
)
