"""Pages that an agent brings along: MCP Apps, and HTML that it writes itself.

The specification of MCP Apps is that of 2026-01-26. A page is code of somebody else, so this
module only reads it and says what it may reach. A channel shows it apart from everything of its
own, or shows the text beside it.
"""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
import logging
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from ag_ui.core import RunAgentInput, RunErrorEvent, RunFinishedEvent, RunStartedEvent

from ag_ui_kit.client.agent import Agent
from ag_ui_kit.client.errors import PageError
from ag_ui_kit.client.inspector import watched
from ag_ui_kit.client.items import ActivityItem
from ag_ui_kit.client.json_text import is_too_deep
from ag_ui_kit.client.labels import Labels, tool_label
from ag_ui_kit.config import (
    MAX_PAGE_SIZE,
    MAX_PAGE_TEXT,
    PAGE_TIMEOUT,
    PROTOCOL_VERSION,
)
from ag_ui_kit.models import Card, Header, Text

_log = logging.getLogger("ag_ui_kit.client")

APP = "mcp-apps"
"""The type of the activities that hold an MCP app, as AG-UI's own middleware names it."""

HTML = "html"
"""The type of the activities that hold a page of the agent itself."""

TOOL_NAME = "show_html"
"""The tool of the interface that shows a page."""

TOOL_DESCRIPTION = """\
Show an HTML page of your own to the user, such as a drawing, a small tool or an explanation that
moves.

`html` is a whole page or the inside of its body, with its styles and scripts in it. Nothing is
loaded from the network, the page keeps nothing, and its forms are not sent. It may use the CSS
variables --color-background-primary, --color-text-primary, --color-text-secondary,
--color-border-primary, --color-text-info and --font-sans, which follow the light and the dark
mode of the chat. `text` says what the page shows, for a user who sees no pages."""

_PROXIED = "__proxiedMCPRequest"
_PAGE_TYPE = "text/html;profile=mcp-app"
_ORIGIN = re.compile(
    r"(https?|wss?)://((?:\*\.)?(?:[a-z0-9_-]+\.)*[a-z0-9_-]+)(:\d{1,5})?"
)
_MAX_ORIGINS = 50


@dataclass(frozen=True, kw_only=True)
class AppRequest:
    """What a chat asks the MCP server of an app for."""

    method: str
    """`resources/read` for the page, or `tools/call`."""
    params: dict[str, Any]
    """The parameters of the method, as MCP describes them."""
    server_id: str = ""
    """The name of the server, empty when the agent gave none."""
    server_hash: str = ""
    """What the agent recognises the server by, empty when it gave nothing."""


@dataclass(frozen=True, kw_only=True)
class Apps:
    """Shows pages of the agent: MCP Apps, and HTML that it writes itself.

    On the web, each page has a frame of its own, without access to the chat, its cookies or
    its storage. It reaches no server that is not named here. The terminal shows the text.

    Example:
        ```python
        web.run("http://127.0.0.1:8000/", apps=Apps())
        ```
    """

    tool: bool = False
    """Whether the agent gets a tool with which it can show HTML that it writes."""
    allowed_servers: Iterable[str] = ()
    """The servers that a page may load from and send to, such as `https://api.example.com`
    or `https://*.example.com`. An MCP app reaches those of them that it names itself."""
    allowed_tools: Iterable[str] = ()
    """The tools of its MCP server that an app may call by itself, without asking the user."""
    full_screen: bool = True
    """Whether a page may fill the window after the user has clicked or typed in it."""
    context_servers: Iterable[str] = ()
    """The MCP servers whose apps may add a text for the agent to each run, such as what the
    user selected. A server is named as in `serverId` of the activity, or as in the address
    `ui://name/page`, which the server chooses itself. So let the agent send `serverId`
    when it uses a server that you do not trust. The user sees the text and can stop it."""
    request: Callable[[AppRequest], Any] | None = None
    """Asks the MCP server, and returns the result as MCP describes it. It may be async, and
    only then can it use the page with NiceGUI, because another function runs in a thread.
    Without it, the agent is asked, as AG-UI's middleware for MCP Apps expects it."""

    def __post_init__(self) -> None:
        """Check the servers, because a browser ignores a wrong one without a word.

        Raises:
            TypeError: A list is given as one text.
            ValueError: A server is not written as an address without a path.
        """
        for name in ("allowed_servers", "allowed_tools", "context_servers"):
            value = getattr(self, name)
            if isinstance(value, str):
                raise TypeError(f"{name} is {value!r}, and it takes a list")
            object.__setattr__(self, name, tuple(value))
        for server in self.allowed_servers:
            if not is_origin(server):
                raise ValueError(
                    f"allowed_servers has {server!r}. Write a server as "
                    "https://api.example.com, without a path"
                )


@dataclass(frozen=True, kw_only=True)
class Page:
    """A page of the agent, ready for a frame that keeps it apart."""

    title: str
    html: str = field(repr=False)
    """The page. It is code of somebody else, so it never becomes a part of the chat."""
    is_app: bool = False
    """Whether it speaks the protocol of MCP Apps."""
    connects_to: tuple[str, ...] = ()
    """The servers that its scripts may ask."""
    loads_from: tuple[str, ...] = ()
    """The servers that it may load pictures, scripts, styles and fonts from."""
    arguments: dict[str, Any] = field(default_factory=dict)
    """The arguments of the tool call that the app belongs to."""
    result: dict[str, Any] = field(default_factory=dict)
    """The result of that call, as MCP describes it."""
    has_result: bool = True
    """Whether the call has ended. An app may be shown before."""
    display_modes: tuple[str, ...] | None = None
    """How the app can be shown, None when its server does not say."""
    prefers_full_screen: bool = False
    """Whether the app is mainly useful in the whole window."""
    has_context: bool = False
    """Whether the app may tell the agent something with each run."""


def is_origin(text: str) -> bool:
    """Tell whether a text names one server, or the servers below one name.

    Args:
        text: The text, such as `https://*.example.com`.

    Returns:
        False for a path, a space, a quote or anything else that could change a policy.
    """
    return _ORIGIN.fullmatch(text) is not None


def title_of(item: ActivityItem, labels: Labels) -> str:
    """Return the title of a page.

    Args:
        item: The activity that holds it.
        labels: The texts of the interface.

    Returns:
        The title of the agent, or the name of the MCP server as words.
    """
    data = item.data if isinstance(item.data, dict) else {}
    if item.name == APP:
        server = server_of(item)
        return _line(tool_label(server)) if server else labels.page
    return _line(_text(data.get("title"))) or labels.page


def server_of(item: ActivityItem) -> str:
    """Return the name of the MCP server of an app.

    Args:
        item: The activity that holds the app.

    Returns:
        The name, empty for a page of the agent itself.
    """
    data = item.data if isinstance(item.data, dict) else {}
    if item.name != APP:
        return ""
    return _text(data.get("serverId")) or _host(_text(data.get("resourceUri")))


def card_of(item: ActivityItem, labels: Labels) -> Card:
    """Describe a page for a channel that shows none.

    Args:
        item: The activity that holds it.
        labels: The texts of the interface.

    Returns:
        A card with the title, the text beside the page, and what it is.
    """
    data = item.data if isinstance(item.data, dict) else {}
    if item.name == APP:
        text = _words(_result(data.get("result")))
        address = _line(_text(data.get("resourceUri")))
    else:
        text, address = _text(data.get("text")), ""
    if len(text) > MAX_PAGE_TEXT:
        text = f"{text[:MAX_PAGE_TEXT]}…"
    note = f"{labels.page_not_shown} {address}".strip()
    return Card(
        widgets=[
            Header(text=title_of(item, labels)),
            *([Text(text=text)] if text.strip() else []),
            Text(text=note, style="muted"),
        ]
    )


async def read_page(
    item: ActivityItem, apps: Apps, labels: Labels, agent: Agent, thread_id: str
) -> Page:
    """Get a page, from its activity or from the MCP server.

    Args:
        item: The activity that holds it.
        apps: What the application allows.
        labels: The texts of the interface.
        agent: The agent, which passes the request on to the server.
        thread_id: The conversation.

    Returns:
        The page.

    Raises:
        PageError: There is no page, or it breaks a limit.
        AgUiKitError: The agent cannot be reached.
    """
    data = item.data if isinstance(item.data, dict) else {}
    title = title_of(item, labels)
    servers = tuple(apps.allowed_servers)
    if item.name != APP:
        return Page(
            title=title,
            html=_checked(data.get("html")),
            connects_to=servers,
            loads_from=servers,
        )
    address = _text(data.get("resourceUri"))
    if not address.startswith("ui://"):
        raise PageError("the address of the app does not start with ui://")
    found = await ask(item, "resources/read", {"uri": address}, apps, agent, thread_id)
    contents = found.get("contents")
    entries = [e for e in _entries(contents) if isinstance(e, dict)]
    resource = next((e for e in entries if e.get("uri") == address), None)
    if resource is None:
        raise PageError(f"the server has no {_line(address)}")
    kind = re.sub(r"\s", "", _text(resource.get("mimeType"))).lower()
    if kind != _PAGE_TYPE:
        raise PageError(f"the app is of the type {kind[:80]!r} and not {_PAGE_TYPE!r}")
    policy = _nested(resource, "_meta", "ui", "csp")
    look = _nested(resource, "_meta", "ui")
    modes = look.get("availableDisplayModes")
    known = tuple(m for m in _entries(modes) if m in ("inline", "fullscreen", "pip"))
    arguments = data.get("toolInput")
    return Page(
        title=title,
        html=_checked(resource.get("text", _decoded(resource.get("blob")))),
        is_app=True,
        connects_to=_allowed(policy.get("connectDomains"), servers, address),
        loads_from=_allowed(policy.get("resourceDomains"), servers, address),
        arguments=arguments if isinstance(arguments, dict) else {},
        result=_result(data.get("result")),
        has_result=data.get("result") is not None,
        display_modes=known if isinstance(modes, list) else None,
        prefers_full_screen=look.get("preferredDisplayMode") == "fullscreen"
        and (not isinstance(modes, list) or "fullscreen" in known),
        has_context=server_of(item) in tuple(apps.context_servers),
    )


async def call_tool(
    item: ActivityItem,
    name: Any,
    arguments: Any,
    apps: Apps,
    agent: Agent,
    thread_id: str,
) -> dict[str, Any]:
    """Call a tool of the MCP server for an app.

    Args:
        item: The activity that holds the app.
        name: The tool, as the app named it.
        arguments: The arguments, as the app gave them.
        apps: What the application allows.
        agent: The agent, which passes the request on to the server.
        thread_id: The conversation.

    Returns:
        The result, as MCP describes it.

    Raises:
        PageError: The application does not allow the tool, or the server failed.
        AgUiKitError: The agent cannot be reached.
    """
    if item.name != APP or not isinstance(name, str) or name not in apps.allowed_tools:
        raise PageError(f"the application allows no tool {str(name)[:80]!r}")
    if not isinstance(arguments, dict | None):
        raise PageError("the arguments of a tool are an object")
    params = {"name": name, "arguments": arguments or {}}
    return _result(await ask(item, "tools/call", params, apps, agent, thread_id))


async def ask(
    item: ActivityItem,
    method: str,
    params: dict[str, Any],
    apps: Apps,
    agent: Agent,
    thread_id: str,
) -> dict[str, Any]:
    """Ask the MCP server of an app, by the function of the application or by the agent.

    Args:
        item: The activity that holds the app.
        method: The method of MCP.
        params: Its parameters.
        apps: What the application allows.
        agent: The agent.
        thread_id: The conversation.

    Returns:
        The result, as MCP describes it.

    Raises:
        PageError: The server did not answer in time, or with something else.
        AgUiKitError: The agent cannot be reached.
    """
    data = item.data if isinstance(item.data, dict) else {}
    request = AppRequest(
        method=method,
        params=params,
        server_id=_text(data.get("serverId")),
        server_hash=_text(data.get("serverHash")),
    )
    try:
        async with asyncio.timeout(PAGE_TIMEOUT):
            if apps.request is not None:
                result = (
                    apps.request(request)
                    if inspect.iscoroutinefunction(apps.request)
                    # It would hold up every chat of the server
                    else await asyncio.to_thread(apps.request, request)
                )
                if inspect.isawaitable(result):
                    result = await result
            else:
                # A page may load during a run, whose events the inspector keeps
                with watched(None):
                    result = await _ask_agent(agent, request, thread_id)
    except TimeoutError as error:
        raise PageError(f"no answer within {PAGE_TIMEOUT:.0f} seconds") from error
    if hasattr(result, "model_dump"):
        # What the client of MCP's own package returns
        result = result.model_dump(mode="json", by_alias=True, exclude_none=True)
    if not isinstance(result, dict):
        raise PageError("the server did not answer as MCP describes it")
    if "error" in result:
        raise PageError(f"the server failed: {_line(str(result['error']))}")
    try:
        text = json.dumps(result)
    except (TypeError, ValueError, RecursionError) as error:
        raise PageError("the answer of the server is not JSON") from error
    if len(text) > MAX_PAGE_SIZE * 2 or is_too_deep(text):
        raise PageError("the answer of the server is too large")
    return result


async def _ask_agent(agent: Agent, request: AppRequest, thread_id: str) -> Any:
    """Let the agent pass a request on, in a run that is no part of the conversation."""
    asked: dict[str, Any] = {
        "serverHash": request.server_hash,
        "method": request.method,
        "params": request.params,
    }
    if request.server_id:
        asked["serverId"] = request.server_id
    stream = agent.run(
        RunAgentInput(
            thread_id=thread_id,
            run_id=str(uuid4()),
            protocol_version=PROTOCOL_VERSION,
            state=None,
            messages=[],
            tools=[],
            context=[],
            forwarded_props={_PROXIED: asked},
        )
    )
    try:
        async for event in stream:
            if isinstance(event, RunFinishedEvent):
                return event.result
            if isinstance(event, RunErrorEvent):
                raise PageError(_line(event.message))
            if not isinstance(event, RunStartedEvent):
                # It took the request for a message, and its model would answer nothing
                break
    finally:
        close = getattr(stream, "aclose", None)
        if close is not None:
            await close()
    raise PageError("the agent does not pass requests on to its MCP servers")


def _allowed(wanted: Any, servers: tuple[str, ...], page: str) -> tuple[str, ...]:
    """Return the servers that a page names and the application allows."""
    found: dict[str, None] = {}
    for entry in _entries(wanted)[:_MAX_ORIGINS]:
        name = _text(entry).strip().lower()
        if "://" not in name:
            name = f"https://{name}"
        scheme, _, rest = name.partition("://")
        origin = f"{scheme}://{rest.partition('/')[0]}"
        if is_origin(origin) and any(_covers(server, origin) for server in servers):
            found[origin] = None
        else:
            _log.warning(
                "the page %s may not reach %s, which `allowed_servers` does not name",
                _line(page),
                _line(name),
            )
    return tuple(found)


def _covers(server: str, wanted: str) -> bool:
    """Tell whether a server of the application holds one that a page names."""
    allowed, asked = _ORIGIN.fullmatch(server), _ORIGIN.fullmatch(wanted)
    if allowed is None or asked is None or allowed[1] != asked[1]:
        return False
    if allowed[3] != asked[3]:
        return False
    if allowed[2].startswith("*."):
        return asked[2] == allowed[2] or asked[2].endswith(allowed[2][1:])
    return asked[2] == allowed[2]


def _checked(html: Any) -> str:
    """Return a page that keeps the limits."""
    if not isinstance(html, str) or not html.strip():
        raise PageError("the page is empty")
    if len(html) > MAX_PAGE_SIZE:
        raise PageError(f"the page has more than {MAX_PAGE_SIZE} characters, the limit")
    return html


def _decoded(blob: Any) -> str | None:
    """Return a page that the server sent as base64."""
    if not isinstance(blob, str) or len(blob) > MAX_PAGE_SIZE * 2:
        return None
    try:
        return base64.b64decode(blob, validate=True).decode()
    except ValueError:
        # Also the error for wrong base64 and for wrong UTF-8
        return None


def _result(value: Any) -> dict[str, Any]:
    """Return the result of a tool with a list of contents, which MCP demands."""
    result = dict(value) if isinstance(value, dict) else {}
    contents = _entries(result.get("content"))
    result["content"] = [entry for entry in contents if isinstance(entry, dict)]
    return result


def _words(result: Mapping[str, Any]) -> str:
    """Return the texts in the result of a tool."""
    texts = [
        _text(entry.get("text"))
        for entry in result["content"]
        if entry.get("type") == "text"
    ]
    return "\n".join(text for text in texts if text)


def _nested(value: Any, *keys: str) -> dict[str, Any]:
    """Return an object inside others, or an empty one."""
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, dict) else {}


def _host(address: str) -> str:
    """Return the name in an address such as `ui://weather/map`."""
    try:
        return urlsplit(address).netloc
    except ValueError:
        return ""


def _entries(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _line(text: str) -> str:
    """Return a text of somebody else as one short line."""
    words = "".join(sign if sign.isprintable() else " " for sign in text[:400])
    words = " ".join(words.split())
    return words if len(words) <= 120 else f"{words[:119]}…"
