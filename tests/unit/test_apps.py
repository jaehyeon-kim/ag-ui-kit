"""Tests of the pages that an agent brings along: MCP Apps, and HTML that it writes."""

import asyncio
import base64
import threading
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from ag_ui.core import (
    BaseEvent,
    MessagesSnapshotEvent,
    RunAgentInput,
    RunErrorEvent,
    RunFinishedEvent,
    RunStartedEvent,
    TextMessageStartEvent,
    ToolMessage,
)

from ag_ui_kit import (
    AppRequest,
    Apps,
    Card,
    ChatSession,
    ComponentRegistry,
    ConversationStore,
    PageError,
    ScriptedAgent,
    Text,
    frontend_tool,
)
from ag_ui_kit.client import apps as pages
from ag_ui_kit.client.errors import AgUiKitError
from ag_ui_kit.client.items import ActivityItem
from ag_ui_kit.client.page_requests import download_of, state_of
from ag_ui_kit.client.scripted import Step, call_frontend_tool, say, show_activity

HOSTILE = "<img src=x onerror=alert(1)>"
PAGE = "ui://weather/map"
APP = {
    "resourceUri": PAGE,
    "serverId": "weather_server",
    "serverHash": "h1",
    "toolInput": {"city": "Oslo"},
    "result": {
        "content": [{"type": "text", "text": "5 degrees"}],
        "structuredContent": {"degrees": 5},
    },
}


def _resource(**changes: Any) -> dict[str, Any]:
    """Answer `resources/read` as an MCP server does."""
    entry = {
        "uri": PAGE,
        "mimeType": "text/html;profile=mcp-app",
        "text": "<p>Map</p>",
    }
    return {"contents": [entry | changes]}


async def _shown(
    kind: str, content: dict[str, Any], apps: Apps | None, **options: Any
) -> tuple[ChatSession, ActivityItem]:
    """Let an agent show a page."""
    agent = options.pop("agent", None) or ScriptedAgent([show_activity(kind, content)])
    session = ChatSession(agent, apps=apps, **options)
    await session.send("Show it")
    (item,) = (item for item in session.items if isinstance(item, ActivityItem))
    return session, item


async def _open_app(answer: Any, **options: Any) -> pages.Page:
    """Read an app whose server gives an answer."""
    apps = Apps(request=lambda _: answer, **options)
    session, item = await _shown("mcp-apps", APP, apps)
    return await session.open_page(item)


class _Middleware(ScriptedAgent):
    """An agent with AG-UI's middleware for MCP Apps in front of it."""

    def __init__(self, *events: BaseEvent) -> None:
        super().__init__([show_activity("mcp-apps", APP)])
        self._answer = events
        self.asked: list[RunAgentInput] = []

    async def run(self, run_input: RunAgentInput) -> AsyncIterator[BaseEvent]:
        if not (run_input.forwarded_props or {}).get("__proxiedMCPRequest"):
            async for event in super().run(run_input):
                yield event
            return
        self.asked.append(run_input)
        yield RunStartedEvent(thread_id="t", run_id="r")
        for event in self._answer:
            yield event


@pytest.mark.parametrize(
    "server",
    [
        "example.com",
        "https://example.com/path",
        "https://example.com; script-src *",
        "https://example.com 'self'",
        "https://*",
        "*",
        "'self'",
        "javascript:alert(1)",
        "https://user@example.com",
        "https://exa\nmple.com",
        "https://example.com\n",
    ],
)
def test_a_server_that_could_change_the_policy_is_refused(server: str) -> None:
    with pytest.raises(ValueError, match="without a path"):
        Apps(allowed_servers=[server])


@pytest.mark.parametrize("name", ["allowed_servers", "allowed_tools"])
def test_one_text_is_not_a_list(name: str) -> None:
    options: dict[str, Any] = {name: "https://example.com"}
    with pytest.raises(TypeError, match="takes a list"):
        Apps(**options)


@pytest.mark.parametrize(
    ("server", "wanted", "is_covered"),
    [
        ("https://a.example.com", "https://a.example.com", True),
        ("https://*.example.com", "https://a.example.com", True),
        ("https://*.example.com", "https://a.b.example.com", True),
        ("https://*.example.com", "https://*.example.com", True),
        ("https://a.example.com", "https://*.example.com", False),
        ("https://*.example.com", "https://example.com", False),
        ("https://*.example.com", "https://badexample.com", False),
        ("https://*.example.com", "https://example.com.evil.net", False),
        ("https://a.example.com", "http://a.example.com", False),
        ("https://a.example.com", "https://a.example.com:8443", False),
    ],
)
async def test_an_app_reaches_what_both_sides_name(
    server: str, wanted: str, is_covered: bool
) -> None:
    policy = {"connectDomains": [wanted, 7], "resourceDomains": [wanted]}
    answer = _resource(_meta={"ui": {"csp": policy}})
    page = await _open_app(answer, allowed_servers=[server])
    assert page.connects_to == ((wanted,) if is_covered else ())
    assert page.loads_from == page.connects_to


async def test_an_app_that_names_no_server_reaches_none() -> None:
    page = await _open_app(_resource(), allowed_servers=["https://a.example.com"])
    assert (page.connects_to, page.loads_from) == ((), ())


async def test_off_without_the_option() -> None:
    session, item = await _shown("mcp-apps", APP, None)
    assert not session.is_page(item)
    with pytest.raises(PageError):
        await session.open_page(item)
    with pytest.raises(PageError):
        await session.call_page_tool(item, "refresh", {})


async def test_a_function_of_the_application_goes_first() -> None:
    cards = ComponentRegistry()

    @cards.activity("html")
    def draw(content: dict[str, Any]) -> Card:
        return Card(widgets=[Text(text="My own")])

    session, item = await _shown("html", {"html": "<p>x</p>"}, Apps(), cards=cards)
    assert not session.is_page(item)
    assert item.card is not None
    assert "My own" in item.card.model_dump_json()


async def test_an_app_is_read_by_a_function() -> None:
    asked: list[AppRequest] = []

    async def request(sent: AppRequest) -> dict[str, Any]:
        asked.append(sent)
        return _resource()

    session, item = await _shown("mcp-apps", APP, Apps(request=request))
    page = await session.open_page(item)
    assert asked == [
        AppRequest(
            method="resources/read",
            params={"uri": PAGE},
            server_id="weather_server",
            server_hash="h1",
        )
    ]
    assert page.is_app
    assert (page.title, page.html) == ("Weather server", "<p>Map</p>")
    assert page.arguments == {"city": "Oslo"}
    assert page.result["structuredContent"] == {"degrees": 5}


async def test_an_app_is_read_by_the_agent() -> None:
    """The request is a run of its own, which leaves the conversation as it is."""
    agent = _Middleware(RunFinishedEvent(thread_id="t", run_id="r", result=_resource()))
    session, item = await _shown("mcp-apps", APP, Apps(), agent=agent)
    before = list(session.items)
    assert (await session.open_page(item)).html == "<p>Map</p>"
    (run,) = agent.asked
    assert run.messages == []
    assert run.forwarded_props == {
        "__proxiedMCPRequest": {
            "serverHash": "h1",
            "serverId": "weather_server",
            "method": "resources/read",
            "params": {"uri": PAGE},
        }
    }
    assert session.items == before


@pytest.mark.parametrize(
    ("event", "reason"),
    [
        (RunErrorEvent(message="no such server"), "no such server"),
        (
            RunFinishedEvent(thread_id="t", run_id="r", result={"error": "refused"}),
            "refused",
        ),
        (RunFinishedEvent(thread_id="t", run_id="r"), "as MCP describes"),
        (TextMessageStartEvent(message_id="m"), "does not pass requests on"),
    ],
)
async def test_an_agent_that_does_not_answer(event: BaseEvent, reason: str) -> None:
    agent = _Middleware(event)
    session, item = await _shown("mcp-apps", APP, Apps(), agent=agent)
    with pytest.raises(PageError, match=reason):
        await session.open_page(item)


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ("<p>x</p>", "as MCP describes"),
        ({"contents": "x"}, "has no ui://weather/map"),
        (_resource(uri="ui://other/x"), "has no ui://weather/map"),
        (_resource(mimeType="text/html"), "of the type 'text/html'"),
        (_resource(mimeType=None), "of the type"),
        (_resource(text=" "), "empty"),
        (_resource(text=7), "empty"),
        (_resource(text="x" * (pages.MAX_PAGE_SIZE + 1)), "the limit"),
        ({"contents": [], "more": "x" * (pages.MAX_PAGE_SIZE * 2)}, "too large"),
        ({"contents": [], "more": {1, 2}}, "not JSON"),
    ],
)
async def test_a_wrong_app_is_refused(answer: Any, reason: str) -> None:
    with pytest.raises(PageError, match=reason):
        await _open_app(answer)


async def test_an_app_as_base64() -> None:
    blob = base64.b64encode(b"<p>Map</p>").decode()
    answer: dict[str, Any] = _resource(blob=blob)
    del answer["contents"][0]["text"]
    assert (await _open_app(answer)).html == "<p>Map</p>"
    for wrong in ("%%%", "\u00e9", "/w=="):
        answer["contents"][0]["blob"] = wrong
        with pytest.raises(PageError, match="empty"):
            await _open_app(answer)


@pytest.mark.parametrize("address", ["https://example.com/x", "file:///etc/passwd", 7])
async def test_an_app_has_an_address_of_its_server(address: Any) -> None:
    apps = Apps(request=lambda _: _resource())
    session, item = await _shown("mcp-apps", APP | {"resourceUri": address}, apps)
    with pytest.raises(PageError, match="ui://"):
        await session.open_page(item)


async def test_a_server_that_does_not_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pages, "PAGE_TIMEOUT", 0.01)

    async def request(_: AppRequest) -> None:
        await asyncio.sleep(10)

    session, item = await _shown("mcp-apps", APP, Apps(request=request))
    with pytest.raises(PageError, match="no answer"):
        await session.open_page(item)


async def test_an_app_calls_only_the_allowed_tools() -> None:
    asked: list[AppRequest] = []

    def request(sent: AppRequest) -> dict[str, Any]:
        asked.append(sent)
        return {"content": [{"type": "text", "text": "rain"}, "x"], "isError": True}

    apps = Apps(request=request, allowed_tools=["refresh"])
    session, item = await _shown("mcp-apps", APP, apps)
    result = await session.call_page_tool(item, "refresh", {"city": "Oslo"})
    assert result == {"content": [{"type": "text", "text": "rain"}], "isError": True}
    wrong: list[tuple[Any, Any]] = [
        ("delete_everything", {}),
        ("Refresh", {}),
        (None, {}),
        (["refresh"], {}),
        ("refresh", "city"),
    ]
    for name, arguments in wrong:
        with pytest.raises(PageError):
            await session.call_page_tool(item, name, arguments)
    assert [sent.params for sent in asked] == [
        {"name": "refresh", "arguments": {"city": "Oslo"}}
    ]


async def test_html_of_the_agent_has_no_tools() -> None:
    apps = Apps(request=lambda _: {}, allowed_tools=["refresh"])
    session, item = await _shown("html", {"html": "<p>x</p>"}, apps)
    with pytest.raises(PageError):
        await session.call_page_tool(item, "refresh", {})


async def test_html_reaches_the_allowed_servers() -> None:
    apps = Apps(allowed_servers=["https://a.example.com"])
    content = {"title": "Times\nby country", "html": "<p>x</p>"}
    session, item = await _shown("html", content, apps)
    page = await session.open_page(item)
    assert not page.is_app
    assert (page.title, page.html) == ("Times by country", "<p>x</p>")
    assert page.connects_to == page.loads_from == ("https://a.example.com",)


async def test_the_card_holds_texts_only() -> None:
    """A channel without frames never gets the HTML."""
    content = {"title": HOSTILE, "html": "<b>secret page</b>", "text": HOSTILE}
    _, item = await _shown("html", content, Apps())
    assert item.card is not None
    assert [widget.type for widget in item.card.widgets] == ["header", "text", "text"]
    assert "secret page" not in item.card.model_dump_json()
    _, item = await _shown("mcp-apps", APP, Apps())
    assert item.card is not None
    texts = item.card.model_dump_json()
    assert "Weather server" in texts
    assert "5 degrees" in texts
    assert PAGE in texts


@pytest.mark.parametrize(
    "content",
    [
        {},
        {"result": "x", "resourceUri": 7, "serverId": []},
        {"result": {"content": {"type": "text"}}},
        {"resourceUri": "ui://[", "result": {"content": [{"type": "text", "text": 1}]}},
        {"title": "x" * 10_000, "text": "y" * 100_000},
    ],
)
@pytest.mark.parametrize("kind", ["mcp-apps", "html"])
async def test_a_malformed_page_leaves_a_card(
    kind: str, content: dict[str, Any]
) -> None:
    session, item = await _shown(kind, content, Apps())
    assert item.card is not None
    assert len(item.card.model_dump_json()) < 10_000
    with pytest.raises(AgUiKitError):
        await session.open_page(item)


async def test_a_kept_conversation_shows_the_page_again(tmp_path: Path) -> None:
    store = ConversationStore(tmp_path / "chats.db")
    apps = Apps()
    first, _ = await _shown("html", {"html": "<p>x</p>"}, apps, conversations=store)
    again = ChatSession(ScriptedAgent([]), apps=apps, conversations=store)
    await again.open(first.thread_id)
    (item,) = (item for item in again.items if isinstance(item, ActivityItem))
    assert again.is_page(item)
    assert item.card is not None
    assert (await again.open_page(item)).html == "<p>x</p>"


async def test_the_agent_writes_a_page_with_the_tool() -> None:
    page = {"title": "Times", "html": "<p>x</p>", "text": "A drawing"}
    agent = ScriptedAgent([call_frontend_tool("show_html", page), say("There.")])
    session = ChatSession(agent, apps=Apps(tool=True))
    await session.send("Draw it")
    (item,) = (item for item in session.items if session.is_page(item))
    assert (await session.open_page(item)).html == "<p>x</p>"
    assert "show_html" not in [
        item.name for item in session.items if item.kind == "tool"
    ]


async def test_a_restated_call_stays_hidden() -> None:
    """An agent that sends all messages again does not bring back the line of the call."""
    page = {"title": "Times", "html": "<p>x</p>"}
    restate = Step(lambda run: [MessagesSnapshotEvent(messages=run.messages)])
    agent = ScriptedAgent([call_frontend_tool("show_html", page), restate])
    session = ChatSession(agent, apps=Apps(tool=True))
    await session.send("Draw it")
    assert [item.kind for item in session.items] == ["message", "activity"]


async def test_the_agent_learns_what_was_wrong() -> None:
    call = call_frontend_tool("show_html", {"title": "Times", "html": " "})
    session = ChatSession(ScriptedAgent([call, say("Sorry.")]), apps=Apps(tool=True))
    await session.send("Draw it")
    assert not any(session.is_page(item) for item in session.items)
    (answer,) = (m for m in session.messages if isinstance(m, ToolMessage))
    assert "Write 1 to" in str(answer.content)


def test_the_tool_exists_once() -> None:
    @frontend_tool
    def show_html() -> None:
        """Show it."""

    with pytest.raises(ValueError, match="show_html"):
        ChatSession(ScriptedAgent([]), apps=Apps(tool=True), tools=[show_html])
    ChatSession(ScriptedAgent([]), apps=Apps(), tools=[show_html])


async def test_a_function_that_is_not_async_holds_up_nobody() -> None:
    """Every chat of the server shares the loop."""
    threads: list[int] = []

    def request(_: AppRequest) -> dict[str, Any]:
        threads.append(threading.get_ident())
        return _resource()

    session, item = await _shown("mcp-apps", APP, Apps(request=request))
    assert (await session.open_page(item)).html == "<p>Map</p>"
    assert threads
    assert threads[0] != threading.get_ident()


@pytest.mark.parametrize(
    ("look", "modes", "prefers"),
    [
        ({}, None, False),
        ({"preferredDisplayMode": "fullscreen"}, None, True),
        (
            {
                "availableDisplayModes": ["inline", "new", "fullscreen"],
                "preferredDisplayMode": "fullscreen",
            },
            ("inline", "fullscreen"),
            True,
        ),
        (
            {
                "availableDisplayModes": ["inline"],
                "preferredDisplayMode": "fullscreen",
            },
            ("inline",),
            False,
        ),
        ({"availableDisplayModes": 7, "preferredDisplayMode": 7}, None, False),
    ],
)
async def test_an_app_says_how_it_can_be_shown(
    look: dict[str, Any], modes: Any, prefers: bool
) -> None:
    """A mode that is not known is left out, and the page is shown all the same."""
    page = await _open_app(_resource(_meta={"ui": look}))
    assert (page.display_modes, page.prefers_full_screen) == (modes, prefers)


def test_half_of_an_emoji_in_what_a_page_saves() -> None:
    state = state_of({"state": {"note": "cut \ud83d"}})
    assert state == {"note": "cut \ufffd"}
    resource = {"uri": "file:///a.txt", "text": "cut \ud83d"}
    params = {"contents": [{"type": "resource", "resource": resource}]}
    assert download_of(params)
