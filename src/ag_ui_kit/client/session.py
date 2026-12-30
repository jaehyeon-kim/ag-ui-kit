"""One conversation with an agent: what is shown, what is sent and what waits for an answer."""

from __future__ import annotations

import asyncio
import inspect
import logging
import time
from collections import Counter
from collections.abc import (
    AsyncIterator,
    Awaitable,
    Callable,
    Coroutine,
    Iterable,
    Iterator,
    Mapping,
    Sequence,
)
from contextlib import (
    AbstractContextManager,
    asynccontextmanager,
    contextmanager,
    nullcontext,
    suppress,
)
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Any, Literal, Protocol, TypeGuard, TypeVar
from uuid import uuid4
from weakref import WeakKeyDictionary

import jsonpointer
from ag_ui.core import (
    ActivityDeltaEvent,
    ActivityMessage,
    ActivitySnapshotEvent,
    AssistantMessage,
    BaseEvent,
    Context,
    Interrupt,
    Message,
    MessagesSnapshotEvent,
    MultimodalInputCapabilities,
    ReasoningEndEvent,
    ReasoningMessage,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningMessageStartEvent,
    ReasoningStartEvent,
    ResumeEntry,
    RunAgentInput,
    RunErrorEvent,
    RunFinishedCancelledOutcome,
    RunFinishedEvent,
    RunFinishedSuccessOutcome,
    RunStartedEvent,
    StateDeltaEvent,
    StateSnapshotEvent,
    SubagentErrorEvent,
    SubagentFinishedEvent,
    SubagentFinishedSuspendedOutcome,
    SubagentStartedEvent,
    TextInputContent,
    TextMessageContentEvent,
    TextMessageEndEvent,
    Tool,
    ToolCall,
    ToolCallEndEvent,
    ToolCallResultEvent,
    ToolCallStartEvent,
    ToolMessage,
    UserMessage,
)

from ag_ui_kit.client import a2ui as interfaces
from ag_ui_kit.client import apps as pages
from ag_ui_kit.client import store as holds
from ag_ui_kit.client.a2ui import A2UI, Interfaces, UserAction
from ag_ui_kit.client.a2ui_values import InterfaceError
from ag_ui_kit.client.agent import Agent, HttpAgent
from ag_ui_kit.client.apps import Apps, Page
from ag_ui_kit.client.attachments import (
    Attachments,
    files_in,
    looks_like,
    read_file,
    to_part,
    type_of,
)
from ag_ui_kit.client.commands import Command, begun_name, by_name, split
from ag_ui_kit.client.errors import (
    AgentError,
    AgUiKitError,
    AttachmentError,
    ChatBusyError,
    NotSentError,
    PageError,
    PageStateError,
    StoreError,
    StreamError,
)
from ag_ui_kit.client.export import Export, Form, export_chat
from ag_ui_kit.client.failures import MarkReader, reason_of
from ag_ui_kit.client.function_calls import (
    ANSWER,
    CALL,
    AgentCalls,
    CardCall,
    error_message,
    ids_of_calls,
    write_messages,
)
from ag_ui_kit.client.inspector import InspectedTool, Inspector, text_of
from ag_ui_kit.client.interrupts import (
    APPROVE,
    CANCEL,
    DENY,
    SUBMIT,
    approval_card,
    approval_controls,
    drawn_controls,
    is_expired,
    resume_entry,
)
from ag_ui_kit.client.items import (
    ActivityItem,
    ApprovalItem,
    Attachment,
    Interaction,
    Item,
    MessageItem,
    NoticeItem,
    ReasoningItem,
    StateItem,
    SubagentItem,
    ToolGroup,
    ToolItem,
    WaitingMessage,
)
from ag_ui_kit.client.json_text import replace_halves, replace_texts
from ag_ui_kit.client.kept import Kept
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.client.media import Media
from ag_ui_kit.client.page_requests import context_of, state_of
from ag_ui_kit.client.question_cards import (
    draw_question,
    read_answer,
    tool_in,
    words_of,
)
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.run_state import RunState, error_of
from ag_ui_kit.client.saved import SavedChat, read_chat, write_chat
from ag_ui_kit.client.settings import Settings
from ag_ui_kit.client.store import Conversation, Store, short_title
from ag_ui_kit.client.tools import FrontendTool, as_text, parse_arguments, parse_result
from ag_ui_kit.client.usage import Usage, usage_of_run
from ag_ui_kit.config import (
    CAPABILITIES_TIMEOUT,
    DEFAULT_TITLE,
    MAX_FUNCTION_RUNS,
    MAX_PAGE_SIZE,
    MAX_SUBAGENT_DEPTH,
    MAX_TOOL_ROUNDS,
    PROTOCOL_VERSION,
)
from ag_ui_kit.models import Box, Card, Fields, Header, Text

_log = logging.getLogger("ag_ui_kit.client")

Agents = Mapping[str, str | Agent]
"""Several agents to choose from, by the name that the user sees."""

Status = Literal["idle", "running", "waiting"]
"""`idle` takes a message, `running` has a run going, `waiting` has an open approval."""

Suggestions = Sequence[str] | Callable[["ChatSession"], Any]
"""Messages to offer, or a function of the session that returns them after each run."""

SessionHeaders = Mapping[str, str] | Callable[["ChatSession"], Any]
"""Headers for the agent, or a function of the session that returns them before each request.
It may be async."""

ActionHandler = Callable[[Interaction, "ChatSession"], Any]
"""Runs when the user clicks a button. It may be async."""

MessageHandler = Callable[[MessageItem, "ChatSession"], Any]
"""Takes an answer that the user rated or chose an action for. It may be async."""

ErrorHandler = Callable[[Exception], Any]
"""Takes an error of a run, a front-end tool or a card. It may be async."""

UsageHandler = Callable[[Usage, "ChatSession"], Any]
"""Takes the tokens of a run that the agent reported. It may be async."""

_ANSWERS: dict[str, Literal["approved", "denied", "answered", "cancelled"]] = {
    APPROVE: "approved",
    DENY: "denied",
    SUBMIT: "answered",
    CANCEL: "cancelled",
}
_MISSING = object()
_SAVED_YET = 0.1
"""Seconds after which a page looks again whether the run has ended."""
# Pydantic AI keeps records for itself under these names, such as a change of its tools
_RECORDS = "pydantic_ai_"
_REASONING_EVENTS = (
    ReasoningStartEvent,
    ReasoningMessageStartEvent,
    ReasoningMessageContentEvent,
    ReasoningMessageEndEvent,
    ReasoningEndEvent,
)

ItemT = TypeVar("ItemT", bound=Item)


@dataclass(kw_only=True)
class _Seat:
    """One of the agents, with its conversation while another agent is chosen."""

    agent: Agent
    title: str = DEFAULT_TITLE
    is_started: bool = False
    starting: asyncio.Lock = field(default_factory=asyncio.Lock)
    takes_tools: bool = True
    tools: Sequence[Tool] = ()
    inputs: MultimodalInputCapabilities | None = None
    chat: SavedChat | None = None
    thread_id: str = ""
    revision: int = 0


@dataclass(kw_only=True)
class _Saved:
    """A conversation as the store has it."""

    agent: str
    revision: int
    chat: SavedChat


_SENDING: ContextVar[ChatSession | None] = ContextVar("sending", default=None)
"""The session that talks to an agent now. The sessions of a window share their agents."""


@contextmanager
def _sending(session: ChatSession) -> Iterator[None]:
    """Note whose request goes to the agent, for the function of its headers."""
    token = _SENDING.set(session)
    try:
        yield
    finally:
        _SENDING.reset(token)


_CHANGE: ContextVar[object | None] = ContextVar("change", default=None)
"""The change that the caller is a part of, see `ChatSession._in_change`."""


def _ask_headers(function: Callable[[ChatSession], Any], first: ChatSession) -> Any:
    """Call the function for the headers with the session that sends the request."""
    return function(_SENDING.get() or first)


class SessionListener(Protocol):
    """Hears of every change of a session, one at a time and in order."""

    async def item_added(self, item: Item) -> None:
        """Take an item that was added at the end.

        Args:
            item: The new item.
        """

    async def item_changed(self, item: Item) -> None:
        """Take an item that changed in place.

        Args:
            item: The item as it is now.
        """

    async def text_added(self, item: MessageItem | ReasoningItem, delta: str) -> None:
        """Take a piece of text that was added to a message or to reasoning.

        Args:
            item: The message or the reasoning, with the new text.
            delta: The piece that was added.
        """

    async def item_removed(self, item: Item) -> None:
        """Take an item that the agent removed.

        Args:
            item: The item, as it was last.
        """

    async def status_changed(self, status: Status, suggestions: list[str]) -> None:
        """Take a new status, with the messages to offer when it is idle.

        Args:
            status: What the session does now.
            suggestions: The messages to offer.
        """


class ChatSession:
    """One conversation with an agent.

    It posts the runs, keeps the messages and the state, runs front-end tools and asks for
    approvals. `items` is what a channel shows.

    Example:
        ```python
        session = ChatSession("http://127.0.0.1:8000/")
        await session.send("Which orders are late?")
        for item in session.items:
            print(item)
        ```
    """

    def __init__(
        self,
        agent: str | Agent | Agents,
        *,
        title: str | None = None,
        cards: ComponentRegistry | None = None,
        components: ComponentRegistry | None = None,
        tools: Iterable[FrontendTool] = (),
        suggestions: Suggestions = (),
        context: Mapping[str, Any] | None = None,
        actions: Mapping[str, ActionHandler] | None = None,
        state: Any = None,
        headers: SessionHeaders | None = None,
        settings: Card | None = None,
        forwarded_props: Mapping[str, Any] | None = None,
        labels: Labels | None = None,
        message_actions: Mapping[str, MessageHandler] | None = None,
        on_rating: MessageHandler | None = None,
        on_error: ErrorHandler | None = None,
        on_usage: UsageHandler | None = None,
        show_usage: bool = False,
        conversations: Store | None = None,
        user: str = "",
        attachments: Attachments | None = None,
        commands: Iterable[Command] = (),
        a2ui: A2UI | None = None,
        apps: Apps | None = None,
        media: Media | None = None,
        inspector: bool = False,
    ) -> None:
        """Prepare a conversation. Nothing is sent before the first message.

        Args:
            agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`. For
                several agents to choose from, a mapping of a name and an agent, which
                starts with the first one.
            title: Title of the chat. Without it, the name of the chosen agent, or the name
                that a single agent's capabilities give.
            cards: Functions that turn a result, a state or an activity into a card.
            components: Functions that draw with the toolkit of one channel instead.
            tools: Front-end tools the agent may call.
            suggestions: Messages to offer, or a function of the session that returns them
                after each run. The chat does not wait for an async one.
            context: What the agent should know, as a description and a value, or a function
                that returns the value at each run.
            actions: Functions of an interaction and the session, by the id of the button
                that starts them. A click without one sends the value or label of the button
                as the user's message.
            state: The shared state the conversation starts from.
            headers: Headers for every request to an address, such as an authorization, or a
                function of the session that returns them, sync or async. It is called before
                each request, so each user can have a token of their own. With several agents,
                each address gets them.
            settings: A card of lists and boxes, such as one for the model, that the user
                opens beside the message box. The agent gets the values with each run, in
                `forwarded_props` by the id of the box.
            forwarded_props: Values that the agent gets with each run, in the field of AG-UI
                with this name. The user does not see them.
            labels: The texts of the interface, for another language.
            message_actions: Functions of an answer and the session, by the label of the
                button that each answer shows for them.
            on_rating: Takes an answer that the user rated good or bad, with the session.
                Without it, no rating is asked for.
            on_error: Takes each error of a run, a front-end tool or a card, for example to
                report it.
            on_usage: Takes the tokens of each run that the agent reports, with the session,
                for example to count them for each user.
            show_usage: Whether a line below each answer says how many tokens it took.
            conversations: Where to keep the conversation and the earlier ones. Without
                it, nothing is kept.
            user: Whose conversations these are. A session sees no others.
            attachments: Which files the user may send. Without it, none.
            commands: What the user can start with a slash in the message box.
            a2ui: Lets the agent draw interfaces such as forms and tables. Without it, what
                the agent sends for them is shown as any other activity or result.
            apps: Shows pages of the agent, which are MCP Apps or HTML. Without it, what the
                agent sends for them is shown as any other activity.
            media: From which servers pictures in the terminal and the images of a map
                come. Without it, from none.
            inspector: Whether to keep the events of the last runs, and to show them with
                the tools and the state. It is for the one who builds the agent.

        Raises:
            ValueError: `headers` is given without an address, `settings` has a button, a
                password, no box or a box without a value that it needs, two tools or commands
                have the same name, or `agent` is a mapping without an agent.
        """
        agents = dict(agent) if isinstance(agent, Mapping) else {"": agent}
        if not agents:
            raise ValueError("`agent` is a mapping without an agent")
        if headers and not any(isinstance(entry, str) for entry in agents.values()):
            raise ValueError(
                "`headers` needs the agent as an address. Give them to the agent"
            )
        self._seats = {
            name: _Seat(
                agent=HttpAgent(
                    entry,
                    headers=partial(_ask_headers, headers, self)
                    if callable(headers)
                    else headers,
                )
                if isinstance(entry, str)
                else entry,
                title=title or name or DEFAULT_TITLE,
            )
            for name, entry in agents.items()
        }
        self.agent_names = list(agents) if isinstance(agent, Mapping) else []
        """The names of the agents that the user chooses from, empty with a single agent."""
        self.agent_name = next(iter(agents))
        """The name of the chosen agent, empty with a single agent."""
        self._has_title = title is not None or isinstance(agent, Mapping)
        self.cards = cards or ComponentRegistry()
        self.components = components or ComponentRegistry()
        self._tools: dict[str, FrontendTool] = {}
        for tool in tools:
            if tool.name in self._tools:
                raise ValueError(f"two front-end tools are named {tool.name!r}")
            self._tools[tool.name] = tool
        self.a2ui = a2ui
        """What the agent may draw, or None for nothing."""
        if a2ui is not None and a2ui.tool:
            if interfaces.TOOL_NAME in self._tools:
                raise ValueError(
                    f"two front-end tools are named {interfaces.TOOL_NAME!r}"
                )
            self._tools[interfaces.TOOL_NAME] = self._drawing_tool()
        # The tools of the kit itself, whose calls are hidden below what they show
        self._drawing = {
            name
            for name, option in ((interfaces.TOOL_NAME, a2ui), (pages.TOOL_NAME, apps))
            if option is not None and option.tool
        }
        # The interfaces by the item that shows them, and those of the present turn
        self._interfaces: dict[str, Interfaces] = {}
        self._painted: list[str] = []
        # The cards that the agent drew for its open questions, by the id of the question,
        # and what a file holds of the answers, by the id of the interrupt
        self._question_cards: dict[str, Interfaces] = {}
        self._kept_answers: dict[str, dict[str, Any]] = {}
        # What the chat says about an answer that it refused, by the id of the question
        self._refusals: dict[str, NoticeItem] = {}
        # The Python functions that the agent calls, and the items that got an answer of it
        self._agent_calls = AgentCalls(a2ui.catalog if a2ui is not None else None)
        self._settled: set[str] = set()
        self.apps = apps
        """Which pages of the agent are shown, or None for none."""
        if apps is not None and apps.tool:
            if pages.TOOL_NAME in self._tools:
                raise ValueError(f"two front-end tools are named {pages.TOOL_NAME!r}")
            self._tools[pages.TOOL_NAME] = self._page_tool()
        self.media = media or Media()
        """From which servers pictures and the images of a map come."""
        self.inspector = Inspector() if inspector else None
        """The events of the last runs, or None when nobody asked for them."""
        # The messages with a password, each with what a file may hold in its place
        self._hidden: dict[str, str] = {}
        if self.inspector is not None:
            self.inspector.hidden = self._hidden
        self._commands = by_name(commands)
        self._settings = Settings(settings, forwarded_props)
        self.attachments = attachments
        """Which files the user may send, or None for no files."""
        self._suggest = suggestions
        self._suggesting: asyncio.Task[None] | None = None
        self._context = dict(context or {})
        self._actions = dict(actions or {})
        self.labels = labels or Labels()
        """The texts of the interface."""
        self.message_actions = dict(message_actions or {})
        """The functions of the application for an answer, by label."""
        self.on_rating = on_rating
        """Takes a rated answer. None hides the rating."""
        self._on_error = on_error
        self._on_usage = on_usage
        self.show_usage = show_usage
        """Whether a line below each answer says how many tokens it took."""
        self.conversations = conversations
        """Where the conversation is kept, or None."""
        self.user = user
        """Whose conversations the session sees."""
        # Copies, because an application gives the same value to the chat of each user, an
        # agent may change it in place, and a new conversation starts from it
        self._first_state = replace_halves(deepcopy(state))
        self._run_state = RunState(state=deepcopy(self._first_state))

        self.thread_id = str(uuid4())
        """The AG-UI thread, one for each conversation."""
        self.items: list[Item] = []
        """What the chat shows, from top to bottom."""
        self.status: Status = "idle"
        self.suggestions: list[str] = []
        """The messages to offer now, empty while a run goes."""
        self.waiting: list[WaitingMessage] = []
        """The messages that go out when the run ends, from the first to the last. After a run
        that failed or was stopped they stay here, see `take_waiting`."""
        self._ended_well = False
        self._goes_on = False
        self._is_closed = False
        self._listeners: list[SessionListener] = []
        self._task: asyncio.Task[None] | None = None
        # The run while it tells the listeners something, and whether it ends after that
        self._telling: asyncio.Task[None] | None = None
        self._ends_after_telling = False
        # What must not stay half done, such as saving a run that ended
        self._endings: set[asyncio.Task[None]] = set()
        # Whether steps were taken whose end is not in `_endings` yet
        self._is_unended = False
        # Whether a run is over, and is saved before the status says so
        self._is_ending = False
        # Set when a run starts, when the status changes and when the session closes
        self._turned = asyncio.Event()
        # How often the user pressed Stop, which an answer that waits looks at
        self._stops = 0
        # How often the agent or a front-end tool went to work
        self._runs = 0
        # What a stopped run says, when it was not the user who stopped it
        self._stop_note = ""
        # The run that is going, which each item that it brings keeps
        self._run_id = ""
        # What a conversation is called that goes on from another one
        self._first_title = ""
        self._inside: Callable[[], AbstractContextManager[Any]] = nullcontext
        """What the functions of the application run in. A page sets it, so that a front-end
        tool or `on_error` can use its toolkit."""
        self._shown_as: Callable[[], ChatSession] = lambda: self
        """What the functions of the application get as the session. A `Window` gives itself,
        so that a button can open another conversation."""
        # Lets the pages of a channel save their work before another conversation is shown
        self._page_contexts: dict[str, str] = {}
        # The apps that the user does not want to tell the agent anything
        self._quiet_pages: set[str] = set()
        self._late_saves: set[asyncio.Task[None]] = set()
        self.usage = Usage()
        """The tokens that the conversation took, as far as the agent reports them."""
        self._usage_before = Usage()
        # The tokens since the last message of the user, and the id of that message
        self._usage_of_turn = ("", Usage())
        # Two answers of the user are taken one after the other
        self._answering = asyncio.Lock()
        # Small changes between two runs and answers go one after the other
        self._changing = asyncio.Lock()
        self._current_change: object | None = None
        # Whether something changed since a run last wrote the file
        self._has_late_change = False
        # What each open or answered question came from, with the values of its form
        self._interrupts: dict[str, Interrupt] = {}
        self._calls: dict[str, tuple[ToolCall, ApprovalItem]] = {}
        self._answers: dict[str, ResumeEntry] = {}
        # The answers that no run took yet
        self._unsent: list[ResumeEntry] = []
        # The questions whose answers no run took so far
        self._answered: list[ApprovalItem] = []
        # How often another conversation, or a newer state of this one, was shown
        self._fills = 0
        # The answers that the last run took, which a retry of it sends again
        self._resume: list[ResumeEntry] = []
        self._sent = 0
        # The reasoning that each span and message belongs to, and when it started
        self._thoughts: dict[str, ReasoningItem] = {}
        # Calls that only ask about another call, which the chat does not show
        self._hidden_calls: set[str] = set()
        self._thought_since: dict[str, float] = {}
        self._open_spans: set[str] = set()
        # The items of the sub-agents, and those that the last run left waiting
        self._subagents: dict[str, SubagentItem] = {}
        self._suspended: set[str] = set()
        # What the file holds of the conversation, 0 before it was saved
        self._revision = 0
        self._saving = asyncio.Lock()
        # Another program saved the conversation in between
        self._is_behind = False
        # What the listeners heard last
        self._told_status: Status = "idle"
        # A button of a card runs a function, and no run of the agent
        self._is_in_card_call = False
        self._is_unsaved = False
        # Questions of an earlier visit, which the agent may have forgotten
        self._reopened: set[str] = set()
        self._is_refused = False

    @property
    def agent(self) -> Agent:
        """The agent that the chat talks to."""
        return self._seats[self.agent_name].agent

    @agent.setter
    def agent(self, agent: Agent) -> None:
        self._seats[self.agent_name].agent = agent

    @property
    def title(self) -> str:
        """The title of the chat."""
        return self._seats[self.agent_name].title

    @title.setter
    def title(self, title: str) -> None:
        self._seats[self.agent_name].title = title

    @property
    def state(self) -> Any:
        """The shared state as the last event left it."""
        return self._run_state.state

    @property
    def messages(self) -> list[Message]:
        """The messages of the conversation, as AG-UI holds them."""
        return self._run_state.messages

    def add_listener(self, listener: SessionListener) -> None:
        """Tell a listener about every change from now on.

        Args:
            listener: The listener. Its methods are awaited one after the other.
        """
        self._listeners.append(listener)

    def remove_listener(self, listener: SessionListener) -> None:
        """Stop telling a listener.

        Args:
            listener: The listener. One that was never added is ignored.
        """
        if listener in self._listeners:
            self._listeners.remove(listener)

    async def start(self) -> None:
        """Ask the agent for its capabilities and work out the first suggestions.

        `send` does this when it was not done before.
        """
        seat = self._seats[self.agent_name]
        async with seat.starting:
            if seat.is_started:
                return
            await self._show_state()
            await self._take_capabilities(seat)
        if self.status == "idle":
            await self._set_status("idle")

    async def _take_capabilities(self, seat: _Seat) -> None:
        """Ask an agent what it is called and what it supports, once."""
        seat.is_started = True
        try:
            async with asyncio.timeout(CAPABILITIES_TIMEOUT):
                with _sending(self):
                    capabilities = await seat.agent.get_capabilities()
        except TimeoutError:
            _log.warning(
                "the agent did not say within %g seconds what it supports, so the chat "
                "goes on without that",
                CAPABILITIES_TIMEOUT,
            )
            return
        except asyncio.CancelledError:
            seat.is_started = False
            raise
        except Exception:  # noqa: BLE001 - an agent of the application
            _log.exception(
                "the agent could not say what it supports, so the chat goes on without that"
            )
            return
        if capabilities is not None:
            identity = capabilities.identity
            if not self._has_title and identity and identity.name:
                seat.title = identity.name
            tools = capabilities.tools
            seat.tools = (tools.items if tools else None) or ()
            if self._tools and tools and tools.client_provided is False:
                _log.warning(
                    "the agent takes no front-end tools, so %s are not sent",
                    ", ".join(self._tools),
                )
                seat.takes_tools = False
            if capabilities.multimodal is not None:
                seat.inputs = capabilities.multimodal.input

    async def send(self, text: str, attachments: Iterable[Attachment] = ()) -> None:
        """Send a message of the user and follow the run until it ends or asks something.

        Args:
            text: The message. An empty one is not sent, unless it has files.
            attachments: The files that go with it.

        Raises:
            AttachmentError: A file breaks a limit of `attachments`.
            ChatBusyError: A run is going or an approval is open.
        """
        text, files = replace_halves(text), tuple(attachments)
        if text.strip() or files:
            await self._check_files(files)
            await self._after_change()
            self._check_idle()
            await self._work(self._say(text, files))
            await self._send_waiting()

    async def enter(self, text: str, attachments: Iterable[Attachment] = ()) -> bool:
        """Take what the user typed into the message box: a command or a message.

        A message during a run waits for its end, as with `send_later`. A command runs at
        once, and a text that it returns goes on as the message.

        Args:
            text: What the user typed. A slash with a name that no command has is a message.
            attachments: The files that go with it.

        Returns:
            Whether a message was sent or waits. After a command without a message, the
            channel puts the files back into its message box.

        Raises:
            NotSentError: The command failed or cannot run now, or a file is refused. The
                channel puts the text and the files back, and shows the error.
            AgUiKitError: The message was taken and could not be sent. It is in the chat or
                in `waiting`, so the channel puts nothing back.
        """
        found = split(text)
        command = self._commands.get(found[0]) if found else None
        if command is not None and found is not None:
            try:
                answer = await _call(command.run, found[1], self._shown_as())
            except NotSentError:
                raise
            except AgUiKitError as error:
                raise NotSentError(str(error)) from error
            except Exception as error:
                _log.exception("the command /%s failed", command.name)
                await self.report(error)
                failed = fill(self.labels.command_failed, name=command.name)
                raise NotSentError(failed) from error
            if not answer:
                return False
            text = str(answer)
        files = tuple(attachments)
        await self.send_later(text, files)
        return bool(text.strip() or files)

    def find_commands(self, text: str) -> list[Command]:
        """List the commands to offer for what is in the message box.

        Args:
            text: What the user has typed so far.

        Returns:
            The commands whose name begins with the text after a slash, all of them for the
            slash alone. None once a space follows the name, or for any other text.
        """
        begun = begun_name(text)
        if begun is None:
            return []
        return [
            command
            for name, command in self._commands.items()
            if name.lower().startswith(begun.lower())
        ]

    def file_refusal(
        self, name: str, media_type: str | None, size: int, *, count: int = 1
    ) -> str:
        """Say why a file cannot be sent, before it is read.

        Args:
            name: The name of the file.
            media_type: Its type, as the browser says, or None to go by the name.
            size: Its size in bytes.
            count: How many files the message has with this one.

        Returns:
            A sentence for the user, or an empty text for a file that can be sent.
        """
        if self.attachments is None:
            return self.labels.files_unsupported
        return self.attachments.refusal(
            name,
            type_of(name, media_type),
            size,
            count=count,
            inputs=self._seats[self.agent_name].inputs,
            labels=self.labels,
        )

    @property
    def takes_files(self) -> bool:
        """Whether the user may send files, and the agent does not refuse all of them."""
        inputs = self._seats[self.agent_name].inputs
        return self.attachments is not None and self.attachments.are_taken(inputs)

    def attach(
        self, name: str, data: bytes, media_type: str | None = None, *, count: int = 1
    ) -> Attachment:
        """Check a file that the user chose, for `send`.

        Args:
            name: The name of the file.
            data: Its content.
            media_type: Its type, as the browser says, or None to go by the name.
            count: How many files the message has with this one.

        Returns:
            The file.

        Raises:
            AttachmentError: The file cannot be sent. The message says why.
        """
        file = Attachment(name=name, media_type=type_of(name, media_type), data=data)
        self._check_file(file, count)
        return file

    async def attach_path(self, path: str | Path, *, count: int = 1) -> Attachment:
        """Read a file of this computer, for `send`.

        Args:
            path: The file. `~` is the folder of the user.
            count: How many files the message has with this one.

        Returns:
            The file.

        Raises:
            AttachmentError: The file cannot be read or sent. The message says why.
        """
        if self.attachments is None:
            raise AttachmentError(self.labels.files_unsupported)
        await self.start()
        try:
            place = Path(path).expanduser()
        except RuntimeError as error:
            # `~name` for a user that does not exist
            text = fill(self.labels.file_unreadable, name=str(path))
            raise AttachmentError(text) from error
        file = await asyncio.to_thread(read_file, place, self.attachments, self.labels)
        self._check_file(file, count)
        return file

    async def _check_files(self, files: Sequence[Attachment]) -> None:
        """Raise an error for the first file that breaks a limit."""
        if files:
            # What the agent takes is known from then on
            await self.start()
        for count, file in enumerate(files, start=1):
            self._check_file(file, count)

    def _check_file(self, file: Attachment, count: int) -> None:
        """Raise an error when a file breaks a limit, or is not of its type."""
        reason = self.file_refusal(file.name, file.media_type, file.size, count=count)
        if not reason and not looks_like(file.media_type, file.data):
            reason = fill(self.labels.file_damaged, name=file.name)
        if reason:
            raise AttachmentError(reason)

    async def send_later(
        self, text: str, attachments: Iterable[Attachment] = ()
    ) -> None:
        """Send a message once the run that is going has ended, or at once without a run.

        It stays in `waiting` until it is in the chat. When the run fails or is stopped, or
        another window has a run in this conversation, it is not sent and still waits.

        Args:
            text: The message. An empty one is not kept, unless it has files.
            attachments: The files that go with it.

        Raises:
            AttachmentError: A file breaks a limit of `attachments`.
            ChatBusyError: Another window has a run in this conversation.
        """
        text, files = replace_halves(text), tuple(attachments)
        if not text.strip() and not files:
            return
        await self._check_files(files)
        await self._after_change()
        self.waiting.append(
            WaitingMessage(id=str(uuid4()), text=text, attachments=files)
        )
        if self.status == "idle":
            self._goes_on = True
            await self._send_waiting()
        else:
            await self._tell_status()

    async def take_back(self, message_id: str) -> WaitingMessage:
        """Take a message out of `waiting`, to change it or not to send it.

        Args:
            message_id: The message, from `waiting`.

        Returns:
            The message, for a message box in which the user changes it.

        Raises:
            ValueError: No message with this id waits, because it was sent or taken back.
        """
        for message in self.waiting:
            if message.id == message_id:
                self.waiting.remove(message)
                await self._tell_status()
                return message
        raise ValueError("this message does not wait any more")

    def take_waiting(self) -> WaitingMessage:
        """Empty `waiting` and return its messages as one, for the message box of a channel.

        A channel calls it when the session is idle and messages still wait, which is after
        a run that failed or was stopped. It also calls it when `thread_id` has changed,
        because the messages were meant for the conversation before, and otherwise go to the
        agent of the new one.

        Returns:
            The texts, with an empty line between two of them, and all files.
        """
        texts = [message.text for message in self.waiting if message.text.strip()]
        files = tuple(file for message in self.waiting for file in message.attachments)
        self.waiting.clear()
        return WaitingMessage(id="", text="\n\n".join(texts), attachments=files)

    def can_edit(self, item: Item) -> bool:
        """Tell whether an item is a message that the user can change now.

        Args:
            item: An item of the chat.

        Returns:
            True for a message of the user while no run goes on.
        """
        return (
            isinstance(item, MessageItem)
            and item.role == "user"
            and not item.subagent
            and not item.pressed
            and self.status == "idle"
        )

    async def edit(self, message_id: str, text: str) -> None:
        """Change a message of the user and run again from there.

        All that followed it is taken away. The shared state stays as it is, and what a tool
        did is not undone.

        Args:
            message_id: The message.
            text: The new text. An empty one changes nothing.

        Raises:
            ChatBusyError: A run is going or an approval is open.
            ValueError: No message of the user has this id.
        """
        if not text.strip():
            return
        await self._after_change()
        self._check_idle()
        self._user_message(message_id)
        await self._work(self._say_again(message_id, text))
        await self._send_waiting()

    async def _send_waiting(self) -> None:
        """Send the messages of the user that wait, one after the other."""
        while self._goes_on:
            self._goes_on = False
            if self.waiting:
                first = self.waiting[0]
                await self._work(self._say(first.text, first.attachments, first))
            else:
                # The user took the last one back meanwhile
                await self._set_status("idle")

    def can_act_on(self, item: Item) -> bool:
        """Tell whether an item is an answer that the user can copy, rate or ask for again.

        Args:
            item: An item of the chat.

        Returns:
            True for a complete answer while no run goes on. The text of a sub-agent is
            not an answer.
        """
        return (
            isinstance(item, MessageItem)
            and item.role == "assistant"
            and not item.subagent
            and item.done
            and self.status == "idle"
        )

    def tool_groups(self) -> list[ToolGroup]:
        """List the tool calls that a channel shows as one line.

        A group is two or more calls in a row by the same agent or sub-agent. A call with a
        card or a component of the application, and one that waits for the user or was
        denied, stands on its own.

        Returns:
            The groups, from top to bottom.
        """
        groups: list[list[ToolItem]] = []
        going_on: dict[str, list[ToolItem]] = {}
        for item in self.items:
            if (
                isinstance(item, ToolItem)
                and item.status not in ("waiting", "denied")
                and self.cards.find("tool", item.name) is None
                and self.components.find("tool", item.name) is None
            ):
                if item.subagent not in going_on:
                    groups.append(going_on.setdefault(item.subagent, []))
                going_on[item.subagent].append(item)
            else:
                going_on.pop(item.subagent, None)
        return [ToolGroup(items=group) for group in groups if len(group) > 1]

    async def regenerate(self, message_id: str | None = None) -> None:
        """Ask for an answer again. The old one and all that followed it are taken away.

        The shared state stays as it is, and what a tool did is not undone.

        Args:
            message_id: The answer. Without it, the last one.

        Raises:
            ChatBusyError: A run is going or an approval is open.
            ValueError: No message of the user stands before the answer.
        """
        await self._after_change()
        self._check_idle()
        self._asked_before(message_id)
        await self._work(self._answer_again(message_id))
        await self._send_waiting()

    async def retry(self) -> None:
        """Start the run again that ended with an error.

        What the run did before the error stays, so a tool that has its result is not called
        a second time.

        Raises:
            ChatBusyError: A run is going or an approval is open.
            ValueError: The last run did not end with an error.
        """
        await self._after_change()
        self._check_idle()
        if not self._broken_runs():
            raise ValueError("the last run did not end with an error")
        await self._work(self._try_again())
        await self._send_waiting()

    async def rate(
        self, message_id: str, rating: Literal["up", "down"] | None, comment: str = ""
    ) -> None:
        """Keep what the user thinks of an answer, and tell the application.

        Args:
            message_id: The answer.
            rating: `up` for a good one, `down` for a bad one, None to take it back.
            comment: What the user writes about it.

        Raises:
            ChatBusyError: Another window has a run in this conversation.
            ValueError: No answer has this id.
        """
        async with self._newest():
            item = self._answer_of(message_id)
            item.rating = rating
            comment = replace_halves(comment).strip()
            item.comment = comment if rating is not None else ""
            await self._change(item)
        if self.on_rating is not None:
            await _call(self.on_rating, item, self._shown_as())

    async def run_message_action(self, label: str, message_id: str) -> None:
        """Run a function of the application for an answer.

        Args:
            label: The label of the button, as in `message_actions`.
            message_id: The answer.

        Raises:
            ValueError: No answer has this id, or no action has this label.
        """
        action = self.message_actions.get(label)
        if action is None:
            raise ValueError(f"no action for an answer has the label {label!r}")
        await _call(action, self._answer_of(message_id), self._shown_as())

    async def stop(self) -> None:
        """Stop the run that is going, or cancel the approvals that are open.

        AG-UI wants an answer to every interrupt, so cancelled approvals go to the agent,
        which may then say something about them.
        """
        self._stops += 1
        if await self._cancel_task() or self._is_inside():
            return
        await self._after_change()
        if (
            self.status == "running"
            and not (self._is_unended or self._is_ending)
            and not self._answering.locked()
        ):
            # A conversation opens, and its questions are not those of a run
            return
        async with self._answering:
            while self.status == "running" and not self._is_closed:
                # The answer that was taken meanwhile, or a message that waited, has
                # started the next run
                if await self._cancel_task():
                    return
                await self._until_turned()
            async with self._in_change():
                if self.status != "waiting" or not await self._can_answer():
                    return
                questions = self._open_approvals()
                try:
                    for item in questions:
                        await self._answer(item, "cancelled", {})
                except BaseException:
                    await self._to_the_end(self._reopen(questions))
                    raise
        await self._continue()

    async def _stop_alone(self) -> None:
        """Stop a run that nobody has looked at for a long time, and say so."""
        self._stop_note = self.labels.stopped_alone
        await self.stop()

    async def _cancel_task(self) -> bool:
        """Cancel the run that is going, and return whether there was one."""
        task = self._task
        if task is None or task.done():
            return False
        await self._cancel(task)
        await asyncio.wait({task})
        return True

    async def _cancel(self, task: asyncio.Task[None]) -> None:
        """Cancel a run, once all listeners know of the change that it tells them now.

        A page would otherwise miss an item for good. A listener that hangs gets a second.
        """
        if self._telling is not task or acts_for(task):
            task.cancel()
            return
        self._ends_after_telling = True
        try:
            await asyncio.wait({task}, timeout=1)
        finally:
            # Also when whoever stops it is given up
            if self._ends_after_telling:
                self._ends_after_telling = False
                task.cancel()

    def _holds(self, item: Item) -> bool:
        return any(one is item for one in self.items)

    async def _tell(
        self,
        change: Literal["item_added", "item_changed", "item_removed"],
        item: Item,
    ) -> None:
        """Tell the listeners what became of an item."""
        task = asyncio.current_task()
        is_first = task is not None and task is self._task and self._telling is None
        if is_first:
            self._telling = task
        try:
            # A listener can start another conversation, whose items the next one knows
            await tell_all(
                (
                    one
                    for one in tuple(self._listeners)
                    if change == "item_removed" or self._holds(item)
                ),
                change,
                item,
            )
        finally:
            if is_first:
                self._telling = None
                if self._ends_after_telling:
                    self._ends_after_telling = False
                    raise asyncio.CancelledError

    async def interact(self, interaction: Interaction) -> None:  # noqa: C901
        """Take what the user did with a widget.

        An answer to a question whose run is still being saved waits for the end of the run.

        Args:
            interaction: The item, the widget and the values of its card.

        Raises:
            ChatBusyError: A run is going, or an approval is open and this is not its answer.
        """
        item = next((i for i in self.items if i.id == interaction.item_id), None)
        interaction = replace(
            interaction,
            value=replace_halves(interaction.value),
            values=replace_halves(interaction.values),
        )
        answer = _ANSWERS.get(interaction.widget_id)
        if isinstance(item, ApprovalItem) and (
            answer is not None
            or item.id in self._question_cards
            # A second click can come once the card of the agent is gone
            or interaction.widget_id.startswith(interfaces.WIDGET_PREFIX)
        ):
            if self._is_inside():
                # The run waits for what called this, so neither would end
                self._check_not_running()
            # Both can change while another answer holds the lock
            stops, thread_id = self._stops, self.thread_id
            async with self._answering:
                await self._until_no_run(item, stops, thread_id)
                async with self._in_change():
                    if (
                        self.status != "waiting"
                        or item.status != "open"
                        or not self._is_as_clicked(stops, thread_id)
                        or not await self._can_answer()
                    ):
                        return
                    item = self._find(ApprovalItem, interaction.item_id)
                    if item is not None and item.status == "open":
                        drawn = self._question_cards.get(item.id)
                        try:
                            if drawn is not None and answer != "cancelled":
                                await self._press_question(item, drawn, interaction)
                            elif answer is not None:
                                await self._answer(item, answer, interaction.values)
                        except BaseException:
                            # No run takes this answer, so a later one must not find it
                            await self._to_the_end(self._reopen([item]))
                            raise
                    if self._open_approvals():
                        try:
                            await self._save()
                        finally:
                            self._release()
                        await self._tell_status()
                        return
            await self._continue()
            return
        await self._after_change()
        self._check_idle()
        is_interface = interaction.item_id in self._interfaces
        if is_interface:
            await self._read_newer()
            self._check_idle()
        # A newer state of the conversation has items of its own
        item = next((i for i in self.items if i.id == interaction.item_id), None)
        if is_interface:
            # Before the actions of the application, whose names an agent must not reach
            if item is not None and item.id in self._interfaces:
                await self._use_interface(item, interaction)
            return
        handler = self._actions.get(interaction.widget_id)
        if handler is not None:
            await _call(handler, interaction, self._shown_as())
            return
        text = interaction.value
        if text is None:
            text = _label_of(item, interaction.widget_id)
        if text is not None:
            await self.send(as_text(text))

    async def set_state(self, state: Any) -> None:
        """Replace the shared state, which the agent receives with the next run.

        Args:
            state: The new state, any JSON value.

        Raises:
            ChatBusyError: Another window has a run in this conversation.
        """
        async with self._newest():
            self._run_state.state = replace_halves(state)
            await self._show_state()

    @property
    def has_settings(self) -> bool:
        """Whether the application gave a card of settings."""
        return self._settings.card is not None

    def settings_card(self) -> tuple[Card, Kept]:
        """Return the settings as a channel draws them.

        Returns:
            The card with a button that saves it, and the present values for its boxes.
        """
        return self._settings.drawn(self.labels)

    def settings_summary(self) -> str:
        """Say in a few words what is chosen, such as "Fast · Short answers".

        Returns:
            The words, empty when nothing is chosen.
        """
        return self._settings.summary()

    @property
    def settings(self) -> dict[str, Any]:
        """What the user chose in the settings, by the id of the box."""
        return deepcopy(self._settings.values)

    async def set_settings(self, values: Mapping[str, Any]) -> None:
        """Change the settings, which the agent gets with the next run.

        A new conversation starts with the settings of the one before it.

        Args:
            values: The new values, by the id of the box. The others stay.

        Raises:
            ChatBusyError: Another window has a run in this conversation.
            ValueError: `settings` has no such box, or the box does not take the value. Then
                none of them changes.
        """
        async with self._newest():
            self._settings.take(replace_halves(dict(values)), self.labels)
        await self._tell_status()

    async def list_conversations(
        self, *, limit: int | None = None, search: str = ""
    ) -> list[Conversation]:
        """List the conversations of the user: the pinned ones, then the latest change first.

        A conversation is in the list from its first message on.

        Args:
            limit: How many to return at most. None returns all.
            search: Words that the title or a message has to hold. An empty text finds all.

        Returns:
            The conversations, with what each of them does now. It is empty for a session
            that keeps none.

        Raises:
            StoreError: The file cannot be read.
        """
        store = self.conversations
        if store is None:
            return []
        search = replace_halves(search)
        found = await asyncio.to_thread(
            store.list_conversations, self.user, limit=limit, search=search
        )
        return [
            replace(entry, status="running")
            if holds.is_held(store, self.user, entry.id)
            else entry
            for entry in found
        ]

    async def choose_agent(self, name: str) -> None:
        """Talk to another agent, and go on with the conversation that it had.

        Each agent has a conversation, a state and a thread of its own, and the chat sends it
        nothing of the others.

        Args:
            name: The agent, from `agent_names`.

        Raises:
            ChatBusyError: A run is going.
            ValueError: No agent has this name.
        """
        await self._before_leaving()
        self._check_not_running()
        if name not in self.agent_names:
            raise ValueError(f"no agent is named {name!r}")
        if name != self.agent_name:
            self._leave_for(name)
            seat = self._seats[name]
            if seat.chat is None:
                await self.new()
            else:
                await self._switch(seat.chat, seat.thread_id, seat.revision)

    def _leave_for(self, name: str) -> None:
        """Keep the conversation of the agent for later, and take another agent."""
        seat = self._seats[self.agent_name]
        seat.chat, seat.thread_id = self._chat(), self.thread_id
        seat.revision = self._revision
        self.agent_name = name

    async def new(self) -> None:
        """Start another conversation, with the state that the session started from.

        Raises:
            ChatBusyError: A run is going.
        """
        await self._before_leaving()
        self._check_not_running()
        # Who chose a model wants it for the next question too
        chat = SavedChat(state=deepcopy(self._first_state), settings=self.settings)
        await self._switch(chat)

    async def open(self, conversation_id: str) -> None:
        """Go on with an earlier conversation of the user, and with its agent.

        A question that the agent still waits for is open again. One whose time has passed
        shows that it expired.

        Args:
            conversation_id: The conversation, as `list_conversations` names it.

        Raises:
            ChatBusyError: A run is going.
            StoreError: The user has no such conversation, it cannot be read, or its agent
                is not one of `agent_names`.
        """
        await self._before_leaving()
        self._check_not_running()
        saved = await self._read_saved(conversation_id)
        # A run may have started while the file was read, or the user answers a question
        await self._after_change()
        self._check_not_running()
        if saved.agent != self.agent_name:
            self._leave_for(saved.agent)
        await self._switch(saved.chat, conversation_id, saved.revision)

    async def _read_saved(self, conversation_id: str) -> _Saved:
        """Read a conversation of the user, with the name of its agent."""
        store = self._store()
        entry = await asyncio.to_thread(store.find, self.user, conversation_id)
        # A chat that had a single agent before has no name for it
        name = entry.agent or next(iter(self._seats))
        if name not in self._seats:
            raise StoreError(
                f"the conversation belongs to the agent {name!r}, which is not here"
            )
        found = await asyncio.to_thread(store.load, self.user, conversation_id)
        assert found is not None, "every saved conversation has a revision above 0"
        revision, content = found
        return _Saved(agent=name, revision=revision, chat=read_chat(content))

    async def _look_again(self) -> None:
        """Show what another program added to the conversation since it was read."""
        fills = self._fills
        async with self._in_change():
            if self.status == "running" or not self._revision:
                return
            before: Status = self.status
            self.status = "running"
            try:
                self._hold()
                await self._catch_up()
            except ChatBusyError:
                _log.info("the conversation goes on in another session")
            finally:
                self._release()
                self._put_back(before, fills)
                await self._tell_end(fills)

    async def rename(self, conversation_id: str, title: str) -> None:
        """Give a conversation another title.

        Args:
            conversation_id: The conversation.
            title: The new title.

        Raises:
            StoreError: The user has no such conversation, or the file cannot be written.
            ValueError: The title is empty.
        """
        title, store = replace_halves(title), self._store()
        await asyncio.to_thread(store.rename, self.user, conversation_id, title)
        await self._tell_status()

    async def delete(self, conversation_id: str) -> None:
        """Delete a conversation. When it is the open one, a new one starts.

        Args:
            conversation_id: The conversation.

        Raises:
            ChatBusyError: A run of this conversation is going.
            StoreError: The file cannot be written.
        """
        if conversation_id == self.thread_id:
            await self._after_change()
            self._check_not_running()
        if not await self._delete_held(conversation_id, self._lose):
            raise ChatBusyError(self.labels.busy_elsewhere)
        await self._tell_status()

    async def _lose(self, conversation_id: str) -> None:
        """Forget a deleted conversation. When it is the open one, a new one starts."""
        for seat in self._seats.values():
            if seat.thread_id == conversation_id:
                seat.chat = None
        if conversation_id == self.thread_id:
            await self.new()

    async def _delete_held(
        self, conversation_id: str, forget: Callable[[str], Awaitable[None]]
    ) -> bool:
        """Delete a conversation in which nobody works, and keep every run out meanwhile.

        Args:
            conversation_id: The conversation.
            forget: Takes it from the screen, before a run can start in it again.

        Returns:
            False when a session works on it. It then stays.
        """
        store, holder = self._store(), object()
        if not holds.hold(store, self.user, conversation_id, holder):
            return False
        try:
            # Nobody can stop the thread, so what it deletes is forgotten in any case
            work = asyncio.ensure_future(
                asyncio.to_thread(store.delete, self.user, conversation_id)
            )
            is_given_up = await outlast(work)
            if not is_given_up or work.exception() is None:
                work.result()
                try:
                    await forget(conversation_id)
                except asyncio.CancelledError:
                    await forget(conversation_id)
                    raise
        finally:
            holds.release(holder)
        if is_given_up:
            raise asyncio.CancelledError
        return True

    async def pin(self, conversation_id: str, pinned: bool = True) -> None:
        """Keep a conversation at the top of the list, or let go of it.

        Args:
            conversation_id: The conversation.
            pinned: Whether it is at the top from now on.

        Raises:
            StoreError: The user has no such conversation, or it cannot be written.
        """
        await asyncio.to_thread(self._store().pin, self.user, conversation_id, pinned)
        await self._tell_status()

    async def delete_all(self, *, older_than: timedelta | None = None) -> int:
        """Delete the conversations of the user, all or the older ones.

        Those that the agent works on stay. When the open one goes, a new one starts.

        Args:
            older_than: Deletes only what had no change for so long, and leaves pinned ones.
                Without it, pinned ones go too.

        Returns:
            How many were deleted.

        Raises:
            StoreError: The conversations cannot be read or deleted.
        """
        try:
            return await self._delete_many(older_than, self._lose)
        finally:
            await self._tell_status()

    async def _delete_many(
        self, older_than: timedelta | None, forget: Callable[[str], Awaitable[None]]
    ) -> int:
        """Delete conversations one after the other, and return how many.

        A page that fails does not keep the others. Its error is raised at the end.
        """
        count = 0
        failed: Exception | None = None
        for entry in await self.list_conversations():
            if entry.status == "running":
                continue
            if older_than is not None and (
                entry.pinned or datetime.now(UTC) - entry.updated_at < older_than
            ):
                continue
            try:
                count += await self._delete_held(entry.id, forget)
            except StoreError:
                raise
            except Exception as error:  # noqa: BLE001 - a page of the application
                failed = failed or error
        if failed is not None:
            raise failed
        return count

    async def export(self, conversation_id: str, form: Form = "markdown") -> Export:
        """Write a conversation as a file to keep, without the passwords typed into a card.

        Args:
            conversation_id: The conversation, as `list_conversations` names it.
            form: `markdown` to read it, or `json` for a program.

        Returns:
            The name and the text of the file.

        Raises:
            StoreError: The user has no such conversation, or it cannot be read.
        """
        store = self._store()
        entry = await asyncio.to_thread(store.find, self.user, conversation_id)
        found = await asyncio.to_thread(store.load, self.user, conversation_id)
        assert found is not None, "every saved conversation has a revision above 0"
        return await asyncio.to_thread(
            export_chat, entry, found[1], form, labels=self.labels
        )

    def can_branch(self, item: Item) -> bool:
        """Tell whether a new conversation can go on from an item now.

        Args:
            item: An item of the chat.

        Returns:
            True for a message of the user or the agent while no run goes on, in a session
            that keeps its conversations.
        """
        return self.conversations is not None and (
            self.can_edit(item) or self.can_act_on(item)
        )

    async def branch(self, message_id: str) -> WaitingMessage:
        """Go on from a message in a new conversation. This one stays as it is.

        The new one has all up to the answer, or all before a message of the user. It starts
        from the shared state as it is now.

        Args:
            message_id: The answer, or the message of the user.

        Returns:
            The message of the user for the message box, in which they change it. It is empty
            after an answer.

        Raises:
            ChatBusyError: A run is going or an approval is open.
            StoreError: The session keeps no conversations, or they cannot be read.
            ValueError: No message has this id.
        """
        part, title, message = await self._part_until(message_id)
        # A run may have started while the title was read
        await self._after_change()
        self._check_idle()
        await self._take_part(part, title)
        return message

    async def _part_until(
        self, message_id: str
    ) -> tuple[SavedChat, str, WaitingMessage]:
        """Copy the conversation up to a message, with a title for the copy."""
        store = self._store()
        await self._before_leaving()
        self._check_idle()
        item = self._find(MessageItem, message_id)
        if item is None or not self.can_branch(item):
            raise ValueError(f"no conversation goes on from {message_id!r}")
        place, start = self._place_of(message_id), self.items.index(item)
        # Written and read, so that the two have nothing in common, and without passwords
        content = write_chat(self._chat())
        chat = read_chat(
            replace_texts(content, self._hidden) if self._hidden else content
        )
        message = WaitingMessage(id="", text="")
        if item.role == "user":
            message = WaitingMessage(
                id="", text=item.text, attachments=item.attachments
            )
        else:
            place, start = place + 1, start + 1
            answer = chat.messages[place - 1]
            if isinstance(answer, AssistantMessage) and answer.tool_calls:
                # Their results come after it
                chat.messages[place - 1] = answer.model_copy(
                    update={"tool_calls": None}
                )
        chat.messages, chat.items = chat.messages[:place], chat.items[:start]
        ids = {kept.id for kept in chat.items}
        for name in ("calls", "thoughts", "subagents"):
            links = getattr(chat, name)
            setattr(chat, name, {k: v for k, v in links.items() if v in ids})
        chat.quiet_pages = [page for page in chat.quiet_pages if page in ids]
        # What the agent asked and was told belongs to the runs after it
        chat.interrupts, chat.answers = {}, {}
        chat.resume, chat.unsent, chat.sent = [], [], place
        chat.usage, chat.function_notes = Usage(), []
        kept_ids = ids_of_calls("".join(m.model_dump_json() for m in chat.messages))
        chat.function_calls = [c for c in chat.function_calls if c in kept_ids]
        title = ""
        if self._revision:
            entry = await asyncio.to_thread(store.find, self.user, self.thread_id)
            title = short_title(fill(self.labels.continued, title=entry.title))
        return chat, title, message

    async def _take_part(self, chat: SavedChat, title: str) -> None:
        """Start a conversation with a part of another one, and keep it at once."""
        await self._switch(chat)
        self._first_title = title
        await self._save()
        await self._tell_status()

    async def close(self) -> None:
        """Stop the run that is going, without telling the agent or the listeners.

        A closed session asks for no more suggestions.
        """
        self._is_closed = True
        self._turned.set()
        self._listeners.clear()
        self._stop_suggesting()
        self.waiting.clear()
        if self._task is not None and not self._task.done():
            self._task.cancel()
            await asyncio.wait({self._task})
        while self._is_unended:
            # Whoever started the run now begins to save it, and a program may end after this
            await asyncio.sleep(0)
        while self._endings:
            await asyncio.wait(self._endings)

    # Runs

    def _check_idle(self) -> None:
        """Raise an error when the session cannot take a message."""
        if self.status == "running":
            raise ChatBusyError(self.labels.busy_running)
        if self.status == "waiting":
            raise ChatBusyError(self.labels.busy_waiting)

    def _check_not_running(self) -> None:
        """Raise an error while a run is going."""
        if self.status == "running":
            raise ChatBusyError(self.labels.busy_running)

    async def _work(
        self, steps: Coroutine[Any, Any, None], *, catch_up: bool = True
    ) -> None:
        """Take the steps in a task of their own, which `stop` can cancel."""
        store = self.conversations
        if store is not None and holds.is_held(
            store, self.user, self.thread_id, but=self
        ):
            # Another window works on it, or it is being deleted. Then it must not look as
            # if a run went on here
            steps.close()
            await self._set_status("waiting" if self._open_approvals() else "idle")
            raise ChatBusyError(self.labels.busy_elsewhere)
        self.status = "running"
        self._runs += 1
        self._ended_well = False
        self._stop_note = self._run_id = ""
        self._painted.clear()
        self._task = task = start_for_caller(self._take(steps, catch_up))
        self._is_unended, self._is_ending = True, False
        self._turned.set()
        # Of this run alone. The next one can start while this one tells its listeners
        is_ending = False
        try:
            await asyncio.wait({task})
            is_ending = self._is_ending = True
            self._is_unended = False
            await self._to_the_end(self._end_work(task))
        except asyncio.CancelledError:
            # The application gave up waiting, for example after a time limit of its own
            if not is_ending:
                await self._to_the_end(self._give_up(task))
            if self._goes_on:
                self._goes_on = False
                await self._set_status("idle")
            raise
        finally:
            if self._task is task:
                self._is_unended = self._is_ending = False
            # A task that is cancelled before it begins never awaits them
            if inspect.getcoroutinestate(steps) == inspect.CORO_CREATED:
                steps.close()

    async def _give_up(self, task: asyncio.Task[None]) -> None:
        """Cancel the steps, and end the work once they are over."""
        await self._cancel(task)
        await asyncio.wait({task})
        self._ended_well = False
        self._is_ending = True
        self._is_unended = False
        await self._end_work(task)

    async def _take(self, steps: Coroutine[Any, Any, None], catch_up: bool) -> None:
        """Take the steps, while no other window can work on the conversation."""
        with self._inside():
            self._hold()
            if catch_up and await self._catch_up() and self._open_approvals():
                raise ChatBusyError(self.labels.busy_waiting)
            await steps

    async def _to_the_end(self, work: Coroutine[Any, Any, None]) -> None:
        """Do what must not stay half done, and only then give up when that is asked."""

        async def inside() -> None:
            with self._inside():
                await work

        task = start_for_caller(inside())
        self._endings.add(task)
        task.add_done_callback(self._endings.discard)
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            while not task.done():
                # Who gives up twice waits too, or the chat would stay busy for ever
                with suppress(asyncio.CancelledError):
                    await asyncio.wait({task})
            if not task.cancelled() and (error := task.exception()):
                _log.error("an error after the chat was given up", exc_info=error)
            raise

    async def _end_work(self, task: asyncio.Task[None]) -> None:  # noqa: C901
        """Close what the steps left open, save it, and take what comes next."""
        error = None if task.cancelled() else task.exception()
        # Another window works on the conversation, or has a question open in it
        is_refused = isinstance(error, ChatBusyError)
        try:
            if task.cancelled():
                try:
                    await _do_all(
                        [
                            self._cancel_questions(),
                            self._end_open_items(),
                            self._notify(
                                "info", self._stop_note or self.labels.stopped
                            ),
                        ]
                    )
                except Exception:  # noqa: BLE001
                    # A window that closes draws nothing, and the run is saved all the same
                    _log.exception("the end of a stopped run could not be shown")
            elif error is not None and not is_refused:
                try:
                    await self._end_open_items()
                except Exception:  # noqa: BLE001
                    # The channel that cannot draw an item fails here again
                    _log.exception("the items of a broken run could not be closed")
            if not is_refused:
                try:
                    await _do_all([self._end_drawing(), self._end_function_calls()])
                except Exception:  # noqa: BLE001
                    _log.exception("an unfinished interface could not be shown")
                await self._save()
                while (
                    self._has_late_change
                    and self.conversations is not None
                    and self.messages
                    and not self._is_unsaved
                ):
                    # The user changed something while the file was written
                    await self._save()
        except Exception as failed:  # noqa: BLE001
            error = error or failed
        finally:
            self._release()
        if error is not None:
            is_asked = is_refused and self._open_approvals()
            await self._set_status("waiting" if is_asked else "idle")
            raise error
        if self._open_approvals():
            await self._set_status("waiting")
        elif self.waiting and self._ended_well:
            # The next message goes out at once, so the chat is not idle in between
            self._goes_on = True
        else:
            await self._set_status("idle")

    async def _say(
        self,
        text: str,
        files: tuple[Attachment, ...] = (),
        waiting: WaitingMessage | None = None,
        pressed: interfaces.UserAction | None = None,
    ) -> None:
        """Add a message of the user, and let the agent answer it.

        The message leaves `waiting` first, because a channel may take what waits at each
        change of the status. A stop before it is in the chat puts it back.
        """
        if waiting is not None:
            if waiting not in self.waiting:
                # The user took it back meanwhile
                self._ended_well = True
                return
            self.waiting.remove(waiting)
        try:
            await self._show_state()
            content: Any = pressed.content if pressed else text
            if files:
                await self._set_status("running")
                parts = await asyncio.to_thread(
                    lambda: [to_part(file) for file in files]
                )
                written = [TextInputContent(text=text)] if text.strip() else []
                content = [*written, *parts]
        except BaseException:
            if waiting is not None:
                self.waiting.insert(0, waiting)
            raise
        self._tell_agent(self._agent_calls.take_unheard())
        message = UserMessage(id=str(uuid4()), content=content)
        self.messages.append(message)
        await self._add(
            MessageItem(
                id=message.id,
                role="user",
                text=text,
                time=datetime.now(UTC),
                attachments=files,
                pressed=pressed is not None,
            )
        )
        await self._set_status("running")
        await self.start()
        await self._end_retries()
        await self._close_calls("The user went on before this call had a result.")
        await self._follow()

    async def _say_again(self, message_id: str, text: str) -> None:
        """Change a message of the user, and let the agent answer it."""
        await self._set_status("running")
        await self._to_the_end(self._rewrite(message_id, text))
        await self._end_retries()
        await self._follow()

    async def _rewrite(self, message_id: str, text: str) -> None:
        """Give a message of the user another text, and take away what followed it."""
        message = self._user_message(message_id)
        await self._cut_after(message_id)
        self.messages.remove(message)
        shown = self._find(MessageItem, message_id)
        if shown is not None:
            await self._remove(shown)
        # The same id, by which an agent that keeps the thread finds the place
        text = replace_halves(text)
        message = message.model_copy(
            update={"content": _with_text(message.content, text)}
        )
        self.messages.append(message)
        files = shown.attachments if shown is not None else ()
        await self._add(
            MessageItem(
                id=message_id,
                role="user",
                text=text,
                time=datetime.now(UTC),
                attachments=files,
            )
        )

    async def _answer_again(self, message_id: str | None) -> None:
        """Take away what followed a message of the user, and let the agent answer it."""
        await self._set_status("running")
        # Another window may have changed what stands there
        asked = self._asked_before(message_id)
        await self._to_the_end(self._cut_after(asked.id))
        await self._follow()

    async def _try_again(self) -> None:
        """Go on from where the last run broke."""
        broken = self._broken_runs()
        if not broken:
            # Another window has tried again already
            return
        await self._set_status("running")
        for notice in broken:
            await self._remove(notice)
        # A model takes an answer at the end for its own, and would not answer again
        while self.messages and _is_answer(self.messages[-1]):
            message_id = self.messages.pop().id
            shown: Item | None = self._thoughts.pop(message_id, None)
            shown = shown or self._find(MessageItem, message_id)
            if shown is not None and shown in self.items:
                await self._remove(shown)
        await self._remove_empty_subagents()
        # The agent took the answers when it went on, and must not get them twice
        if not self._unsent and len(self.messages) <= self._sent:
            self._unsent = self._resume
        # With them, the agent itself gives the results of the calls it asked about
        names = set(self._tools) if self._unsent else None
        await self._close_calls(self.labels.run_ended, names)
        await self._follow()

    async def _follow(self) -> None:
        """Start runs until the agent neither calls a front-end tool nor asks something."""
        await self._ask_again()
        is_first = not self._revision
        await self._save(is_running=True)
        if is_first and self._revision:
            # The list of conversations has it from now on
            await self._tell_status()
        function_runs = 0
        for _ in range(MAX_TOOL_ROUNDS):
            try:
                pending = await self._run()
            except (AgentError, StreamError) as error:
                await self._end_open_items()
                await self._fail(error)
                return
            if pending is None:
                return
            answered = await self._take_calls(pending)
            if not self._open_approvals() and await self._run_functions():
                function_runs += 1
                may_go_on = function_runs <= MAX_FUNCTION_RUNS
                self._send_function_messages(with_wishes=may_go_on)
                if not may_go_on and not answered:
                    await self._notify(
                        "info",
                        fill(
                            self.labels.functions_stopped, count=str(MAX_FUNCTION_RUNS)
                        ),
                    )
                answered = answered or may_go_on
            if self._open_approvals() or not answered:
                if not self._open_approvals():
                    # The agent owes the result of a call, and nothing works on it any more
                    await self._end_open_items()
                self._ended_well = True
                return
        await self._notify(
            "error",
            f"stopped after {MAX_TOOL_ROUNDS} runs in a row, because the agent keeps "
            "calling front-end tools",
        )

    async def _run(self) -> list[str] | None:
        """Post one run and take its events.

        Returns:
            The calls the agent left to the interface, or None when the run did not succeed.
        """
        context = [
            Context(
                description=description,
                value=as_text(await _call(value) if callable(value) else value),
            )
            for description, value in self._context.items()
        ] + self._contexts_of_pages()
        run_id = self._run_id = str(uuid4())
        run_input = RunAgentInput(
            thread_id=self.thread_id,
            run_id=run_id,
            protocol_version=PROTOCOL_VERSION,
            state=self.state,
            # The agent made the activities, and models have no message for them
            messages=[m for m in self.messages if not isinstance(m, ActivityMessage)],
            tools=[tool.definition() for tool in self._offered_tools().values()],
            context=context,
            forwarded_props=self._settings.forwarded(),
            resume=self._unsent or None,
        ).model_copy(deep=True)
        self._sent = len(self.messages)
        self._resume, self._unsent, self._answered = self._unsent, [], []
        self._run_state.interrupts = []
        self._suspended.clear()
        self._is_refused = False
        pending: list[str] | None = []
        marks = MarkReader()
        with _sending(self), self._inspected() as inspect_event:
            async for event in self.agent.run(run_input):
                inspect_event(event)
                self._run_state.apply(event, _log.warning)
                await self._show(event)
                if (failed := marks.read(event, self._run_state)) is not None:
                    await self._fail_call(failed.tool_call_id, failed.content, "")
                await self._count_tokens(event)
                if isinstance(event, RunStartedEvent):
                    pending = []
                    self._run_id = event.run_id
                elif isinstance(event, RunErrorEvent):
                    pending = None
                    self._is_refused = len(self.messages) <= self._sent
                elif isinstance(event, RunFinishedEvent):
                    if isinstance(event.outcome, RunFinishedCancelledOutcome):
                        pending = None
                    elif isinstance(event.outcome, RunFinishedSuccessOutcome):
                        pending = list(event.outcome.pending_tool_call_ids or [])
        return pending

    async def _count_tokens(self, event: BaseEvent) -> None:
        """Add up the tokens that a run reports at its end, and tell the application."""
        if isinstance(event, RunStartedEvent):
            # A run that is stopped, or whose connection breaks, reports nothing
            self._usage_before = self.usage
            self.usage = self.usage.plus(Usage(is_complete=False))
        if not isinstance(event, RunFinishedEvent | RunErrorEvent):
            return
        run = usage_of_run(event.usage)
        self.usage = self._usage_before = self._usage_before.plus(run)
        said = [item for item in self.items if isinstance(item, MessageItem)]
        asked = [n for n, item in enumerate(said) if item.role == "user"]
        question = said[asked[-1]].id if asked else ""
        before = self._usage_of_turn
        turn = before[1].plus(run) if before[0] == question else run
        self._usage_of_turn = (question, turn)
        answers = said[asked[-1] + 1 :] if asked else said
        answers = [item for item in answers if not item.subagent]
        for item in answers:
            usage = turn if item is answers[-1] else None
            is_new, item.usage = item.usage != usage, usage
            if is_new and self.show_usage:
                await self._change(item)
        if run.entries and self._on_usage is not None:
            try:
                await _call(self._on_usage, run, self._shown_as())
            except Exception as error:  # noqa: BLE001
                # The answer is there, and the user can do nothing about the count
                _log.exception("the function for the tokens failed")
                await self.report(error)

    @contextmanager
    def _inspected(self) -> Iterator[Callable[[BaseEvent], None]]:
        """Let the inspector see a run, and yield a function that takes each of its events."""
        inspector = self.inspector
        if inspector is None:
            yield lambda _: None
            return
        with inspector.run(self.agent_name) as run:
            has_texts: bool | None = None

            def take(event: BaseEvent) -> None:
                nonlocal has_texts
                if has_texts is None:
                    has_texts = bool(run.events or run.left_out)
                if not has_texts:
                    # An agent of the application, which reads no text
                    inspector.add(run, text_of(event))
                if isinstance(event, RunErrorEvent):
                    run.error = event.message
                if isinstance(event, RunErrorEvent | RunFinishedEvent):
                    run.usage = usage_of_run(event.usage)

            yield take

    def inspected_tools(self) -> list[InspectedTool]:
        """List the tools of the interface, those the agent names, and those it has called.

        Returns:
            The tools, in this order.
        """
        calls = Counter(item.name for item in self.items if isinstance(item, ToolItem))
        named = [
            (definition, name in self._tools)
            for name, tool in self._offered_tools().items()
            for definition in [tool.definition()]
        ]
        named += [(entry, False) for entry in self._seats[self.agent_name].tools]
        found: dict[str, InspectedTool] = {}
        for entry, is_frontend in named:
            found.setdefault(
                entry.name,
                InspectedTool(
                    name=entry.name,
                    description=entry.description or "",
                    parameters=entry.parameters or {},
                    is_frontend=is_frontend,
                    calls=calls[entry.name],
                ),
            )
        for name, count in calls.items():
            found.setdefault(name, InspectedTool(name=name, calls=count))
        return list(found.values())

    # Front-end tools and approvals

    async def _take_calls(self, pending: list[str]) -> bool:
        """Answer the calls of front-end tools, then ask the user what is left to ask.

        A question comes last, because the user can answer it only once nothing runs.

        Returns:
            Whether the agent needs another run to read the answers.
        """
        interrupts = self._run_state.interrupts
        # A call that the user is asked about must not run before the answer
        asked = {interrupt.tool_call_id for interrupt in interrupts}
        asked |= {_call_asked_about(interrupt) for interrupt in interrupts}
        questions: list[tuple[FrontendTool, ToolCall]] = []
        answered = False
        for call in self._run_state.unanswered_calls():
            if call.id in asked:
                continue
            tool = self._offered_tools().get(call.function.name)
            if tool is None:
                if call.id in pending:
                    await self._refuse(
                        call, f"no front-end tool is named {call.function.name}"
                    )
                    answered = True
            elif tool.approval:
                questions.append((tool, call))
            else:
                await self._execute(tool, call)
                answered = True
        for interrupt in interrupts:
            await self._ask(interrupt)
        for tool, call in questions:
            item = ApprovalItem(
                id=self._free_id(f"approval-{call.id}"),
                name=tool.name,
                message=tool.description,
                arguments=_arguments_or_empty(call),
            )
            self._calls[call.id] = (call, item)
            await self._add_approval(item, call.id)
        return answered

    def _offered_tools(self) -> dict[str, FrontendTool]:
        """Return the front-end tools, none for an agent that takes none."""
        return self._tools if self._seats[self.agent_name].takes_tools else {}

    async def _execute(self, tool: FrontendTool, call: ToolCall) -> None:
        """Run a front-end tool and keep its result for the agent."""
        try:
            # The page of the user can be another one than at the start of the run
            with self._inside():
                result = await tool.run(parse_arguments(call.function.arguments))
            text = replace_halves(as_text(result))
            if tool.name in self._drawing:
                await self._hide_drawing_call(call.id)
        except Exception as error:  # noqa: BLE001
            # The agent can correct its arguments when it learns what was wrong
            _log.warning("the front-end tool %s failed", tool.name, exc_info=True)
            await self._refuse(call, f"{type(error).__name__}: {error}")
            await self.report(error)
            return
        answer = ToolMessage(id=str(uuid4()), tool_call_id=call.id, content=text)
        self._run_state.add_tool_message(answer)
        await self._show_result(call.id, text)

    async def _refuse(
        self,
        call: ToolCall,
        reason: str,
        status: Literal["denied", "failed"] = "failed",
    ) -> None:
        """Answer a call without a result, because a model needs an answer to each call."""
        reason = replace_halves(reason)
        self._run_state.add_tool_message(
            ToolMessage(
                id=str(uuid4()), tool_call_id=call.id, content=reason, error=reason
            )
        )
        item = self._find(ToolItem, call.id)
        if item is not None:
            item.status, item.text = status, reason
            await self._change(item)

    async def _ask(self, interrupt: Interrupt) -> None:
        """Show an interrupt of the agent as a question."""
        call_id = _call_asked_about(interrupt)
        call = self._run_state.find_call(call_id) if call_id else None
        if call_id != interrupt.tool_call_id:
            await self._hide_question_call(interrupt.tool_call_id, call_id)
        name, arguments = tool_in(interrupt)
        if call is not None:
            name, arguments = call.function.name, _arguments_or_empty(call)
        item = ApprovalItem(
            id=self._free_id(interrupt.id),
            name=name,
            message=words_of(interrupt),
            arguments=arguments,
        )
        self._interrupts[item.id] = interrupt
        item.subagent = await self._owner(interrupt.subagent_run_id)
        await self._add_approval(item, call_id)

    async def _hide_question_call(self, asking: str | None, asked: str | None) -> None:
        """Take away the call that only asks, and what the call it is about has answered."""
        if asking:
            self._hidden_calls.add(asking)
        question = self._find(ToolItem, asking) if asking else None
        if question is not None:
            await self._remove(question)
        item = self._find(ToolItem, asked) if asked else None
        if item is not None:
            item.data, item.text, item.card = None, "", None

    async def _add_approval(self, item: ApprovalItem, call_id: str | None) -> None:
        """Add a question, and mark the call it is about as waiting."""
        await self._set_call_status(call_id, "waiting")
        call = self._find(ToolItem, call_id) if call_id else None
        if call is not None:
            item.subagent = item.subagent or call.subagent
        await self._build_approval(item)
        await self._add(item)
        for owner in self._owners_of(item):
            await self._end_subagent(owner, "waiting")
        await self._after_drawing()

    async def _build_approval(self, item: ApprovalItem) -> None:
        """Build the card of a question from its status."""
        interrupt = self._interrupts.get(item.id)
        item.controls = self._draw_question(item, interrupt) or approval_controls(
            item, interrupt, self.labels
        )
        try:
            item.card = approval_card(item, self._draw(item), self.labels)
        except Exception as error:  # noqa: BLE001
            await self._card_failed(item, error)
            item.card = approval_card(item, None, self.labels)

    def _draw_question(
        self, item: ApprovalItem, interrupt: Interrupt | None
    ) -> Card | None:
        """Draw the card that the agent sent with an open question, if it can be shown."""
        shown = self._question_cards.pop(item.id, None)
        if (
            self.a2ui is None
            or interrupt is None
            or item.status != "open"
            # The application knows better how to ask about its tool
            or self.cards.find("approval", item.name) is not None
            or self.components.find("approval", item.name) is not None
        ):
            return None
        shown = shown or draw_question(interrupt, self.a2ui, self.labels)
        try:
            card = shown.draw() if shown is not None else None
        except InterfaceError as error:
            # What the user typed can make it too large
            _log.warning("the card of a question is refused: %s", error)
            return None
        if shown is None or card is None or not shown.has_events:
            return None
        self._question_cards[item.id] = shown
        return drawn_controls(card, self.labels)

    async def _press_question(
        self, item: ApprovalItem, drawn: Interfaces, interaction: Interaction
    ) -> None:
        """Take what the user did in the card that the agent drew for its question."""
        interrupt = self._interrupts[item.id]
        try:
            action = drawn.act(interaction.widget_id, interaction.values)
        except InterfaceError as error:
            await self._notify(
                "error", fill(self.labels.interface_refused, reason=str(error))
            )
            return
        answer = kept = None
        if isinstance(action, UserAction):
            answer = read_answer(action.content, interrupt)
            kept = read_answer(action.kept, interrupt)
        if answer is not None and kept is not None:
            status, payload = answer
            self._kept_answers.pop(interrupt.id, None)
            if kept != answer:
                self._kept_answers[interrupt.id] = kept[1]
            await self._answer(item, status, {}, payload)
            return
        if action is not None:
            # A run is what the agent needs to work out a function, and it waits here
            await self._notify("info", self.labels.question_function)
        await self._build_approval(item)
        await self._change(item)
        await self._after_drawing()

    def _without_passwords(self, entry: ResumeEntry) -> ResumeEntry:
        """Return an answer as a file may hold it."""
        kept = self._kept_answers.get(entry.interrupt_id)
        if kept is None or entry.status != "resolved":
            return entry
        return entry.model_copy(update={"payload": kept})

    async def _answer(
        self,
        item: ApprovalItem,
        status: Literal["approved", "denied", "answered", "cancelled"],
        values: dict[str, Any],
        payload: dict[str, Any] | None = None,
    ) -> None:
        """Take the user's answer to one question.

        Args:
            item: The question.
            status: The answer.
            values: The answers of the lists and boxes of the ready card.
            payload: What the agent gets, for the answer from a card of its own.
        """
        interrupt = self._interrupts.get(item.id)
        item.status = "expired" if is_expired(interrupt) else status
        if interrupt is not None and payload is not None and item.status != "expired":
            self._answers[item.id] = ResumeEntry(
                interrupt_id=interrupt.id, status="resolved", payload=payload
            )
            await self._set_call_status(
                _call_asked_about(interrupt),
                "denied" if item.status == "denied" else "running",
            )
        elif interrupt is not None:
            try:
                self._answers[item.id] = resume_entry(
                    item, interrupt, values, self.labels
                )
            except ValueError as error:
                item.status = "open"
                await self._forget_refusal(item)
                notice = await self._notify("error", str(error))
                self._refusals[item.id] = notice
                return
            going_on = item.status in ("approved", "answered")
            await self._set_call_status(
                _call_asked_about(interrupt), "running" if going_on else "denied"
            )
        await self._forget_refusal(item)
        await self._build_approval(item)
        await self._change(item)

    async def _forget_refusal(self, item: ApprovalItem) -> None:
        """Take the line about a refused answer away, once there is another answer."""
        notice = self._refusals.pop(item.id, None)
        if notice in self.items:
            await self._remove(notice)

    async def _reopen(self, questions: list[ApprovalItem]) -> None:
        """Open questions again whose answers were given up before a run took them."""
        try:
            for item in questions:
                item.status = "open"
                self._answers.pop(item.id, None)
            for item in questions:
                interrupt = self._interrupts.get(item.id)
                if interrupt is not None:
                    self._kept_answers.pop(interrupt.id, None)
                    await self._set_call_status(_call_asked_about(interrupt), "waiting")
                await self._build_approval(item)
                await self._change(item)
        finally:
            self._release()

    async def _continue(self) -> None:
        """Send the answers once every question has one."""
        # Two answers at the same time both find that no question is open
        if self.status != "waiting":
            return
        calls, self._unsent = list(self._calls.values()), list(self._answers.values())
        self._answered = [
            item
            for item in self.items
            if isinstance(item, ApprovalItem) and item.id in self._answers
        ]
        old = [
            item
            for item in self.items
            if isinstance(item, ApprovalItem) and item.id in self._reopened
        ]
        self._forget_questions()
        await self._work(self._go_on(calls, old), catch_up=False)
        await self._send_waiting()

    async def _go_on(
        self, calls: list[tuple[ToolCall, ApprovalItem]], old: list[ApprovalItem]
    ) -> None:
        """Run the front-end tools that the user approved, and tell the agent.

        Args:
            calls: The calls that the user was asked about, with the questions.
            old: The questions of an earlier visit, which the agent may have forgotten.
        """
        await self._set_status("running")
        # Without it, a program that ends now would ask again and run a tool twice
        await self._save(is_running=True)
        for call, item in calls:
            if item.status == "approved":
                tool = self._tools.get(call.function.name)
                if tool is None:
                    # The page that now shows the conversation has other tools
                    await self._refuse(
                        call, f"no front-end tool is named {call.function.name}"
                    )
                    continue
                await self._set_call_status(call.id, "running")
                await self._execute(tool, call)
            else:
                await self._refuse(call, "The user denied this call.", "denied")
        for subagent in self._subagents_that("waiting"):
            subagent.status = "running"
            await self._change(subagent)
        await self._follow()
        if old and self._is_refused:
            # The agent has forgotten what it asked, so a second try asks it afresh
            self._resume = []
            for item in old:
                item.status = "expired"
                await self._build_approval(item)
                await self._change(item)

    def _forget_questions(self) -> None:
        """Forget what the questions came from, once each has its answer."""
        self._calls.clear()
        self._answers.clear()
        self._interrupts.clear()
        self._reopened.clear()

    async def _cancel_questions(self) -> None:
        """Cancel what the agent asked in a run that was stopped.

        AG-UI wants an answer to every interrupt, so the next run carries them. That holds
        too for the answers that no run took, because the user stopped before it began.
        """
        asked = [entry.interrupt_id for entry in self._unsent]
        asked += [interrupt.id for interrupt in self._run_state.interrupts]
        self._unsent = [
            ResumeEntry(interrupt_id=interrupt_id, status="cancelled")
            for interrupt_id in dict.fromkeys(asked)
        ]
        self._forget_questions()
        cancelled = self._open_approvals()
        cancelled += [i for i in self._answered if i.status not in ("open", "expired")]
        self._answered = []
        # All of them first, because a listener can fail
        for item in cancelled:
            item.status = "cancelled"
        ended: list[Item] = []
        for shown in self.items:
            if isinstance(shown, ToolItem) and shown.status == "waiting":
                shown.status = "denied"
                ended.append(shown)
            elif isinstance(shown, SubagentItem) and shown.status == "waiting":
                shown.status, shown.text = "failed", self.labels.run_ended
                ended.append(shown)

        async def show(item: ApprovalItem) -> None:
            await self._build_approval(item)
            await self._change(item)

        await _do_all(
            [*(show(item) for item in cancelled), *(self._change(i) for i in ended)]
        )

    def _open_approvals(self) -> list[ApprovalItem]:
        """List the questions without an answer."""
        return [
            i for i in self.items if isinstance(i, ApprovalItem) and i.status == "open"
        ]

    async def _close_calls(self, reason: str, names: set[str] | None = None) -> None:
        """Answer the calls that a stopped run left open, of all tools or of these."""
        for call in self._run_state.unanswered_calls():
            if names is not None and call.function.name not in names:
                continue
            item = self._find(ToolItem, call.id)
            if item is not None and item.status == "denied":
                # Its agent said nothing about the call, and it still did not fail
                await self._refuse(call, "The user denied this call.", "denied")
            else:
                await self._refuse(call, reason)

    # Conversations that are kept

    def _store(self) -> Store:
        """Return the store, or raise an error for a session without one."""
        if self.conversations is None:
            raise StoreError(
                "the session keeps no conversations. Give it a ConversationStore as "
                "`conversations`"
            )
        return self.conversations

    def _hold(self) -> None:
        """Take the conversation for this session, or raise an error when another has it."""
        store = self.conversations
        if store is not None and not holds.hold(store, self.user, self.thread_id, self):
            raise ChatBusyError(self.labels.busy_elsewhere)

    def _release(self) -> None:
        """Let other sessions have the conversation."""
        if self.conversations is not None:
            holds.release(self)

    async def _catch_up(self) -> bool:
        """Take over what another window added to the conversation.

        Returns:
            Whether there was something.
        """
        if self.conversations is None or not self._revision:
            return False
        try:
            newer = await asyncio.to_thread(
                self.conversations.load,
                self.user,
                self.thread_id,
                after=self._revision,
            )
            if newer is None:
                return False
            chat = read_chat(newer[1])
        except StoreError as error:
            # The chat goes on without the file, and the next save tells the user
            _log.warning("the conversation cannot be read again: %s", error)
            return False
        await self._to_the_end(self._fill(chat, self.thread_id, newer[0]))
        return True

    def _is_as_clicked(self, stops: int, thread_id: str) -> bool:
        """Tell whether an answer still counts.

        A stop, another conversation or the end of the session since the click leaves it out.

        Args:
            stops: `_stops` at the click.
            thread_id: The conversation at the click.
        """
        return (
            not self._is_closed and self._stops == stops and self.thread_id == thread_id
        )

    async def _until_no_run(
        self, item: ApprovalItem, stops: int, thread_id: str
    ) -> None:
        """Wait with an answer until the run of its question has ended.

        A channel shows the question before the run is saved, so the user can be faster.

        Args:
            item: The question.
            stops: `_stops` at the click.
            thread_id: The conversation at the click.
        """
        while (
            self.status == "running"
            and item.status == "open"
            and self._is_as_clicked(stops, thread_id)
        ):
            await self._until_turned()

    async def _until_turned(self) -> None:
        """Wait until a run starts, the status changes or the session closes.

        Only the holder of `_answering` waits here.
        """
        self._turned.clear()
        await self._turned.wait()

    def _is_inside(self) -> bool:
        """Tell whether the caller is a part of the run, which waits for it."""
        return asyncio.current_task() in {self._task, *self._endings}

    @asynccontextmanager
    async def _in_change(self) -> AsyncIterator[None]:
        """Do a small change or take an answer, while no other one goes on.

        A function of the application that is called meanwhile can make a change too, which then
        belongs to this one.
        """
        if self._is_in_change():
            yield
            return
        async with self._changing:
            self._current_change = change = object()
            token = _CHANGE.set(change)
            try:
                yield
            finally:
                _CHANGE.reset(token)
                self._current_change = None

    def _is_in_change(self) -> bool:
        """Tell whether the caller is a part of the change that goes on."""
        return (
            self._current_change is not None and _CHANGE.get() is self._current_change
        )

    async def _after_change(self) -> None:
        """Wait until no small change is being saved, which a new run would run into."""
        if self._current_change is not None and not self._is_in_change():
            async with self._changing:
                pass

    async def _before_leaving(self) -> None:
        """Save what still waits for its save, because another conversation comes next."""
        await self._after_change()
        if self._late_saves:
            await self._save_small_change()

    def _put_back(self, before: Status, fills: int) -> None:
        """End the status of a small change, and wake an answer that waits for it.

        Args:
            before: The status before the change.
            fills: `_fills` before the change.
        """
        if self._fills != fills:
            self.status = "waiting" if self._open_approvals() else "idle"
        else:
            self.status = before
        self._turned.set()

    async def _tell_end(self, fills: int) -> None:
        """Tell the status after a small change, during which a listener can hear `running`.

        Args:
            fills: `_fills` before the change.
        """
        if self._fills != fills:
            await self._set_status(self.status)
        else:
            await self._tell_status()

    async def _can_answer(self) -> bool:
        """Take the conversation for an answer to its questions, if they are still open."""
        fills = self._fills
        self.status = "running"
        try:
            self._hold()
            await self._catch_up()
        except BaseException:
            self._release()
            self._put_back("waiting", fills)
            await self._tell_end(fills)
            raise
        if self._fills != fills and not self._open_approvals():
            self._release()
            await self._set_status("idle")
            return False
        self.status = "waiting"
        if self._told_status != "waiting":
            # The user has renamed the conversation meanwhile, for example
            try:
                await self._tell_status()
            except BaseException:
                self._release()
                raise
        return True

    @asynccontextmanager
    async def _newest(self) -> AsyncIterator[None]:
        """Read what another window added before a small change, and save the change."""
        if self._is_in_change():
            # What goes on already saves it
            yield
            return
        fills, is_taken = self._fills, False
        try:
            async with self._in_change():
                if self.status == "running" or not self._revision:
                    # A run saves it at its end, and before the first one there is no file.
                    # The end can come while the change is drawn
                    self._has_late_change = True
                    yield
                    self._has_late_change = True
                    return
                before: Status = self.status
                self.status, is_taken = "running", True
                try:
                    self._hold()
                    await self._catch_up()
                    yield
                    await self._save(as_copy=False)
                finally:
                    self._release()
                    self._put_back(before, fills)
        finally:
            if is_taken:
                await self._tell_end(fills)

    async def _read_newer(self) -> None:
        """Show what another program added, before a value is typed into an old state."""
        store = self.conversations
        if store is None or not self._revision:
            return
        async with self._in_change():
            try:
                newer = await asyncio.to_thread(
                    store.load, self.user, self.thread_id, after=self._revision
                )
            except StoreError as error:
                _log.warning("the conversation cannot be read again: %s", error)
                return
            if newer is not None:
                await self._look_again()

    async def _save_small_change(self) -> None:
        """Save what changed between two runs. A run that is going saves it at its end."""
        self._has_late_change = True
        async with self._in_change():
            if self.status != "running" and self._revision:
                await self._save(as_copy=False)

    async def _save(self, *, is_running: bool = False, as_copy: bool = True) -> None:
        """Write the conversation to its file, which a chat without messages does not need."""
        store = self.conversations
        if store is not None and self.messages:
            # Otherwise the session would not know what the file holds
            await self._to_the_end(self._save_in(store, is_running, as_copy))

    async def _save_in(self, store: Store, is_running: bool, as_copy: bool) -> None:
        """Write the conversation, as a copy when another window has changed it."""
        async with self._saving:
            try:
                saved = await self._write(store, is_running)
                if not saved and as_copy:
                    # Neither window loses its messages
                    self.thread_id, self._revision = str(uuid4()), 0
                    self._hold()
                    await self._notify("info", self.labels.kept_as_copy)
                    saved = await self._write(store, is_running)
            except StoreError as error:
                _log.warning("the conversation is not saved: %s", error)
                if not self._is_unsaved:
                    self._is_unsaved = True
                    text = fill(self.labels.not_saved, reason=str(error))
                    await self._notify("error", text)
                    await self.report(error)
                return
            self._is_unsaved, self._is_behind = False, not saved
            self._revision += saved

    async def _write(self, store: Store, is_running: bool) -> bool:
        """Write the conversation, unless the file holds a newer one."""
        first = next((m for m in self.messages if _is_of_user(m)), None)
        title = ""
        if first is not None:
            files = files_in(first.content)
            title = short_title(_text_of(first)) or (files[0].name if files else "")
        self._has_late_change = False
        content = write_chat(self._chat(is_running=is_running))
        return await asyncio.to_thread(
            store.save,
            self.user,
            self.thread_id,
            replace_texts(content, self._hidden) if self._hidden else content,
            revision=self._revision,
            title=self._first_title or title or self.title,
            agent=self.agent_name,
            text="\n".join(
                self._hidden.get(item.text, item.text)
                for item in self.items
                if isinstance(item, MessageItem)
            ),
            status="waiting" if self._open_approvals() and not is_running else "idle",
        )

    def _chat(self, *, is_running: bool = False) -> SavedChat:
        """Return what the session needs to go on with this conversation."""
        return SavedChat(
            messages=self.messages,
            state=self.state,
            items=self.items.copy(),
            interrupts=self._interrupts,
            calls={key: item.id for key, (_, item) in self._calls.items()},
            answers={
                key: self._without_passwords(entry)
                for key, entry in self._answers.items()
            },
            resume=[self._without_passwords(entry) for entry in self._resume],
            unsent=[self._without_passwords(entry) for entry in self._unsent],
            hidden_calls=sorted(self._hidden_calls),
            sent=self._sent,
            thoughts={key: item.id for key, item in self._thoughts.items()},
            subagents={key: item.id for key, item in self._subagents.items()},
            function_calls=self._agent_calls.seen,
            function_notes=self._agent_calls.unheard,
            quiet_pages=sorted(self._quiet_pages),
            usage=self.usage,
            settings=self.settings,
            is_running=is_running,
        )

    async def _switch(
        self, chat: SavedChat, thread_id: str | None = None, revision: int = 0
    ) -> None:
        """Show another conversation in place of the one that is open."""
        self.status = "running"
        # The run before may still tell its end, and `stop` must not take this for a run
        self._is_unended = self._is_ending = False
        try:
            try:
                await self._start_or_stop()
            finally:
                # Also when that was given up, because another agent must not get the
                # conversation that was open
                await self._to_the_end(
                    self._fill(chat, thread_id or str(uuid4()), revision)
                )
        finally:
            await self._set_status("waiting" if self._open_approvals() else "idle")

    async def _start_or_stop(self) -> None:
        """Ask a new agent for its capabilities, until the user stops that.

        The chat then goes on without them, and the next message asks again.
        """
        if not self._seats[self.agent_name].is_started:
            # A channel offers to stop only while something runs
            await self._set_status("running")

        async def inside() -> None:
            with self._inside():
                await self.start()

        self._task = task = start_for_caller(inside())
        try:
            await asyncio.wait({task})
        finally:
            task.cancel()
        if not task.cancelled():
            task.result()

    async def _fill(self, chat: SavedChat, thread_id: str, revision: int) -> None:
        """Take a conversation as it was saved, and show its items.

        A listener that fails is told of the other items all the same, and its first error is
        raised at the end.
        """
        # First of all, because the next message must not go out with the one before
        self._fills += 1
        # The file may not hold yet what the user said last
        known = self._quiet_pages if thread_id == self.thread_id else set()
        self._quiet_pages = known | set(chat.quiet_pages)
        self.thread_id, self._revision = thread_id, revision
        self._is_behind = False
        self._first_title = self._run_id = ""
        self._run_state = RunState(chat.messages, chat.state)
        self._resume, self._sent = chat.resume, chat.sent
        self._unsent, self._hidden_calls = chat.unsent, set(chat.hidden_calls)
        self._answered = []
        self._answers, self._interrupts = chat.answers, chat.interrupts
        self._kept_answers.clear()
        self._refusals.clear()
        self._agent_calls.restore(chat.function_calls, chat.function_notes)
        self._settled.clear()
        self._page_contexts.clear()
        self.usage = self._usage_before = chat.usage
        self._usage_of_turn = ("", Usage())
        self._settings.restore(chat.settings)
        self._reopened = set(chat.interrupts)
        self._is_unsaved = False
        self._open_spans.clear()
        self._thought_since.clear()
        by_id = {item.id: item for item in chat.items}
        self._thoughts = {
            key: thought
            for key, item_id in chat.thoughts.items()
            if isinstance(thought := by_id.get(item_id), ReasoningItem)
        }
        self._subagents = {
            key: subagent
            for key, item_id in chat.subagents.items()
            if isinstance(subagent := by_id.get(item_id), SubagentItem)
        }
        self._calls = {}
        for call_id, item_id in chat.calls.items():
            call, question = self._run_state.find_call(call_id), by_id.get(item_id)
            if call is not None and isinstance(question, ApprovalItem):
                self._calls[call_id] = (call, question)
        failed: Exception | None = None
        for item in reversed(self.items.copy()):
            try:
                await self._remove(item)
            except Exception as error:  # noqa: BLE001
                failed = failed or error
        is_waiting = any(
            isinstance(item, ApprovalItem) and item.status == "open"
            for item in chat.items
        )
        for item in chat.items:
            await self._restore(item, is_waiting)
            try:
                await self._add(item)
            except Exception as error:  # noqa: BLE001
                failed = failed or error
        await self._expire_questions()
        if is_waiting and not self._open_approvals():
            await self._end_open_items()
        await self._show_state()
        if chat.is_running:
            await self._show_open_end()
        if failed is not None:
            raise failed

    async def _restore(self, item: Item, is_waiting: bool) -> None:  # noqa: C901
        """Build the card of a saved item, and end what was going on.

        An approved call goes on once the other questions are answered too.
        """
        if isinstance(item, MessageItem | ReasoningItem):
            item.done = True
            message = self._run_state.find(item.id)
            if isinstance(item, MessageItem) and isinstance(message, UserMessage):
                item.attachments = files_in(message.content)
        elif isinstance(item, ToolItem) and item.status == "running":
            if not is_waiting:
                item.status, item.text = "failed", self.labels.run_ended
        elif isinstance(item, SubagentItem):
            if item.status == "running":
                item.status, item.text = "failed", self.labels.run_ended
            return
        elif isinstance(item, ApprovalItem):
            await self._build_approval(item)
            drawn = self._question_cards.get(item.id)
            if drawn is not None:
                # They were told when the question came
                drawn.calls.problems, drawn.calls.errors = [], []
            return
        if isinstance(item, ToolItem) and item.status != "done":
            return
        if isinstance(item, ActivityItem) and self._is_interface(item):
            self._read_interface(item, item.data, is_saved=True)
            shown = self._interfaces.get(item.id)
            if shown is not None:
                # Nothing runs, so a value without its answer waits for the next message
                if shown.calls.give_up("", is_over=False):
                    self._change_interface(item, shown, [])
                shown.calls.problems.clear()
                shown.calls.errors.clear()
            return
        if isinstance(item, ActivityItem) and self.is_page(item):
            item.card = pages.card_of(item, self.labels)
            return
        try:
            item.card = self._draw(item)
        except Exception:  # noqa: BLE001
            # A notice would be saved again with each visit
            _log.exception("the card for %s %r failed", item.kind, item.name)
        if isinstance(item, ActivityItem) and item.card is None:
            item.card = _activity_card(item)

    async def _expire_questions(self) -> None:  # noqa: C901
        """Close the questions of an earlier visit that cannot be answered any more."""
        gone: dict[str, ToolCall | None] = {}
        # One answer has to address all that the agent asked, so they expire together
        if any(is_expired(interrupt) for interrupt in self._interrupts.values()):
            for item_id, interrupt in self._interrupts.items():
                call_id = _call_asked_about(interrupt)
                gone[item_id] = self._run_state.find_call(call_id) if call_id else None
            self._interrupts, self._answers = {}, {}
        for call_id, (call, question) in list(self._calls.items()):
            if question.status == "open" and call.function.name not in self._tools:
                del self._calls[call_id]
                gone[question.id] = call
        for item_id, asked in gone.items():
            item = self._find(ApprovalItem, item_id)
            if item is not None:
                item.status = "expired"
                await self._build_approval(item)
                await self._change(item)
            if asked is not None:
                reason = "The question expired before the user answered."
                await self._refuse(asked, reason, "denied")
        if gone:
            waiting = {
                owner.id
                for question in self._open_approvals()
                for owner in self._owners_of(question)
            }
            for subagent in self._subagents_that("waiting"):
                if subagent.id not in waiting:
                    await self._end_subagent(subagent, "failed", self.labels.expired)

    async def _show_open_end(self) -> None:
        """Say that the last run has no end in the file."""
        store = self.conversations
        if store is not None and holds.is_held(
            store, self.user, self.thread_id, but=self
        ):
            await self._notify("info", self.labels.busy_elsewhere)
        else:
            await self._notify("info", self.labels.run_ended, retry=True)

    # What the chat shows

    async def _show(self, event: BaseEvent) -> None:  # noqa: C901
        """Show what one event changed."""
        if isinstance(event, _REASONING_EVENTS):
            await self._show_reasoning(event)
        elif isinstance(
            event, SubagentStartedEvent | SubagentFinishedEvent | SubagentErrorEvent
        ):
            await self._show_subagent(event)
        elif isinstance(event, TextMessageContentEvent):
            await self._add_text(event.message_id, event.delta)
        elif isinstance(event, TextMessageEndEvent):
            message = self._find(MessageItem, event.message_id)
            if message is not None and not message.done:
                message.done = True
                await self._change(message)
        elif (
            isinstance(
                event, ToolCallStartEvent | ToolCallEndEvent | ToolCallResultEvent
            )
            and event.tool_call_id in self._run_state.repeated_calls
        ):
            if isinstance(event, ToolCallStartEvent):
                await self._notify(
                    "error",
                    f"the call of {event.tool_call_name} is not shown or run, because "
                    "the agent gave it the id of an earlier call",
                )
        elif isinstance(event, ToolCallStartEvent):
            if self._find(ToolItem, event.tool_call_id) is None:
                # A call without an owner has that of the message it stands in
                parent = self._run_state.find(event.parent_message_id or "")
                owner = event.subagent_run_id or getattr(
                    parent, "subagent_run_id", None
                )
                await self._add(
                    ToolItem(
                        id=event.tool_call_id,
                        name=event.tool_call_name,
                        subagent=await self._owner(owner),
                    )
                )
        elif isinstance(event, ToolCallEndEvent):
            call = self._run_state.find_call(event.tool_call_id)
            tool = self._find(ToolItem, event.tool_call_id)
            if call is not None and tool is not None:
                tool.arguments = _arguments_or_empty(call)
                await self._change(tool)
        elif isinstance(event, ToolCallResultEvent):
            error = error_of(event)
            if error is None:
                await self._show_result(event.tool_call_id, event.content)
            else:
                await self._fail_call(event.tool_call_id, event.content, error)
        elif isinstance(event, StateSnapshotEvent | StateDeltaEvent):
            await self._show_state()
        elif isinstance(event, ActivitySnapshotEvent | ActivityDeltaEvent):
            await self._show_activity(event.message_id)
        elif (
            isinstance(event, MessagesSnapshotEvent)
            or isinstance(event, RunStartedEvent)
            and event.input is not None
        ):
            await self._show_messages()
        elif isinstance(event, RunErrorEvent):
            await self._end_open_items()
            await self._fail(AgentError(event.message))
        elif isinstance(event, RunFinishedEvent):
            if isinstance(event.outcome, RunFinishedCancelledOutcome):
                await self._end_open_items()
                await self._notify("info", self.labels.agent_stopped)
                return
            # An agent need not say that a sub-agent has ended
            for subagent in self._subagents_that("running", "waiting"):
                if subagent.id not in self._suspended:
                    await self._end_subagent(subagent, "done")

    async def _show_subagent(
        self, event: SubagentStartedEvent | SubagentFinishedEvent | SubagentErrorEvent
    ) -> None:
        """Show that a sub-agent starts, waits or ends."""
        item = self._subagents.get(event.subagent_run_id)
        if isinstance(event, SubagentStartedEvent):
            name = short_title(event.name)
            description = short_title(event.description or "")
            if item is None or item.status in ("done", "failed"):
                parent = await self._owner(event.parent_subagent_run_id)
                await self._add_subagent(
                    event.subagent_run_id, parent, name, description
                )
                return
            # It goes on after a question, or its first event came before its name
            item.name, item.description, item.status = name, description, "running"
            await self._change(item)
        elif item is None:
            return
        elif isinstance(event, SubagentErrorEvent):
            for call in self.items:
                if (
                    isinstance(call, ToolItem)
                    and call.subagent == item.id
                    and call.status == "running"
                ):
                    call.status, call.text = "failed", self.labels.run_ended
                    await self._change(call)
            await self._end_subagent(item, "failed", event.message)
        elif isinstance(event.outcome, SubagentFinishedSuspendedOutcome):
            self._suspended.add(item.id)
            await self._end_subagent(item, "waiting")
        else:
            await self._end_subagent(item, "done")

    async def _owner(self, subagent_id: str | None) -> str:
        """Return the item id of a sub-agent, which an agent need not have announced."""
        if subagent_id is None:
            return ""
        item = self._subagents.get(subagent_id)
        if item is None:
            item = await self._add_subagent(subagent_id)
        return item.id

    async def _add_subagent(
        self, subagent_id: str, parent: str = "", name: str = "", description: str = ""
    ) -> SubagentItem:
        """Add a sub-agent, inside its parent unless that is too deep already."""
        outer = self._find(SubagentItem, parent)
        while (
            outer and sum(1 for _ in self._owners_of(outer)) >= MAX_SUBAGENT_DEPTH - 1
        ):
            outer = self._find(SubagentItem, outer.subagent)
        item = SubagentItem(
            id=self._free_id(f"subagent-{subagent_id}"),
            name=name,
            description=description,
            subagent=outer.id if outer else "",
        )
        self._subagents[subagent_id] = item
        await self._add(item)
        return item

    async def _end_subagent(
        self,
        item: SubagentItem,
        status: Literal["waiting", "done", "failed"],
        text: str = "",
    ) -> None:
        """Say that a sub-agent waits, is done or has failed."""
        item.status, item.text = status, text
        await self._change(item)

    def _owners_of(self, item: Item) -> Iterator[SubagentItem]:
        """List the sub-agents around an item, from the inner to the outer one."""
        owner = self._find(SubagentItem, item.subagent)
        while owner is not None:
            yield owner
            owner = self._find(SubagentItem, owner.subagent)

    def _subagents_that(self, *statuses: str) -> list[SubagentItem]:
        """List the sub-agents with one of these statuses."""
        return [
            item
            for item in self.items
            if isinstance(item, SubagentItem) and item.status in statuses
        ]

    async def _remove_empty_subagents(self) -> None:
        """Take away the sub-agents that failed before they left something to see."""
        for item in reversed(self._subagents_that("failed")):
            if not any(other.subagent == item.id for other in self.items):
                await self._remove(item)

    async def _add_text(self, message_id: str, delta: str) -> None:
        """Add a piece of text to a message, which appears with its first text."""
        if not delta:
            return
        item = self._find(MessageItem, message_id)
        if item is None:
            message = self._run_state.find(message_id)
            if not isinstance(message, UserMessage | AssistantMessage):
                return
            role = "user" if isinstance(message, UserMessage) else "assistant"
            owner = await self._owner(message.subagent_run_id)
            await self._add(
                MessageItem(
                    id=message_id,
                    role=role,
                    text=delta,
                    done=False,
                    time=datetime.now(UTC),
                    subagent=owner,
                )
            )
            return
        item.text += delta
        item.done = False
        await tell_all(tuple(self._listeners), "text_added", item, delta)

    async def _show_reasoning(self, event: BaseEvent) -> None:
        """Show that the agent thinks, what it thinks, and how long it did."""
        if isinstance(event, ReasoningStartEvent):
            owner = await self._owner(event.subagent_run_id)
            item = await self._think(event.message_id, owner)
            self._open_spans.add(item.id)
        elif isinstance(event, ReasoningMessageStartEvent):
            # One span can hold several messages, and a message can come without a span
            owner = await self._owner(event.subagent_run_id)
            span = next(
                (
                    item
                    for item in self._thoughts.values()
                    if not item.done and item.subagent == owner
                ),
                None,
            )
            if span is None:
                await self._think(event.message_id, owner)
                return
            self._thoughts[event.message_id] = span
            if span.text:
                await self._add_thought(span, "\n\n")
        elif isinstance(event, ReasoningMessageContentEvent):
            await self._add_thought(self._thoughts[event.message_id], event.delta)
        elif isinstance(event, ReasoningMessageEndEvent | ReasoningEndEvent):
            item = self._thoughts[event.message_id]
            # The end of a message inside a span leaves the span open
            if isinstance(event, ReasoningEndEvent) or item.id not in self._open_spans:
                await self._end_thought(item)

    async def _think(self, message_id: str, owner: str) -> ReasoningItem:
        """Add reasoning that starts now."""
        item = ReasoningItem(
            id=self._free_id(f"reasoning-{message_id}"), subagent=owner
        )
        self._thoughts[message_id] = item
        self._thought_since[item.id] = time.monotonic()
        await self._add(item)
        return item

    async def _add_thought(self, item: ReasoningItem, delta: str) -> None:
        """Add a piece of text to reasoning."""
        item.text += delta
        await tell_all(tuple(self._listeners), "text_added", item, delta)

    async def _end_thought(self, item: ReasoningItem) -> None:
        """Note how long the agent thought."""
        if not item.done:
            self._close_thought(item)
            await self._change(item)

    def _close_thought(self, item: ReasoningItem) -> None:
        self._open_spans.discard(item.id)
        item.done = True
        item.seconds = time.monotonic() - self._thought_since.pop(item.id)

    async def _show_result(self, call_id: str, content: Any) -> None:
        """Show the result of a call on its item."""
        item = self._find(ToolItem, call_id)
        if item is None:
            return
        item.data, item.text = parse_result(content)
        # The result of a denied call says only that it was denied
        if item.status != "denied":
            item.status = "done"
            await self._set_card(item)
        await self._change(item)
        if self.a2ui is not None and item.status == "done":
            await self._show_result_interface(item)

    async def _show_state(self) -> None:
        """Show each registered part of the state whose value changed.

        The card of a part that the state no longer has goes away.
        """
        paths = [*self.cards.names("state"), *self.components.names("state")]
        for path in dict.fromkeys(paths):
            value = jsonpointer.resolve_pointer(self.state, path, _MISSING)
            item = self._find(StateItem, f"state-{path}")
            if value is _MISSING:
                if item is not None:
                    await self._remove(item)
                continue
            if item is not None and item.data == value:
                continue
            # A copy, so that a change made in place is still seen as a change
            value = deepcopy(value)
            if item is not None:
                item.data = value
                await self._set_card(item)
                await self._change(item)
                continue
            item = StateItem(id=f"state-{path}", name=path, data=value)
            await self._set_card(item)
            if item.card is not None or self.components.find("state", path):
                await self._add(item)

    async def _show_activity(self, message_id: str) -> None:
        """Show an activity after a snapshot or a patch."""
        message = self._run_state.find(message_id)
        if not isinstance(message, ActivityMessage):
            return
        name = message.activity_type
        if name.startswith(_RECORDS) and not self._has_function(name):
            return
        item = self._find(ActivityItem, message_id)
        new = item is None
        if item is None:
            owner = await self._owner(message.subagent_run_id)
            item = ActivityItem(id=message_id, subagent=owner)
        if (item.name, item.data) != (message.activity_type, message.content):
            # An app that the agent has changed says again what it has to say
            self._page_contexts.pop(item.id, None)
        item.name, item.data = message.activity_type, message.content
        if self._is_interface(item):
            self._read_interface(item, message.content)
            await self._show_interface(item)
            await self._after_drawing()
            return
        if self.is_page(item):
            item.card = pages.card_of(item, self.labels)
            await (self._add(item) if new else self._change(item))
            return
        await self._set_card(item)
        if item.card is None:
            item.card = _activity_card(item)
        await (self._add(item) if new else self._change(item))

    # Interfaces that the agent draws

    def _is_interface(self, item: ActivityItem) -> bool:
        """Tell whether the kit draws an activity, and not a function of the application."""
        return (
            self.a2ui is not None
            and item.name == interfaces.ACTIVITY
            and not self._has_function(item.name)
        )

    def _has_function(self, activity: str) -> bool:
        """Tell whether the application draws activities of a type itself."""
        return any(
            drawn.find("activity", activity) is not None
            for drawn in (self.cards, self.components)
        )

    def _read_interface(
        self, item: ActivityItem, content: Any, *, is_saved: bool = False
    ) -> None:
        """Build the interfaces of an item from the content of its activity."""
        assert self.a2ui is not None
        before = self._interfaces.pop(item.id, None)
        operations = interfaces.operations_in(content)
        if operations is None:
            values = content if isinstance(content, dict) else {}
            failed = values.get("status") in ("failed", "refused")
            text = (
                self.labels.interface_failed
                if failed
                else self.labels.interface_building
            )
            item.card = Card(
                widgets=[Text(text=text, style="danger" if failed else "muted")]
            )
            return
        # The agent sends the whole list again, and a call of the card may still be open
        shown = self._interfaces[item.id] = Interfaces(
            self.a2ui,
            self.labels,
            hear=self._hear_function,
            calls=before.calls if before is not None else None,
        )
        self._change_interface(item, shown, operations, is_saved=is_saved)

    def _change_interface(
        self,
        item: Item,
        shown: Interfaces,
        operations: list[dict[str, Any]],
        *,
        is_saved: bool = False,
    ) -> str:
        """Take changes of the agent, and draw the card of the item again.

        Returns:
            Why the interface is not shown, or an empty text.
        """
        try:
            shown.apply(operations, is_saved=is_saved)
            item.card = shown.draw()
        except InterfaceError as error:
            _log.warning("an interface of the agent is refused: %s", error)
            self._interfaces.pop(item.id, None)
            reason = fill(self.labels.interface_refused, reason=str(error))
            item.data = {"status": "refused"}
            item.card = Card(widgets=[Text(text=reason, style="danger")])
            return str(error)
        item.data = {interfaces.OPERATIONS: shown.operations()}
        return ""

    async def _show_interface(self, item: ActivityItem) -> None:
        """Add an interface to the chat, change it, or take it away once it is empty."""
        if item.id not in self._painted:
            self._painted.append(item.id)
        if item in self.items:
            if item.card is not None:
                await self._change(item)
            else:
                shown = self._interfaces.get(item.id)
                await self._remove(item)
                if shown is not None:
                    self._interfaces[item.id] = shown
        elif item.card is not None:
            await self._add(item)

    async def _end_drawing(self) -> None:
        """Say of each interface that a run began and did not draw that it has failed."""
        failed = []
        for item in self.items.copy():
            if (
                isinstance(item, ActivityItem)
                and item.id in self._painted
                and item.id not in self._interfaces
                and self._is_interface(item)
                and item.data.get("status") not in ("failed", "refused")
            ):
                item.data = {"status": "failed"}
                self._read_interface(item, item.data)
                failed.append(item)
        await _do_all([self._change(item) for item in failed])

    async def _show_result_interface(self, tool: ToolItem) -> None:
        """Draw the interface in the result of a tool, unless an activity drew it already."""
        name = f"{interfaces.ACTIVITY}-{tool.id}"
        if not self._is_interface(ActivityItem(id=name, name=interfaces.ACTIVITY)):
            return
        own = self._find(ActivityItem, name)
        if interfaces.has_failed(tool.data):
            item = own or self._new_interface(name, tool)
            item.data = {"status": "failed"}
            self._read_interface(item, item.data)
            await self._show_interface(item)
            return
        operations = interfaces.operations_in(tool.data)
        if operations is None and tool.name == interfaces.TOOL_NAME:
            # The agent has the tool itself, and its result only says that it was called
            operations = interfaces.drawn_by_call(tool.arguments)
        groups: dict[str, list[dict[str, Any]]] = {}
        for operation in operations or []:
            groups.setdefault(interfaces.surface_of(operation), []).append(operation)
        new: list[dict[str, Any]] = []
        for surface_id, operations in groups.items():
            is_new = any("createSurface" in operation for operation in operations)
            owner = self._interface_with(surface_id, in_this_turn=is_new)
            if owner is None and not is_new:
                self._hear_functions(operations)
            elif owner is not None:
                self._change_interface(owner, self._interfaces[owner.id], operations)
                await self._show_interface(owner)
            else:
                new += operations
        if new:
            await self._paint(own or self._new_interface(name, tool), new)
        await self._after_drawing()

    def _new_interface(self, wanted: str, tool: ToolItem | None = None) -> ActivityItem:
        """Return an item for an interface that has no activity of the agent."""
        return ActivityItem(
            id=self._free_id(wanted),
            name=interfaces.ACTIVITY,
            subagent=tool.subagent if tool else "",
        )

    async def _paint(self, item: ActivityItem, operations: list[dict[str, Any]]) -> str:
        """Draw new interfaces into an item, and return why they are not shown."""
        assert self.a2ui is not None
        shown = self._interfaces[item.id] = Interfaces(
            self.a2ui, self.labels, hear=self._hear_function
        )
        reason = self._change_interface(item, shown, operations)
        await self._show_interface(item)
        return reason

    def _interface_with(
        self, surface_id: str, *, in_this_turn: bool
    ) -> ActivityItem | None:
        """Return the newest item that shows an interface with this id."""
        for item in reversed(self.items):
            shown = self._interfaces.get(item.id)
            if (
                isinstance(item, ActivityItem)
                and shown is not None
                and surface_id in shown
                and (item.id in self._painted or not in_this_turn)
            ):
                return item
        return None

    def _drawing_tool(self) -> FrontendTool:
        """Make the tool with which any agent can draw."""

        async def render_a2ui(
            surfaceId: str,
            components: list[dict[str, Any]],
            data: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            assert self.a2ui is not None
            operations = interfaces.new_surface(
                surfaceId, components, data or {}, self.a2ui.catalog
            )
            owner = self._interface_with(surfaceId, in_this_turn=True)
            item = owner or self._new_interface(f"{interfaces.ACTIVITY}-{uuid4()}")
            reason = await self._paint(item, operations)
            if reason:
                # The agent hears of it and tries again
                await self._remove(item)
                raise InterfaceError(reason)
            calls = self._interfaces[item.id].calls
            problems, calls.problems = calls.problems, []
            await self._after_drawing()
            if problems:
                # At once, because the agent can still correct its interface
                return {"status": "rendered", "problems": problems}
            return {"status": "rendered"}

        description = interfaces.TOOL_DESCRIPTION
        if self.a2ui is not None and self.a2ui.catalog is not None:
            description = (
                interfaces.CATALOG_TOOL_DESCRIPTION + self.a2ui.catalog.as_text()
            )
        return FrontendTool(render_a2ui, description=description)

    async def _hide_drawing_call(self, call_id: str) -> None:
        """Take away the line of a call whose whole result the chat shows below it."""
        # An agent that restates its messages would bring the line back
        self._hidden_calls.add(call_id)
        item = self._find(ToolItem, call_id)
        if item is not None:
            await self._remove(item)

    async def _use_interface(self, item: Item, interaction: Interaction) -> None:  # noqa: C901
        """Take what the user typed and pressed in an interface of the agent."""
        # A check can wait for the agent, and the same click goes on with its answer
        for _ in range(MAX_FUNCTION_RUNS + 1):
            shown = self._interfaces[item.id]
            try:
                action = shown.act(interaction.widget_id, interaction.values)
            except InterfaceError as error:
                await self._notify(
                    "error", fill(self.labels.interface_refused, reason=str(error))
                )
                return
            if isinstance(action, UserAction) and action.kept != action.content:
                self._hidden[action.content] = action.kept
            check_waits = action is None and shown.calls.has_waited
            if isinstance(action, CardCall):
                shown.calls.running.add(action.widget_id)
            try:
                self._change_interface(item, shown, [])
                await self._change(item)
                await self._after_drawing()
                # A second click may have come while a slow channel drew the change
                if action is not None or shown.calls.has_wishes:
                    await self._after_change()
                    self._check_idle()
            except BaseException:
                shown.calls.give_up("", is_over=False)
                raise
            if isinstance(action, CardCall):
                try:
                    await self._work(self._run_card_call(item.id, action))
                except ChatBusyError:
                    # Another window works on the conversation, so nothing will answer
                    shown.calls.give_up("", is_over=False)
                    await self._draw_interface_again(item.id)
                    raise
            elif action is not None:
                await self._work(self._say(action.text, pressed=action))
            elif shown.calls.has_wishes:
                await self._work(self._ask_for_values())
                if check_waits and self._ended_well and item.id in self._interfaces:
                    item = self._find(ActivityItem, item.id) or item
                    continue
            else:
                await self._save_small_change()
                return
            break
        await self._send_waiting()

    # Functions behind a card

    def _hear_function(self, name: str, body: Any, data: Any) -> None:
        """Take a call or an answer of the agent from a list of changes."""
        call_id = body.get("functionCallId") if isinstance(body, dict) else None
        if name == ANSWER:
            for item_id, shown in self._interfaces.items():
                if isinstance(call_id, str) and shown.calls.knows(call_id):
                    shown.calls.settle(call_id, body)
                    self._settled.add(item_id)
                    return
            return
        surface_id = body.get("surfaceId") if isinstance(body, dict) else None
        if surface_id is None:
            data = {}
        elif data is None and isinstance(surface_id, str):
            owner = self._interface_with(surface_id, in_this_turn=False)
            if owner is not None:
                data = self._interfaces[owner.id].data_of(surface_id)
        if data is None:
            self._agent_calls.take(body)
        else:
            self._agent_calls.take(body, data)

    def _hear_functions(self, operations: list[dict[str, Any]]) -> None:
        """Take the calls and answers among changes that belong to no interface here."""
        for operation in operations:
            for name in (CALL, ANSWER):
                if name in operation:
                    self._hear_function(name, operation[name], None)

    async def _after_drawing(self) -> None:
        """Draw the cards again that got an answer, and pass on what went wrong in them."""
        for item_id in self._settled.copy():
            await self._draw_interface_again(item_id)
        self._settled.clear()
        for shown in [*self._interfaces.values(), *self._question_cards.values()]:
            self._agent_calls.note(shown.calls.problems)
            errors, shown.calls.errors = shown.calls.errors, []
            shown.calls.problems = []
            for error in errors:
                await self.report(error)

    async def _draw_interface_again(self, item_id: str) -> None:
        """Draw the interfaces of an item after a function behind them has an answer."""
        item, shown = self._find(ActivityItem, item_id), self._interfaces.get(item_id)
        if item is not None and shown is not None:
            self._change_interface(item, shown, [])
            await self._change(item)

    async def _run_functions(self) -> bool:
        """Run what the agent has called, and tell whether it has something to hear now."""
        is_answered = await self._agent_calls.run(self.report)
        return is_answered or any(
            shown.calls.has_wishes for shown in self._interfaces.values()
        )

    def _send_function_messages(self, *, with_wishes: bool) -> None:
        """Write the answers for the agent, and what the values of the cards ask it."""
        messages = kept = self._agent_calls.take_unheard()
        for shown in self._interfaces.values() if with_wishes else ():
            calls = shown.calls.take_wishes()
            messages = [*messages, *(call.message for call in calls)]
            kept = [*kept, *(call.without_secrets() for call in calls)]
        self._tell_agent(messages, kept)

    def _tell_agent(
        self, messages: list[dict[str, Any]], kept: list[dict[str, Any]] | None = None
    ) -> None:
        """Add a message to the agent that the chat does not show."""
        if not messages:
            return
        content = write_messages(messages)
        if kept is not None and kept != messages:
            self._hidden[content] = write_messages(kept)
        self.messages.append(UserMessage(id=str(uuid4()), content=content))

    async def _ask_for_values(self) -> None:
        """Ask the agent for the values and checks of the cards, in a run of their own."""
        await self._set_status("running")
        await self._end_retries()
        self._send_function_messages(with_wishes=True)
        await self._follow()

    async def _ask_again(self) -> None:
        """Let the cards ask again for what a broken run left out."""
        for item_id, shown in list(self._interfaces.items()):
            if shown.calls.forget_lost():
                await self._draw_interface_again(item_id)

    async def _run_card_call(self, item_id: str, call: CardCall) -> None:
        """Run the Python function of a button, and show what it returned below it."""
        self._is_in_card_call = True
        try:
            await self._set_status("running")
        finally:
            self._is_in_card_call = False
        words, is_problem = "", False
        try:
            result = call.function.run(call.arguments)
            if inspect.isawaitable(result):
                result = await result
            words = result if isinstance(result, str) else ""
        except Exception as error:  # noqa: BLE001 - code of the application
            name = call.function.name
            _log.warning("the function %s failed", name, exc_info=True)
            words, is_problem = (
                fill(self.labels.function_failed, name=self.labels.tool(name)),
                True,
            )
            # Its text can repeat a password, which must not get into the file
            reason = f"{name}: {type(error).__name__}"
            self._agent_calls.note(
                [error_message("EXECUTION_ERROR", reason, surfaceId=call.surface_id)]
            )
            await self.report(error)
        shown = self._interfaces.get(item_id)
        if shown is not None:
            shown.calls.running.discard(call.widget_id)
            if words.strip():
                shown.calls.words[call.widget_id] = (words, is_problem)
            await self._draw_interface_again(item_id)
            await self._after_drawing()
        self._ended_well = True

    async def _end_function_calls(self) -> None:
        """End the calls that the agent left without an answer, unless it asks first."""
        if self._open_approvals():
            return
        words = self.labels.function_unanswered
        ended = [
            item_id
            for item_id, shown in self._interfaces.items()
            if shown.calls.give_up(words, is_over=self._ended_well)
        ]
        await _do_all([self._draw_interface_again(item_id) for item_id in ended])

    # Pages of the agent

    def is_page(self, item: Item) -> bool:
        """Tell whether an item holds a page of the agent that the application allows.

        Args:
            item: The item.

        Returns:
            True for an MCP app or HTML, when `apps` is given and the application draws such
            an activity with no function of its own. The card of the item then holds the text
            for a channel that shows no pages.
        """
        return (
            self.apps is not None
            and isinstance(item, ActivityItem)
            and item.name in (pages.APP, pages.HTML)
            and self.cards.find("activity", item.name) is None
            and self.components.find("activity", item.name) is None
        )

    async def open_page(self, item: Item) -> Page:
        """Get the page of an item, for a frame that keeps it apart from everything else.

        Args:
            item: An item for which `is_page` is true.

        Returns:
            The page, with the servers that it may reach.

        Raises:
            PageError: There is no page, or it breaks a limit.
            AgUiKitError: The agent cannot be reached.
        """
        if self.apps is None or not isinstance(item, ActivityItem):
            raise PageError("the application shows no pages")
        with self._inside(), _sending(self):
            return await pages.read_page(
                item, self.apps, self.labels, self.agent, self.thread_id
            )

    async def call_page_tool(
        self, item: Item, name: Any, arguments: Any
    ) -> dict[str, Any]:
        """Call a tool of the MCP server for an app that the chat shows.

        Args:
            item: The item of the app.
            name: The tool, as the app named it.
            arguments: The arguments, as the app gave them.

        Returns:
            The result, as MCP describes it.

        Raises:
            PageError: `allowed_tools` does not name the tool, or the server failed.
            AgUiKitError: The agent cannot be reached.
        """
        if self.apps is None or not isinstance(item, ActivityItem):
            raise PageError("the application shows no pages")
        with self._inside(), _sending(self):
            return await pages.call_tool(
                item, name, arguments, self.apps, self.agent, self.thread_id
            )

    def set_page_context(self, item: Item, params: dict[str, Any]) -> str:
        """Take what an app tells the agent, which goes with each run from now on.

        Args:
            item: The item of the app.
            params: The parameters of `ui/update-model-context`.

        Returns:
            The text for the user to see, empty when the app took it back.

        Raises:
            PageError: `context_servers` does not name the server of the app, or the text
                breaks a limit.
        """
        servers = tuple(self.apps.context_servers) if self.apps is not None else ()
        if (
            not isinstance(item, ActivityItem)
            or item.name != pages.APP
            or pages.server_of(item) not in servers
        ):
            raise PageError("the application takes no context from this page")
        if item.id in self._quiet_pages:
            raise PageError("the user said no")
        self._page_contexts[item.id] = text = context_of(params)
        return text

    def page_context(self, item: Item) -> str:
        """Return what the agent gets from an app with the next run.

        Args:
            item: The item of the app.

        Returns:
            The text, empty for an app that tells nothing.
        """
        return self._page_contexts.get(item.id, "")

    def stop_page_context(self, item: Item) -> None:
        """Tell the agent nothing more from an app, also when the app is loaded again.

        It holds for this conversation, and for one that goes on from it. Every window hears
        of it, and the file gets it, a moment later.

        Args:
            item: The item of the app.
        """
        self._page_contexts.pop(item.id, None)
        self._quiet_pages.add(item.id)
        task = asyncio.create_task(self._tell_silence(item))
        self._late_saves.add(task)
        task.add_done_callback(self._late_saves.discard)

    async def _tell_silence(self, item: Item) -> None:
        """Show in every window that an app tells the agent nothing more, and save it."""
        thread_id = self.thread_id
        try:
            await self._change(item)
        except Exception:  # noqa: BLE001 - a page of the application
            _log.exception("a page could not show that an app is silent")
        if self.thread_id == thread_id:
            # Otherwise it was saved before the user left the conversation
            await self._save_small_change()

    def _contexts_of_pages(self) -> list[Context]:
        """Return what the apps that the chat still shows tell the agent."""
        contexts = []
        for item_id, text in list(self._page_contexts.items()):
            item = self._find(ActivityItem, item_id)
            if item is None:
                del self._page_contexts[item_id]
            elif text:
                title = f"From the page {pages.title_of(item, self.labels)!r}"
                contexts.append(Context(description=title, value=text))
        return contexts

    async def save_page_state(self, item: Item, params: dict[str, Any]) -> None:
        """Keep the state of an app with the conversation, for the next time it is shown.

        It waits for the end of a run, which saves the conversation too.

        Args:
            item: The item of the app.
            params: The parameters of `ui/set-view-state`.

        Raises:
            PageError: The state is too large, or it cannot be saved now.
        """
        state, thread_id = state_of(params), self.thread_id

        def keep() -> None:
            found = self._find(ActivityItem, item.id)
            if found is None or found.name != pages.APP or self.thread_id != thread_id:
                raise PageStateError("the page is not a part of the conversation")
            found.view_state = state

        keep()
        while self.status == "running" and not self._is_closed:
            await asyncio.sleep(_SAVED_YET)
            keep()
        try:
            async with self._newest():
                keep()
        except ChatBusyError as error:
            raise PageStateError(str(error)) from error
        if self._is_unsaved or self._is_behind:
            raise PageStateError("the conversation is not saved")

    def _page_tool(self) -> FrontendTool:
        """Make the tool with which any agent can show HTML."""

        async def show_html(title: str, html: str, text: str = "") -> dict[str, str]:
            if len(html) > MAX_PAGE_SIZE or not html.strip():
                raise PageError(
                    f"html has {len(html)} characters. Write 1 to {MAX_PAGE_SIZE}"
                )
            item = ActivityItem(
                id=self._free_id(f"{pages.HTML}-{uuid4()}"),
                name=pages.HTML,
                data={"title": title, "html": html, "text": text},
            )
            item.card = pages.card_of(item, self.labels)
            await self._add(item)
            return {"status": "shown"}

        return FrontendTool(show_html, description=pages.TOOL_DESCRIPTION)

    async def _show_messages(self) -> None:
        """Bring the items in line with messages the agent restated as a whole."""
        texts = {
            m.id: (
                "user" if isinstance(m, UserMessage) else "assistant",
                _text_of(m),
                m.subagent_run_id,
            )
            for m in self.messages
            if isinstance(m, UserMessage | AssistantMessage)
            and (_text_of(m) or _has_files(m))
        }
        shown = [i for i in self.items if isinstance(i, MessageItem)]
        gone = [i for i in shown if i.id not in texts]
        ids = {i.id for i in shown}
        for message in list(self.messages):
            if isinstance(message, AssistantMessage):
                for call in message.tool_calls or []:
                    await self._show_call(call, message.subagent_run_id)
            elif isinstance(message, ToolMessage):
                await self._complete_call(message)
            if message.id not in texts:
                continue
            role, text, subagent_id = texts[message.id]
            if message.id in ids:
                item = self._find(MessageItem, message.id)
                if item is not None and item.text != text:
                    item.text = text
                    await self._change(item)
                continue
            # Some agents give a message another id once they have stored it
            same = next((i for i in gone if i.role == role and i.text == text), None)
            if same is not None:
                gone.remove(same)
                same.id = message.id
            else:
                await self._add(
                    MessageItem(
                        id=message.id,
                        role=role,
                        text=text,
                        time=datetime.now(UTC),
                        subagent=await self._owner(subagent_id),
                        attachments=files_in(getattr(message, "content", None)),
                        pressed=_is_pressed(message),
                    )
                )
        for item in gone:
            await self._remove(item)

    async def _show_call(self, call: ToolCall, subagent_id: str | None) -> None:
        """Show a call that the agent only restated and never streamed."""
        if call.id not in self._hidden_calls and self._find(ToolItem, call.id) is None:
            await self._add(
                ToolItem(
                    id=call.id,
                    name=call.function.name,
                    arguments=_arguments_or_empty(call),
                    subagent=await self._owner(subagent_id),
                )
            )

    async def _complete_call(self, answer: ToolMessage) -> None:
        """Show a result that the agent only restated, or that it now says has failed."""
        item = self._find(ToolItem, answer.tool_call_id)
        if item is None:
            return
        if answer.error:
            if item.status in ("running", "done"):
                await self._fail_call(item.id, answer.content, answer.error)
        elif (
            item.status == "running"
            # The run before ended without it
            or (
                item.status == "failed"
                and item.text == self.labels.run_ended
                # The agent can send back what this chat told it
                and answer.content != self.labels.run_ended
            )
            or item.id in self._run_state.corrected_calls
        ):
            await self._show_result(item.id, answer.content)

    async def _fail_call(self, call_id: str, content: Any, error: str) -> None:
        """Show that a tool of the agent failed, with the reason in place of a card."""
        item = self._find(ToolItem, call_id)
        # A call that the user denied did not fail
        if item is None or item.status == "denied":
            return
        item.data, text = parse_result(content)
        reason = reason_of(error, text)
        # What the tool returned before it failed stands beside the reason
        if text in ("", reason, f"Error: {reason}"):
            item.data = None
        item.status, item.text, item.card = "failed", reason, None
        await self._change(item)

    async def _end_open_items(self) -> None:
        """Mark texts and calls that a broken run left open, so nothing seems to go on."""
        ended: list[Item] = []
        # All of them first, because a listener can fail
        for item in self.items:
            if isinstance(item, MessageItem) and not item.done:
                item.done = True
            elif isinstance(item, ReasoningItem) and not item.done:
                self._close_thought(item)
            elif isinstance(item, ToolItem | SubagentItem) and item.status == "running":
                item.status, item.text = "failed", self.labels.run_ended
            else:
                continue
            ended.append(item)
        await _do_all([self._change(item) for item in ended])

    async def _set_card(self, item: Item) -> None:
        """Draw the card of an item, or leave it without one when its function fails."""
        try:
            item.card = self._draw(item)
        except Exception as error:  # noqa: BLE001
            item.card = None
            await self._card_failed(item, error)

    def _draw(self, item: Item) -> Card | None:
        """Call the function that is registered for an item."""
        with self._inside():
            card = self.cards.draw(item)
        if card is not None and not isinstance(card, Card):
            raise TypeError(f"it returned {type(card).__name__} and not a Card")
        return card

    async def _card_failed(self, item: Item, error: Exception) -> None:
        """Say that a function of the application failed, and log where."""
        _log.error("the card for %s %r failed", item.kind, item.name, exc_info=error)
        reason = str(error).splitlines()[0] if str(error) else type(error).__name__
        await self._notify(
            "error", f"no card for the {item.kind} {item.name}: {reason}"
        )
        await self.report(error)

    async def _set_call_status(
        self, call_id: str | None, status: Literal["running", "waiting", "denied"]
    ) -> None:
        """Change the status of a tool call that is shown."""
        item = self._find(ToolItem, call_id) if call_id else None
        if item is not None:
            item.status = status
            await self._change(item)

    def _find(self, kind: type[ItemT], item_id: str) -> ItemT | None:
        """Return the item of a kind with an id."""
        for item in reversed(self.items):
            if item.id == item_id and isinstance(item, kind):
                return item
        return None

    def _free_id(self, wanted: str) -> str:
        """Return an id that no item has. An agent may use the id of a question again."""
        taken = {item.id for item in self.items}
        free, number = wanted, 2
        while free in taken:
            free, number = f"{wanted}-{number}", number + 1
        return free

    async def _add(self, item: Item) -> None:
        """Add an item at the end and tell the listeners."""
        if self._run_id and not (isinstance(item, MessageItem) and item.role == "user"):
            item.run_id = self._run_id
        self.items.append(item)
        await self._tell("item_added", item)

    async def _remove(self, item: Item) -> None:
        """Take an item away and tell the listeners."""
        self.items.remove(item)
        self._interfaces.pop(item.id, None)
        self._question_cards.pop(item.id, None)
        self._subagents = {
            key: shown for key, shown in self._subagents.items() if shown is not item
        }
        await self._tell("item_removed", item)

    def _place_of(self, message_id: str) -> int:
        """Return the place of a message, or raise an error when there is none."""
        for place, message in enumerate(self.messages):
            if message.id == message_id:
                return place
        raise ValueError(f"no message has the id {message_id!r}")

    def _answer_of(self, message_id: str) -> MessageItem:
        """Return the item of an answer, or raise an error when there is none."""
        item = self._find(MessageItem, message_id)
        if item is None or item.role != "assistant":
            raise ValueError(f"no answer has the id {message_id!r}")
        return item

    def _user_message(self, message_id: str) -> UserMessage:
        """Return a message of the user, or raise an error when there is none."""
        message = self._run_state.find(message_id)
        if not _is_of_user(message):
            raise ValueError(f"no message of the user has the id {message_id!r}")
        return message

    def _asked_before(self, message_id: str | None) -> UserMessage:
        """Return the message of the user that an answer belongs to, or the last answer."""
        end = len(self.messages)
        if message_id is not None:
            end = self._place_of(message_id)
        asked = [m for m in self.messages[:end] if _is_of_user(m)]
        if not asked:
            raise ValueError("there is no message of the user to answer again")
        return asked[-1]

    def _broken_runs(self) -> list[NoticeItem]:
        """List the notices of runs that can start again."""
        return [i for i in self.items if isinstance(i, NoticeItem) and i.retry]

    async def _cut_after(self, message_id: str) -> None:
        """Take away all that follows a message of the user, but not the shared state."""
        place = self._place_of(message_id) + 1
        gone = {message.id for message in self.messages[place:]}
        del self.messages[place:]
        self._agent_calls.forget("".join(m.model_dump_json() for m in self.messages))
        self._usage_of_turn = ("", Usage())
        first = self._find(MessageItem, message_id)
        if first is not None:
            start = self.items.index(first) + 1
        else:
            # The agent may have restated a message that the chat never showed
            start = next(
                (n for n, item in enumerate(self.items) if item.id in gone),
                len(self.items),
            )
        # From the end, so that a sub-agent goes after its items
        for item in reversed(self.items[start:]):
            if not isinstance(item, StateItem):
                await self._remove(item)

    async def _change(self, item: Item) -> None:
        """Tell the listeners that an item changed."""
        await self._tell("item_changed", item)

    async def _notify(
        self, level: Literal["info", "error"], text: str, *, retry: bool = False
    ) -> NoticeItem:
        """Add a line about the chat itself, and return it."""
        # It can hold the text of an error of the application
        text = replace_halves(text)
        notice = NoticeItem(id=str(uuid4()), level=level, text=text, retry=retry)
        await self._add(notice)
        return notice

    async def _fail(self, error: AgentError | StreamError) -> None:
        """Say that a run broke, offer to start it again, and tell the application."""
        await self._notify("error", str(error), retry=True)
        await self.report(error)

    async def report(self, error: Exception) -> None:
        """Give an error to the `on_error` of the application, for example one of its own part.

        Args:
            error: The error. One that `on_error` raises itself goes to the log.
        """
        if self._on_error is None:
            return
        try:
            with self._inside():
                await _call(self._on_error, error)
        except Exception:  # noqa: BLE001
            _log.exception("the function for errors failed")

    async def _end_retries(self) -> None:
        """Offer no second try for an old run once the conversation went on."""
        broken = self._broken_runs()
        for notice in broken:
            notice.retry = False
        await _do_all([self._change(notice) for notice in broken])

    async def _set_status(self, status: Status) -> None:
        """Change the status and work out the suggestions that go with it."""
        self.status = status
        self._turned.set()
        self._stop_suggesting()
        self.suggestions = []
        if status == "idle" and not callable(self._suggest):
            self.suggestions = list(self._suggest or [])
        elif status == "idle" and not self._is_closed:
            try:
                offered = self._suggest(self)  # type: ignore[operator]
            except Exception as error:  # noqa: BLE001
                await self._suggestions_failed(error)
            else:
                if inspect.isawaitable(offered):
                    self._suggesting = asyncio.create_task(self._offer_later(offered))
                else:
                    self.suggestions = _suggested(offered)
        await self._tell_status()

    async def _offer_later(self, offered: Awaitable[Any]) -> None:
        """Offer suggestions once they are there, unless the user went on meanwhile."""
        with self._inside():
            try:
                suggestions = _suggested(await offered)
            except Exception as error:  # noqa: BLE001
                await self._suggestions_failed(error)
                return
            # A function may go on after it was cancelled
            is_late = self._suggesting is not asyncio.current_task()
            if self.status == "idle" and suggestions and not is_late:
                self.suggestions = suggestions
                await self._tell_status()

    async def _suggestions_failed(self, error: Exception) -> None:
        """Go on without suggestions, and tell the application why."""
        _log.error("the function for suggestions failed", exc_info=error)
        await self.report(error)

    def _stop_suggesting(self) -> None:
        """Give up suggestions for an answer that is not the last one any more."""
        if (
            self._suggesting is not None
            and self._suggesting is not asyncio.current_task()
        ):
            self._suggesting.cancel()
        self._suggesting = None

    async def _tell_status(self) -> None:
        """Tell the listeners the status, or that the list of conversations changed."""
        self._told_status = status = self.status
        suggestions = self.suggestions
        # A listener can change the status, which all of them then know already
        await tell_all(
            (
                one
                for one in tuple(self._listeners)
                if self.status == status and self.suggestions is suggestions
            ),
            "status_changed",
            status,
            suggestions,
        )


_CALLERS: WeakKeyDictionary[asyncio.Task[Any], asyncio.Task[Any]] = WeakKeyDictionary()
"""The task that started another one and waits for its end, by that other one."""


def start_for_caller(work: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
    """Do something in a task of its own, for whose end the caller waits.

    Args:
        work: What to do.

    Returns:
        The task. It may do what only the caller may, see `acts_for`.
    """
    task = asyncio.create_task(work)
    caller = asyncio.current_task()
    if caller is not None:
        _CALLERS[task] = caller
    return task


def acts_for(holder: asyncio.Task[Any] | None) -> bool:
    """Tell whether the present task has the turn of another one.

    Args:
        holder: The task that has the turn, or None.

    Returns:
        True for the task itself, and for one that it started and waits for.
    """
    task = asyncio.current_task() if holder is not None else None
    while task is not None and task is not holder:
        task = _CALLERS.get(task)
    return task is not None


async def tell_all(listeners: Iterable[Any], change: str, *what: Any) -> None:
    """Tell all listeners of a change, also after one of them has failed.

    Args:
        listeners: The listeners. Each one is taken once the one before it knows.
        change: Their method.
        *what: What the method takes.

    Raises:
        Exception: The first error of a listener, once all of them know.
    """

    async def tell(listener: Any) -> None:
        await getattr(listener, change)(*what)

    await _do_all(tell(listener) for listener in listeners)


class _Patience:
    """How long a caller that was given up still waits for the pages.

    That is a second after the last change that a page has shown, because a page can hang.
    """

    def __init__(self) -> None:
        self.task = asyncio.current_task()
        self._until: float | None = None
        self._open: list[asyncio.Timeout] = []
        # What an inner `_do_all` raised at its end, and its time
        self._raised: tuple[asyncio.CancelledError, float | None] | None = None

    def give_up(self, error: asyncio.CancelledError) -> None:
        """Start the time. It goes on when it has started already."""
        if self._until is None and self._raised and self._raised[0] is error:
            self._until = self._raised[1]
        if self._until is None:
            self._until = asyncio.get_running_loop().time() + 1

    async def do_inside(self, works: Iterable[Coroutine[Any, Any, Any]]) -> None:
        """Do what an inner `_do_all` has to do.

        The outer one goes on without a limit when what called the inner one had a time
        limit of its own, and takes the error.
        """
        has_time = self._until is not None
        try:
            await _do_each(works, self)
        except asyncio.CancelledError as error:
            self._raised = (error, self._until)
            raise
        finally:
            if not has_time:
                self._until = None

    async def wait_for(self, work: Coroutine[Any, Any, Any]) -> None:
        """Do something, for a limited time when the caller is given up already."""
        if self._until is None:
            await work
            return
        async with asyncio.timeout_at(self._until) as timeout:
            self._open.append(timeout)
            try:
                await work
            finally:
                self._open.remove(timeout)
        now = asyncio.get_running_loop().time()
        if now < self._until:
            self._until = now + 1
            for timeout in self._open:
                timeout.reschedule(self._until)


_PATIENCE: ContextVar[_Patience | None] = ContextVar("_PATIENCE", default=None)
"""The time of the outer `_do_all`, for one that runs as a part of it."""


async def _do_all(works: Iterable[Coroutine[Any, Any, Any]]) -> None:
    """Do one after the other, also after an error, and raise the first error at the end.

    When the caller is given up meanwhile, the rest is done too, so that no page misses it.
    `_Patience` says for how long.
    """
    patience = _PATIENCE.get()
    if patience is not None and patience.task is asyncio.current_task():
        await patience.do_inside(works)
        return
    patience = _Patience()
    token = _PATIENCE.set(patience)
    try:
        await _do_each(works, patience)
    finally:
        _PATIENCE.reset(token)


async def _do_each(
    works: Iterable[Coroutine[Any, Any, Any]], patience: _Patience
) -> None:
    """Do what `_do_all` says, within the time of `patience`."""
    failed: Exception | None = None
    given_up: asyncio.CancelledError | None = None
    for work in works:
        try:
            await patience.wait_for(work)
        except asyncio.CancelledError as error:
            given_up = error
            patience.give_up(error)
        except Exception as error:  # noqa: BLE001 - a page of the application
            if failed is None:
                failed = error
            else:
                _log.error("another change could not be shown", exc_info=error)
    if given_up is not None:
        if failed is not None:
            _log.error("a change could not be shown", exc_info=failed)
        raise given_up
    if failed is not None:
        raise failed


async def outlast(work: asyncio.Future[Any]) -> bool:
    """Wait for the end of something, also when the caller is given up meanwhile.

    Args:
        work: What to wait for. Its error is not raised.

    Returns:
        Whether the caller was given up. It then raises `asyncio.CancelledError`.
    """
    is_given_up = False
    while not work.done():
        try:
            await asyncio.wait({work})
        except asyncio.CancelledError:
            is_given_up = True
    return is_given_up


async def _call(function: Callable[..., Any | Awaitable[Any]], *arguments: Any) -> Any:
    """Call a function of the application, which may be async."""
    result = function(*arguments)
    return await result if inspect.isawaitable(result) else result


def _suggested(offered: Any) -> list[str]:
    """Read what a function for suggestions returned."""
    # The text of a model would otherwise become one suggestion for each letter
    if isinstance(offered, str):
        return [offered] if offered.strip() else []
    return [str(text) for text in offered or []]


def _is_of_user(message: Message | None) -> TypeGuard[UserMessage]:
    """Tell whether the user wrote a message, and not an agent for its sub-agent."""
    return isinstance(message, UserMessage) and message.subagent_run_id is None


def _is_answer(message: Message) -> bool:
    """Tell whether a message is text or reasoning of the agent, without a tool call."""
    if isinstance(message, AssistantMessage):
        return not message.tool_calls
    return isinstance(message, ReasoningMessage)


def _call_asked_about(interrupt: Interrupt) -> str | None:
    """Return the id of the call an interrupt is about.

    Google ADK asks with a call of its own, `adk_request_confirmation`, and its
    integration names the call that waits only in the metadata.
    """
    match interrupt.metadata:
        case {"adk": {"originalFunctionCall": {"id": str(call_id)}}}:
            return call_id
    return interrupt.tool_call_id


def _arguments_or_empty(call: ToolCall) -> dict[str, Any]:
    """Return the arguments of a call to show, empty when the agent sent no valid JSON."""
    try:
        return parse_arguments(call.function.arguments)
    except ValueError:
        return {}


def _text_of(message: UserMessage | AssistantMessage) -> str:
    """Return the text of a message, and what the button says for a pressed one."""
    if isinstance(message.content, str):
        if isinstance(message, UserMessage):
            shown = interfaces.shown_text(message.content)
            return message.content if shown is None else shown
        return message.content
    parts = message.content or []
    return "\n".join(part.text for part in parts if part.type == "text")


def _is_pressed(message: Message | None) -> bool:
    """Tell whether a message is about a pressed button of an interface."""
    return (
        isinstance(message, UserMessage)
        and isinstance(message.content, str)
        and interfaces.shown_text(message.content) is not None
    )


def _has_files(message: UserMessage | AssistantMessage) -> bool:
    """Tell whether a message holds a file, without reading it."""
    parts = message.content if isinstance(message.content, list) else []
    return any(part.type != "text" for part in parts)


def _with_text(content: Any, text: str) -> Any:
    """Return the content of a message with another text, and its files as they are."""
    if isinstance(content, str):
        return text
    files = [part for part in content if part.type != "text"]
    return [TextInputContent(text=text), *files]


def _label_of(item: Item | None, widget_id: str) -> str | None:
    """Return the label of a button, which a click without a value sends."""
    for widget in item.card.actions() if item and item.card else []:
        # A list or a box always has a value to send, so its label is no answer
        if widget.id == widget_id and not isinstance(widget, Box):
            return widget.label
    return None


def _activity_card(item: ActivityItem) -> Card:
    """Build the card of an activity without a function of its own."""
    title = item.name.replace("_", " ").replace("-", " ").capitalize() or "Activity"
    simple = {
        key: value
        for key, value in item.data.items()
        if isinstance(value, str | int | float) or value is None
    }
    header = Header(text=title)
    return Card(widgets=[header, Fields.from_mapping(simple)] if simple else [header])
