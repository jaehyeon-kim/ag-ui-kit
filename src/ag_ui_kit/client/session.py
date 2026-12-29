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
)
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol, TypeGuard, TypeVar
from uuid import uuid4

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
from ag_ui_kit.client.a2ui import A2UI, Interfaces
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
    StoreError,
    StreamError,
)
from ag_ui_kit.client.inspector import InspectedTool, Inspector, text_of
from ag_ui_kit.client.interrupts import (
    APPROVE,
    CANCEL,
    DENY,
    SUBMIT,
    approval_card,
    approval_controls,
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
from ag_ui_kit.client.json_text import replace_texts
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.client.media import Media
from ag_ui_kit.client.registry import ComponentRegistry
from ag_ui_kit.client.run_state import RunState
from ag_ui_kit.client.saved import SavedChat, read_chat, write_chat
from ag_ui_kit.client.store import Conversation, ConversationStore, short_title
from ag_ui_kit.client.tools import FrontendTool, as_text, parse_arguments, parse_result
from ag_ui_kit.config import (
    CAPABILITIES_TIMEOUT,
    DEFAULT_TITLE,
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

ActionHandler = Callable[[Interaction, "ChatSession"], Any]
"""Runs when the user clicks a button. It may be async."""

MessageHandler = Callable[[MessageItem, "ChatSession"], Any]
"""Takes an answer that the user rated or chose an action for. It may be async."""

ErrorHandler = Callable[[Exception], Any]
"""Takes an error of a run, a front-end tool or a card. It may be async."""

_ANSWERS: dict[str, Literal["approved", "denied", "answered", "cancelled"]] = {
    APPROVE: "approved",
    DENY: "denied",
    SUBMIT: "answered",
    CANCEL: "cancelled",
}
_MISSING = object()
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
        headers: Mapping[str, str] | None = None,
        labels: Labels | None = None,
        message_actions: Mapping[str, MessageHandler] | None = None,
        on_rating: MessageHandler | None = None,
        on_error: ErrorHandler | None = None,
        conversations: ConversationStore | None = None,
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
            headers: Headers for every request to an address, such as an authorization.
                With several agents, each address gets them.
            labels: The texts of the interface, for another language.
            message_actions: Functions of an answer and the session, by the label of the
                button that each answer shows for them.
            on_rating: Takes an answer that the user rated good or bad, with the session.
                Without it, no rating is asked for.
            on_error: Takes each error of a run, a front-end tool or a card, for example to
                report it.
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
            ValueError: `headers` is given without an address, two tools or two commands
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
                agent=HttpAgent(entry, headers=headers)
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
        self.conversations = conversations
        """Where the conversation is kept, or None."""
        self.user = user
        """Whose conversations the session sees."""
        # Copies, because an application gives the same value to the chat of each user, an
        # agent may change it in place, and a new conversation starts from it
        self._first_state = deepcopy(state)
        self._run_state = RunState(state=deepcopy(state))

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
        self._inside: Callable[[], AbstractContextManager[Any]] = nullcontext
        """What the functions of the application run in. A page sets it, so that a front-end
        tool or `on_error` can use its toolkit."""
        # Two answers of the user are taken one after the other
        self._answering = asyncio.Lock()
        # What each open or answered question came from, with the values of its form
        self._interrupts: dict[str, Interrupt] = {}
        self._calls: dict[str, tuple[ToolCall, ApprovalItem]] = {}
        self._answers: dict[str, ResumeEntry] = {}
        # The answers that no run took yet
        self._unsent: list[ResumeEntry] = []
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
        files = tuple(attachments)
        if text.strip() or files:
            await self._check_files(files)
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
                answer = await _call(command.run, found[1], self)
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
        files = tuple(attachments)
        if not text.strip() and not files:
            return
        await self._check_files(files)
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
        self._check_idle()
        if not self._broken_runs():
            raise ValueError("the last run did not end with an error")
        await self._work(self._try_again())
        await self._send_waiting()

    async def rate(self, message_id: str, rating: Literal["up", "down"] | None) -> None:
        """Keep what the user thinks of an answer, and tell the application.

        Args:
            message_id: The answer.
            rating: `up` for a good one, `down` for a bad one, None to take it back.

        Raises:
            ChatBusyError: Another window has a run in this conversation.
            ValueError: No answer has this id.
        """
        async with self._newest():
            item = self._answer_of(message_id)
            item.rating = rating
            await self._change(item)
        if self.on_rating is not None:
            await _call(self.on_rating, item, self)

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
        await _call(action, self._answer_of(message_id), self)

    async def stop(self) -> None:
        """Stop the run that is going, or cancel the approvals that are open.

        AG-UI wants an answer to every interrupt, so cancelled approvals go to the agent,
        which may then say something about them.
        """
        self._stops += 1
        if await self._cancel_task() or self._is_inside():
            return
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
            if self.status != "waiting" or not await self._can_answer():
                return
            for item in self._open_approvals():
                await self._answer(item, "cancelled", {})
        await self._continue()

    async def _cancel_task(self) -> bool:
        """Cancel the run that is going, and return whether there was one."""
        task = self._task
        if task is None or task.done():
            return False
        task.cancel()
        await asyncio.wait({task})
        return True

    async def interact(self, interaction: Interaction) -> None:
        """Take what the user did with a widget.

        An answer to a question whose run is still being saved waits for the end of the run.

        Args:
            interaction: The item, the widget and the values of its card.

        Raises:
            ChatBusyError: A run is going, or an approval is open and this is not its answer.
        """
        item = next((i for i in self.items if i.id == interaction.item_id), None)
        answer = _ANSWERS.get(interaction.widget_id)
        if isinstance(item, ApprovalItem) and answer is not None:
            if self._is_inside():
                # The run waits for what called this, so neither would end
                self._check_not_running()
            # Both can change while another answer holds the lock
            stops, thread_id = self._stops, self.thread_id
            async with self._answering:
                if not await self._waits_for_answer(item, stops, thread_id):
                    return
                if not await self._can_answer():
                    return
                item = self._find(ApprovalItem, interaction.item_id)
                if item is not None and item.status == "open":
                    await self._answer(item, answer, interaction.values)
                if self._open_approvals():
                    await self._save()
                    self._release()
                    return
            await self._continue()
            return
        self._check_idle()
        if item is not None and item.id in self._interfaces:
            # Before the actions of the application, whose names an agent must not reach
            await self._use_interface(item, interaction)
            return
        handler = self._actions.get(interaction.widget_id)
        if handler is not None:
            await _call(handler, interaction, self)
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
            self._run_state.state = state
            await self._show_state()

    async def list_conversations(
        self, *, limit: int | None = None
    ) -> list[Conversation]:
        """List the conversations of the user, the one with the latest change first.

        A conversation is in the list from its first message on.

        Args:
            limit: How many to return at most. None returns all.

        Returns:
            The conversations, empty for a session that keeps none.

        Raises:
            StoreError: The file cannot be read.
        """
        if self.conversations is None:
            return []
        return await asyncio.to_thread(
            self.conversations.list_conversations, self.user, limit=limit
        )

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
        self._check_not_running()
        await self._switch(SavedChat(state=deepcopy(self._first_state)))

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
        self._check_not_running()
        store = self._store()
        name = await asyncio.to_thread(store.agent_of, self.user, conversation_id)
        # A chat that had a single agent before has no name for it
        name = name or next(iter(self._seats))
        if name not in self._seats:
            raise StoreError(
                f"the conversation belongs to the agent {name!r}, which is not here"
            )
        found = await asyncio.to_thread(store.load, self.user, conversation_id)
        # A run may have started while the file was read
        self._check_not_running()
        assert found is not None, "every saved conversation has a revision above 0"
        revision, content = found
        chat = read_chat(content)
        if name != self.agent_name:
            self._leave_for(name)
        await self._switch(chat, conversation_id, revision)

    async def rename(self, conversation_id: str, title: str) -> None:
        """Give a conversation another title.

        Args:
            conversation_id: The conversation.
            title: The new title.

        Raises:
            StoreError: The user has no such conversation, or the file cannot be written.
            ValueError: The title is empty.
        """
        await asyncio.to_thread(self._store().rename, self.user, conversation_id, title)
        await self._tell_status()

    async def delete(self, conversation_id: str) -> None:
        """Delete a conversation. When it is the open one, a new one starts.

        Args:
            conversation_id: The conversation.

        Raises:
            ChatBusyError: A run of this conversation is going.
            StoreError: The file cannot be written.
        """
        store = self._store()
        if conversation_id == self.thread_id:
            self._check_not_running()
        if store.is_held(self.user, conversation_id):
            raise ChatBusyError(self.labels.busy_elsewhere)
        await asyncio.to_thread(store.delete, self.user, conversation_id)
        for seat in self._seats.values():
            if seat.thread_id == conversation_id:
                seat.chat = None
        if conversation_id == self.thread_id:
            await self.new()
        else:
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
        self.status = "running"
        self._ended_well = False
        self._painted.clear()
        self._task = task = asyncio.create_task(self._take(steps, catch_up))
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
                task.cancel()
                await asyncio.wait({task})
                self._ended_well = False
                self._is_ending = True
                self._is_unended = False
                await self._to_the_end(self._end_work(task))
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

        task = asyncio.create_task(inside())
        self._endings.add(task)
        task.add_done_callback(self._endings.discard)
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            await asyncio.wait({task})
            if not task.cancelled() and (error := task.exception()):
                _log.error("an error after the chat was given up", exc_info=error)
            raise

    async def _end_work(self, task: asyncio.Task[None]) -> None:
        """Close what the steps left open, save it, and take what comes next."""
        error = None if task.cancelled() else task.exception()
        # Another window works on the conversation, or has a question open in it
        is_refused = isinstance(error, ChatBusyError)
        try:
            if task.cancelled():
                await self._cancel_questions()
                try:
                    await self._end_open_items()
                    await self._notify("info", self.labels.stopped)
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
                    await self._end_drawing()
                except Exception:  # noqa: BLE001
                    _log.exception("an unfinished interface could not be shown")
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
        message = UserMessage(id=str(uuid4()), content=content)
        self.messages.append(message)
        await self._add(
            MessageItem(
                id=message.id,
                role="user",
                text=text,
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
        message = message.model_copy(
            update={"content": _with_text(message.content, text)}
        )
        self.messages.append(message)
        files = shown.attachments if shown is not None else ()
        await self._add(
            MessageItem(id=message_id, role="user", text=text, attachments=files)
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
        await self._save(is_running=True)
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
            if self._open_approvals() or not answered:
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
        ]
        run_input = RunAgentInput(
            thread_id=self.thread_id,
            run_id=str(uuid4()),
            protocol_version=PROTOCOL_VERSION,
            state=self.state,
            # The agent made the activities, and models have no message for them
            messages=[m for m in self.messages if not isinstance(m, ActivityMessage)],
            tools=[tool.definition() for tool in self._offered_tools().values()],
            context=context,
            forwarded_props={},
            resume=self._unsent or None,
        ).model_copy(deep=True)
        self._sent = len(self.messages)
        self._resume, self._unsent = self._unsent, []
        self._run_state.interrupts = []
        self._suspended.clear()
        self._is_refused = False
        pending: list[str] | None = []
        with self._inspected() as inspect_event:
            async for event in self.agent.run(run_input):
                inspect_event(event)
                self._run_state.apply(event, _log.warning)
                await self._show(event)
                if isinstance(event, RunStartedEvent):
                    pending = []
                elif isinstance(event, RunErrorEvent):
                    pending = None
                    self._is_refused = len(self.messages) <= self._sent
                elif isinstance(event, RunFinishedEvent):
                    if isinstance(event.outcome, RunFinishedCancelledOutcome):
                        pending = None
                    elif isinstance(event.outcome, RunFinishedSuccessOutcome):
                        pending = list(event.outcome.pending_tool_call_ids or [])
        return pending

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
            result = await tool.run(parse_arguments(call.function.arguments))
            text = as_text(result)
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
        item = ApprovalItem(
            id=self._free_id(interrupt.id),
            name=call.function.name if call else "",
            message=interrupt.message or interrupt.reason,
            arguments=_arguments_or_empty(call) if call else {},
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

    async def _build_approval(self, item: ApprovalItem) -> None:
        """Build the card of a question from its status."""
        item.controls = approval_controls(
            item, self._interrupts.get(item.id), self.labels
        )
        try:
            item.card = approval_card(item, self._draw(item), self.labels)
        except Exception as error:  # noqa: BLE001
            await self._card_failed(item, error)
            item.card = approval_card(item, None, self.labels)

    async def _answer(
        self,
        item: ApprovalItem,
        status: Literal["approved", "denied", "answered", "cancelled"],
        values: dict[str, Any],
    ) -> None:
        """Take the user's answer to one question."""
        interrupt = self._interrupts.get(item.id)
        item.status = "expired" if is_expired(interrupt) else status
        if interrupt is not None:
            try:
                self._answers[item.id] = resume_entry(
                    item, interrupt, values, self.labels
                )
            except ValueError as error:
                item.status = "open"
                await self._notify("error", str(error))
                return
            going_on = item.status in ("approved", "answered")
            await self._set_call_status(
                _call_asked_about(interrupt), "running" if going_on else "denied"
            )
        await self._build_approval(item)
        await self._change(item)

    async def _continue(self) -> None:
        """Send the answers once every question has one."""
        # Two answers at the same time both find that no question is open
        if self.status != "waiting":
            return
        calls, self._unsent = list(self._calls.values()), list(self._answers.values())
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
                await self._set_call_status(call.id, "running")
                await self._execute(self._tools[call.function.name], call)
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
        for item in self._open_approvals():
            item.status = "cancelled"
            await self._build_approval(item)
            await self._change(item)
        for tool in self.items:
            if isinstance(tool, ToolItem) and tool.status == "waiting":
                await self._set_call_status(tool.id, "denied")
        for subagent in self._subagents_that("waiting"):
            await self._end_subagent(subagent, "failed", self.labels.run_ended)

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

    def _store(self) -> ConversationStore:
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
        if store is not None and not store.hold(self.user, self.thread_id, self):
            raise ChatBusyError(self.labels.busy_elsewhere)

    def _release(self) -> None:
        """Let other sessions have the conversation."""
        if self.conversations is not None:
            self.conversations.release(self)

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

    async def _waits_for_answer(
        self, item: ApprovalItem, stops: int, thread_id: str
    ) -> bool:
        """Tell whether a question takes an answer, once its run has ended.

        A channel shows the question before the run is saved, so the user can be faster. A
        stop, another conversation or the end of the session since the click leaves the
        answer out.

        Args:
            item: The question.
            stops: `_stops` at the click.
            thread_id: The conversation at the click.
        """

        def is_as_clicked() -> bool:
            return (
                not self._is_closed
                and self._stops == stops
                and self.thread_id == thread_id
            )

        while self.status == "running" and item.status == "open" and is_as_clicked():
            await self._until_turned()
        # The status is another one for a second click, which a slow channel lets through
        return is_as_clicked() and item.status == "open" and self.status == "waiting"

    async def _until_turned(self) -> None:
        """Wait until a run starts, the status changes or the session closes.

        Only the holder of `_answering` waits here.
        """
        self._turned.clear()
        await self._turned.wait()

    def _is_inside(self) -> bool:
        """Tell whether the caller is a part of the run, which waits for it."""
        return asyncio.current_task() in {self._task, *self._endings}

    async def _can_answer(self) -> bool:
        """Take the conversation for an answer to its questions, if they are still open."""
        self.status = "running"
        try:
            self._hold()
            changed = await self._catch_up()
        except BaseException:
            self.status = "waiting"
            self._release()
            raise
        if changed and not self._open_approvals():
            self._release()
            await self._set_status("idle")
            return False
        self.status = "waiting"
        return True

    @asynccontextmanager
    async def _newest(self) -> AsyncIterator[None]:
        """Read what another window added before a small change, and save the change."""
        if self.status == "running" or not self._revision:
            # A run saves it at its end, and before the first one there is no file
            yield
            return
        before: Status = self.status
        self.status, is_changed = "running", False
        try:
            self._hold()
            is_changed = await self._catch_up()
            yield
            await self._save(as_copy=False)
        finally:
            self._release()
            self.status = before
            if is_changed:
                await self._set_status("waiting" if self._open_approvals() else "idle")
            elif self.waiting:
                # A message that came meanwhile
                await self._tell_status()

    async def _save_small_change(self) -> None:
        """Save what changed between two runs. A run that is going saves it at its end."""
        if self.status != "running" and self._revision:
            await self._save(as_copy=False)

    async def _save(self, *, is_running: bool = False, as_copy: bool = True) -> None:
        """Write the conversation to its file, which a chat without messages does not need."""
        store = self.conversations
        if store is not None and self.messages:
            # Otherwise the session would not know what the file holds
            await self._to_the_end(self._save_in(store, is_running, as_copy))

    async def _save_in(
        self, store: ConversationStore, is_running: bool, as_copy: bool
    ) -> None:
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
            self._is_unsaved = False
            self._revision += saved

    async def _write(self, store: ConversationStore, is_running: bool) -> bool:
        """Write the conversation, unless the file holds a newer one."""
        first = next((m for m in self.messages if _is_of_user(m)), None)
        title = ""
        if first is not None:
            files = files_in(first.content)
            title = short_title(_text_of(first)) or (files[0].name if files else "")
        content = write_chat(self._chat(is_running=is_running))
        return await asyncio.to_thread(
            store.save,
            self.user,
            self.thread_id,
            replace_texts(content, self._hidden) if self._hidden else content,
            revision=self._revision,
            title=title or self.title,
            agent=self.agent_name,
        )

    def _chat(self, *, is_running: bool = False) -> SavedChat:
        """Return what the session needs to go on with this conversation."""
        return SavedChat(
            messages=self.messages,
            state=self.state,
            items=self.items.copy(),
            interrupts=self._interrupts,
            calls={key: item.id for key, (_, item) in self._calls.items()},
            answers=self._answers,
            resume=self._resume,
            unsent=self._unsent,
            hidden_calls=sorted(self._hidden_calls),
            sent=self._sent,
            thoughts={key: item.id for key, item in self._thoughts.items()},
            subagents={key: item.id for key, item in self._subagents.items()},
            is_running=is_running,
        )

    async def _switch(
        self, chat: SavedChat, thread_id: str | None = None, revision: int = 0
    ) -> None:
        """Show another conversation in place of the one that is open."""
        self.status = "running"
        try:
            await self._start_or_stop()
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

        self._task = task = asyncio.create_task(inside())
        try:
            await asyncio.wait({task})
        finally:
            task.cancel()
        if not task.cancelled():
            task.result()

    async def _fill(self, chat: SavedChat, thread_id: str, revision: int) -> None:
        """Take a conversation as it was saved, and show its items."""
        for item in reversed(self.items.copy()):
            await self._remove(item)
        self.thread_id, self._revision = thread_id, revision
        self._run_state = RunState(chat.messages, chat.state)
        self._resume, self._sent = chat.resume, chat.sent
        self._unsent, self._hidden_calls = chat.unsent, set(chat.hidden_calls)
        self._answers, self._interrupts = chat.answers, chat.interrupts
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
        for item in chat.items:
            await self._restore(item)
            await self._add(item)
        await self._expire_questions()
        await self._show_state()
        if chat.is_running:
            await self._show_open_end()

    async def _restore(self, item: Item) -> None:
        """Build the card of a saved item, and end what was going on."""
        if isinstance(item, MessageItem | ReasoningItem):
            item.done = True
            message = self._run_state.find(item.id)
            if isinstance(item, MessageItem) and isinstance(message, UserMessage):
                item.attachments = files_in(message.content)
        elif isinstance(item, ToolItem) and item.status == "running":
            item.status, item.text = "failed", self.labels.run_ended
        elif isinstance(item, SubagentItem):
            if item.status == "running":
                item.status, item.text = "failed", self.labels.run_ended
            return
        elif isinstance(item, ApprovalItem):
            await self._build_approval(item)
            return
        if isinstance(item, ToolItem) and item.status != "done":
            return
        if isinstance(item, ActivityItem) and self._is_interface(item):
            self._read_interface(item, item.data, is_saved=True)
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

    async def _expire_questions(self) -> None:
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
        if store is not None and store.is_held(self.user, self.thread_id):
            await self._notify("info", self.labels.busy_elsewhere)
        else:
            await self._notify("info", self.labels.run_ended, retry=True)

    # What the chat shows

    async def _show(self, event: BaseEvent) -> None:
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
            await self._show_result(event.tool_call_id, event.content)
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
                    id=message_id, role=role, text=delta, done=False, subagent=owner
                )
            )
            return
        item.text += delta
        item.done = False
        for listener in self._listeners:
            await listener.text_added(item, delta)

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
        for listener in self._listeners:
            await listener.text_added(item, delta)

    async def _end_thought(self, item: ReasoningItem) -> None:
        """Note how long the agent thought."""
        if not item.done:
            self._open_spans.discard(item.id)
            item.done = True
            item.seconds = time.monotonic() - self._thought_since.pop(item.id)
            await self._change(item)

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
        item = self._find(ActivityItem, message_id)
        new = item is None
        if item is None:
            owner = await self._owner(message.subagent_run_id)
            item = ActivityItem(id=message_id, subagent=owner)
        item.name, item.data = message.activity_type, message.content
        if self._is_interface(item):
            self._read_interface(item, message.content)
            await self._show_interface(item)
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
            and self.cards.find("activity", item.name) is None
            and self.components.find("activity", item.name) is None
        )

    def _read_interface(
        self, item: ActivityItem, content: Any, *, is_saved: bool = False
    ) -> None:
        """Build the interfaces of an item from the content of its activity."""
        assert self.a2ui is not None
        self._interfaces.pop(item.id, None)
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
        shown = self._interfaces[item.id] = Interfaces(self.a2ui, self.labels)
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
                await self._change(item)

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
            if owner is not None:
                self._change_interface(owner, self._interfaces[owner.id], operations)
                await self._show_interface(owner)
            elif is_new:
                new += operations
        if new:
            await self._paint(own or self._new_interface(name, tool), new)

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
        shown = self._interfaces[item.id] = Interfaces(self.a2ui, self.labels)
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
        ) -> dict[str, str]:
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

    async def _use_interface(self, item: Item, interaction: Interaction) -> None:
        """Take what the user typed and pressed in an interface of the agent."""
        shown = self._interfaces[item.id]
        try:
            action = shown.act(interaction.widget_id, interaction.values)
        except InterfaceError as error:
            await self._notify(
                "error", fill(self.labels.interface_refused, reason=str(error))
            )
            return
        if action is not None and action.kept != action.content:
            self._hidden[action.content] = action.kept
        self._change_interface(item, shown, [])
        await self._change(item)
        if action is None:
            await self._save_small_change()
            return
        # A second click may have come while a slow channel drew the change
        self._check_idle()
        await self._work(self._say(action.text, pressed=action))
        await self._send_waiting()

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
        with self._inside():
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
        with self._inside():
            return await pages.call_tool(
                item, name, arguments, self.apps, self.agent, self.thread_id
            )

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
        """Show a result that the agent only restated and never streamed."""
        item = self._find(ToolItem, answer.tool_call_id)
        if item is not None and item.status == "running":
            await self._show_result(item.id, answer.content)

    async def _end_open_items(self) -> None:
        """Mark texts and calls that a broken run left open, so nothing seems to go on."""
        for item in self.items:
            if isinstance(item, MessageItem) and not item.done:
                item.done = True
                await self._change(item)
            elif isinstance(item, ReasoningItem):
                await self._end_thought(item)
            elif isinstance(item, ToolItem | SubagentItem) and item.status == "running":
                item.status, item.text = "failed", self.labels.run_ended
                await self._change(item)

    async def _set_card(self, item: Item) -> None:
        """Draw the card of an item, or leave it without one when its function fails."""
        try:
            item.card = self._draw(item)
        except Exception as error:  # noqa: BLE001
            item.card = None
            await self._card_failed(item, error)

    def _draw(self, item: Item) -> Card | None:
        """Call the function that is registered for an item."""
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
        self.items.append(item)
        for listener in self._listeners:
            await listener.item_added(item)

    async def _remove(self, item: Item) -> None:
        """Take an item away and tell the listeners."""
        self.items.remove(item)
        self._interfaces.pop(item.id, None)
        self._subagents = {
            key: shown for key, shown in self._subagents.items() if shown is not item
        }
        for listener in self._listeners:
            await listener.item_removed(item)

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
        for listener in self._listeners:
            await listener.item_changed(item)

    async def _notify(
        self, level: Literal["info", "error"], text: str, *, retry: bool = False
    ) -> None:
        """Add a line about the chat itself."""
        notice = NoticeItem(id=str(uuid4()), level=level, text=text, retry=retry)
        await self._add(notice)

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
        for item in self.items:
            if isinstance(item, NoticeItem) and item.retry:
                item.retry = False
                await self._change(item)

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
        for listener in self._listeners:
            await listener.status_changed(self.status, self.suggestions)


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
            return interfaces.shown_text(message.content) or message.content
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
