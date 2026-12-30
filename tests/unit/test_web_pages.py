"""Tests of the frame around a page of the agent, and of what the page may ask for.

The browser keeps a page apart by the policy and the attributes that are checked here. What a
page can send is checked with the messages of hostile pages.
"""

import asyncio
import json
import re
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from functools import partial
from importlib.resources import files
from pathlib import Path
from typing import Any

import httpx
import pytest
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation

from ag_ui_kit import (
    AppRequest,
    Apps,
    ChatSession,
    ConversationStore,
    HttpAgent,
    ScriptedAgent,
    StoreError,
    check_stream,
    web,
)
from ag_ui_kit.client.items import ActivityItem, MessageItem
from ag_ui_kit.client.scripted import Step, say, show_activity
from ag_ui_kit.web.pages import _message, connection_list, content_policy

FRAME = "/_ag_ui_kit/frame"
HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }}"
HTML = show_activity("html", {"title": HOSTILE, "html": "<p>x</p>", "text": "Words"})
APP = show_activity(
    "mcp-apps", {"resourceUri": "ui://weather/map", "serverId": "weather", "result": {}}
)


class _Browser:
    """A page with a chat, and what its server told the browser to do."""

    def __init__(self, user: User) -> None:
        self.user = user
        self.calls: list[tuple[str, list[Any]]] = []
        pattern = re.compile(
            r"agk\.(\w+Page|endCall)\(getHtmlElement\(\d+\), \.\.\.(.*)\)", re.DOTALL
        )
        user.javascript_rules[pattern] = self._note

    def _note(self, match: re.Match[str]) -> None:
        self.calls.append((match[1], json.loads(match[2])))

    def tell(self, **detail: Any) -> None:
        """Send what a page asks for, as the browser does."""
        (place,) = self.find("agk-app-place")
        for listener in place._event_listeners.values():
            if listener.type == "page":
                place._handle_event({"listener_id": listener.id, "args": detail})

    def ask(self, key: int, method: Any, params: Any = None) -> None:
        self.tell(key=key, method=method, params=params)

    async def answer(self, key: int) -> tuple[Any, Any]:
        """Wait for the answer to a request: the result and the error."""

        def found() -> list[list[Any]]:
            return [v for name, v in self.calls if name == "answerPage" and v[0] == key]

        await _until(lambda: bool(found()))
        ((_, result, error),) = found()
        return result, error

    def find(self, name: str, kind: type[Any] = ui.element) -> list[Any]:
        with self.user:
            return [e for e in ElementFilter(kind=kind) if name in e.classes]

    def question(self) -> list[str]:
        """Return the texts of the open question."""
        (place,) = self.find("agk-app-question")
        assert place.visible == bool(list(place))
        with self.user:
            return [e.text for e in ElementFilter(kind=ui.label).within(instance=place)]

    def press(self, word: str) -> None:
        self.user.find(kind=ui.button, content=word).click()


@asynccontextmanager
async def _open(
    step: Step = HTML, apps: Apps | None = None
) -> AsyncIterator[tuple[_Browser, ChatSession]]:
    chats: list[ChatSession] = []
    agent = ScriptedAgent([step, say("Thank you.")])
    apps = apps or Apps()
    async with user_simulation(
        lambda: chats.append(web.chat(agent, apps=apps))
    ) as user:
        await user.open("/")
        browser = _Browser(user)
        await chats[0].send("Show it")
        yield browser, chats[0]


async def _until(check: Callable[[], bool]) -> None:
    for _ in range(300):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("the page did not change")


def _weather(request: AppRequest) -> dict[str, Any]:
    if request.method == "tools/call":
        return {"content": [{"type": "text", "text": "rain"}]}
    entry = {
        "uri": "ui://weather/map",
        "mimeType": "text/html;profile=mcp-app",
        "text": "<p>Map</p>",
    }
    return {"contents": [entry]}


def _rules(policy: str) -> dict[str, str]:
    return dict(rule.partition(" ")[::2] for rule in policy.split("; "))


def test_the_policy_blocks_the_network() -> None:
    rules = _rules(content_policy([], []))
    assert rules["sandbox"] == "allow-scripts allow-forms"
    for name in ("default-src", "connect-src", "frame-src", "object-src"):
        assert rules[name] == "'none'"
    assert rules["form-action"] == rules["base-uri"] == "'none'"
    assert not re.search(r"https?:|wss?:|\*|'self'|same-origin", str(rules))
    assert connection_list([], []) == "()"


def test_the_policy_names_the_allowed_servers() -> None:
    asked, loaded = "https://api.example.com", "https://*.example.net"
    rules = _rules(content_policy([asked], [loaded]))
    assert rules["connect-src"] == asked
    for name in ("script-src", "style-src", "img-src", "font-src", "media-src"):
        assert rules[name].endswith(f" {loaded}")
    assert rules["frame-src"] == "'none'"
    assert connection_list([asked], [loaded]) == f'("{asked}/*" "{loaded}/*")'


async def test_an_address_cannot_change_the_policy() -> None:
    """Anybody can write the address of the frame, so its query is untrusted too."""
    wrong = "* 'self' ; https://a.example.com;sandbox https://b/x \r\nX: 1 data:"
    async with _open() as (browser, _):
        query = {"connect": wrong, "load": wrong}
        answer = await browser.user.http_client.get(FRAME, params=query)
        assert answer.status_code == 200
        assert answer.headers["content-security-policy"] == content_policy([], [])
        assert answer.headers["connection-allowlist"] == "()"
        assert answer.headers["x-content-type-options"] == "nosniff"
        assert answer.headers["referrer-policy"] == "no-referrer"
        assert wrong not in answer.text


def test_no_frame_gets_the_origin_of_the_chat() -> None:
    """`allow-same-origin` would open the cookies and the storage of the chat to a page."""
    folder = files("ag_ui_kit.web")
    frame = (folder / "frame.html").read_text(encoding="utf-8")
    script = (folder / "chat.js").read_text(encoding="utf-8")
    assert 'const FLAGS = "allow-scripts allow-forms"' in frame
    assert 'setAttribute("sandbox", "allow-scripts allow-forms")' in script
    for text in (frame, script):
        for flag in ("same-origin", "top-navigation", "popups", "downloads", "modals"):
            assert f"allow-{flag}" not in text


async def test_a_page_goes_to_the_frame_and_nowhere_else() -> None:
    async with _open() as (browser, _):
        await _until(lambda: bool(browser.calls))
        ((name, (page,)),) = browser.calls
        assert name == "openPage"
        assert (page["html"], page["isApp"], page["hasTools"]) == (
            "<p>x</p>",
            False,
            False,
        )
        assert page["connectsTo"] == page["loadsFrom"] == []
        # The title of the agent is a text
        (title,) = browser.find("agk-app-name", ui.label)
        assert title.text == HOSTILE
        with browser.user:
            assert not [e for e in ElementFilter(kind=ui.html) if "<p>x" in e.content]


async def test_without_the_option_there_is_no_frame() -> None:
    chats: list[ChatSession] = []
    agent = ScriptedAgent([HTML])
    async with user_simulation(lambda: chats.append(web.chat(agent))) as user:
        await user.open("/")
        browser = _Browser(user)
        await chats[0].send("Show it")
        await asyncio.sleep(0.05)
        assert browser.find("agk-app") == []
        assert browser.calls == []


async def test_a_link_opens_only_by_the_user() -> None:
    async with _open() as (browser, _):
        browser.ask(1, "ui/open-link", {"url": "https://example.com/a?b=1"})
        await _until(lambda: bool(browser.question()))
        assert "https://example.com/a?b=1" in browser.question()
        with browser.user:
            (link,) = (e for e in ElementFilter(kind=ui.button) if e.props.get("href"))
        assert link.props["href"] == "https://example.com/a?b=1"
        assert link.props["target"] == "_blank"
        assert "noopener" in link.props["rel"]
        browser.press("Open")
        assert await browser.answer(1) == ({}, None)
        assert browser.question() == []


@pytest.mark.parametrize(
    ("method", "params"),
    [
        ("ui/open-link", {"url": "javascript:alert(1)"}),
        ("ui/open-link", {"url": "data:text/html,x"}),
        ("ui/open-link", {"url": "file:///etc/passwd"}),
        ("ui/open-link", {"url": "https://shop.example@evil.example/"}),
        ("ui/open-link", {"url": "https://ev%69l.example/"}),
        ("ui/open-link", {"url": ["https://example.com"]}),
        ("ui/open-link", None),
        ("ui/message", {"content": {"type": "text", "text": "x" * 5000}}),
        ("ui/message", {"content": {"type": "image", "data": "x"}}),
        ("ui/message", {"content": {"type": "text", "text": "\u202e\u200b"}}),
        ("ui/message", {"content": 7}),
        ("ui/message", "text"),
        ("tools/call", {"name": "refresh", "arguments": {}}),
        ("resources/read", {"uri": "file:///etc/passwd"}),
        ("ui/update-model-context", {"content": []}),
        (None, None),
        ({"a": 1}, [1]),
    ],
)
async def test_what_a_hostile_page_asks_for_is_refused(
    method: Any, params: Any
) -> None:
    async with _open() as (browser, session):
        items = len(session.items)
        browser.ask(1, method, params)
        result, error = await browser.answer(1)
        assert result is None
        assert error["message"]
        assert browser.question() == []
        assert len(session.items) == items


async def test_a_message_is_sent_after_a_yes() -> None:
    """The user sees the whole text, without signs that would hide a part of it."""
    async with _open() as (browser, session):
        text = f"{HOSTILE}\u202e now"
        browser.ask(1, "ui/message", {"content": [{"type": "text", "text": text}]})
        await _until(lambda: bool(browser.question()))
        shown = f"{HOSTILE} now"
        assert shown in browser.question()
        assert len(session.messages) == 2
        browser.press("Send")
        assert await browser.answer(1) == ({}, None)

        def texts() -> list[str]:
            items = session.items
            return [item.text for item in items if isinstance(item, MessageItem)]

        await _until(lambda: texts()[-1] == "Thank you.")
        assert shown in texts()


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Hi" + "".join(chr(0xE0100 + n) for n in range(240)), "Hi"),
        ("a\u034f\u115f\u1160\u17b4\u17b5\u180b\u180e\u180f\u2800\u3164\uffa0b", "ab"),
        ("a\ufe00\ufe0eb", "ab"),
        # An emoji needs this sign, once and behind something that is seen
        ("\u2764\ufe0f yes", "\u2764\ufe0f yes"),
        ("\ufe0fa\ufe0f\ufe0f\ufe0f \ufe0fb", "a\ufe0f b"),
        ("One?\n\n \n\n\nTwo\nthree" + "\n" * 50, "One?\nTwo\nthree"),
        ("One?\u2800\n\u2800\n\u2800Two", "One?\nTwo"),
    ],
)
async def test_the_agent_gets_only_what_the_user_can_see(text: str, shown: str) -> None:
    """Other signs could carry words, and empty lines hide the end of a text."""
    async with _open() as (browser, session):
        browser.ask(1, "ui/message", {"content": {"type": "text", "text": text}})
        await _until(lambda: bool(browser.question()))
        assert browser.question()[1] == shown
        browser.press("Send")
        await browser.user.should_see("Thank you.")
        assert session.messages[-2].content == shown


async def test_the_browser_watches_the_button_that_agrees() -> None:
    """`test_web_scripts.py` tests what it does with it."""
    async with _open() as (browser, _):
        watched: list[str] = []
        rule = re.compile(r"agk\.askUser\(getHtmlElement\((\d+)\)\)")
        browser.user.javascript_rules[rule] = lambda found: watched.append(found[1])
        for key, method, params in (
            (1, "ui/message", {"content": {"type": "text", "text": "Hi"}}),
            (2, "ui/open-link", {"url": "https://example.com"}),
        ):
            browser.ask(key, method, params)
            await _until(lambda: bool(browser.question()))
            (button,) = browser.find("agk-app-yes", ui.button)
            await _until(partial(watched.__contains__, str(button.id)))
            # The text can be scrolled with the keys
            (words,) = browser.find("agk-app-words", ui.label)
            assert words.props["tabindex"] == "0"
            assert browser.find("agk-app-more", ui.label)
            browser.press("Cancel")
            await browser.answer(key)


async def test_a_page_that_was_refused_stays_blocked() -> None:
    """Also after the user has loaded it again."""
    link = {"url": "https://example.com"}
    async with _open() as (browser, _):
        for key in (1, 2, 3):
            browser.ask(key, "ui/open-link", link)
            await _until(lambda: bool(browser.question()))
            browser.press("Cancel")
            await browser.answer(key)
        browser.tell(state="closed")
        await browser.user.should_see("Try again")
        browser.press("Try again")
        await _until(lambda: [name for name, _ in browser.calls].count("openPage") == 2)
        browser.ask(4, "ui/open-link", link)
        assert (await browser.answer(4))[1]["message"] == "the user was asked already"


async def test_a_page_asks_one_question_at_a_time_and_not_for_ever() -> None:
    link = {"url": "https://example.com"}
    async with _open() as (browser, _):
        browser.ask(1, "ui/open-link", link)
        await _until(lambda: bool(browser.question()))
        browser.ask(2, "ui/open-link", link)
        assert (await browser.answer(2))[1]["message"] == "the user was asked already"
        browser.press("Cancel")
        assert (await browser.answer(1))[1]["message"] == "the user said no"
        for key in (3, 4):
            browser.ask(key, "ui/open-link", link)
            await _until(lambda: bool(browser.question()))
            browser.press("Cancel")
            await browser.answer(key)
        browser.ask(5, "ui/open-link", link)
        assert (await browser.answer(5))[1]["message"] == "the user was asked already"
        assert browser.question() == []


async def test_an_app_calls_a_tool() -> None:
    apps = Apps(request=_weather, allowed_tools=["refresh"])
    async with _open(APP, apps) as (browser, _):
        await _until(lambda: bool(browser.calls))
        page = browser.calls[0][1][0]
        assert (page["html"], page["hasTools"]) == ("<p>Map</p>", True)
        browser.ask(1, "tools/call", {"name": "refresh", "arguments": {}})
        assert (await browser.answer(1))[0]["content"][0]["text"] == "rain"
        browser.ask(2, "tools/call", {"name": "delete", "arguments": {}})
        assert "allows no tool" in (await browser.answer(2))[1]["message"]


async def test_the_calls_of_an_app_have_a_limit() -> None:
    go = asyncio.Event()

    async def request(asked: AppRequest) -> dict[str, Any]:
        if asked.method == "tools/call":
            await go.wait()
        return _weather(asked)

    apps = Apps(request=request, allowed_tools=["refresh"])
    async with _open(APP, apps) as (browser, _):
        for key in range(1, 6):
            browser.ask(key, "tools/call", {"name": "refresh"})
        assert "too many" in (await browser.answer(5))[1]["message"]
        go.set()
        for key in range(1, 5):
            assert (await browser.answer(key))[0]


async def test_the_functions_of_the_application_use_the_page() -> None:
    """An async `request` and `on_error` can show something with NiceGUI."""

    async def request(_: AppRequest) -> dict[str, Any]:
        ui.notify("Asking the server")
        raise RuntimeError("no server")

    agent = ScriptedAgent([APP])
    chats: list[ChatSession] = []
    options: dict[str, Any] = {
        "apps": Apps(request=request),
        "on_error": lambda error: ui.notify(f"Told: {error}"),
    }
    async with user_simulation(
        lambda: chats.append(web.chat(agent, **options))
    ) as user:
        await user.open("/")
        await chats[0].send("Show it")
        await user.should_see("Asking the server")
        await user.should_see("Told: no server")


async def test_a_failing_tool_does_not_say_why() -> None:
    def request(asked: AppRequest) -> dict[str, Any]:
        if asked.method == "tools/call":
            raise RuntimeError("password=secret")
        return _weather(asked)

    apps = Apps(request=request, allowed_tools=["refresh"])
    async with _open(APP, apps) as (browser, _):
        browser.ask(1, "tools/call", {"name": "refresh"})
        assert (await browser.answer(1))[1]["message"] == "the tool failed"


async def test_a_page_that_fails_can_be_tried_again() -> None:
    answers: list[Any] = [{"contents": []}, _weather(AppRequest(method="", params={}))]
    async with _open(APP, Apps(request=lambda _: answers.pop(0))) as (browser, _):
        await browser.user.should_see("This page cannot be shown")
        assert browser.calls == []
        browser.press("Try again")
        await _until(lambda: bool(browser.calls))
        browser.tell(state="open")
        await browser.user.should_not_see("This page cannot be shown")


async def test_a_page_that_left_its_frame_is_closed() -> None:
    async with _open() as (browser, _):
        browser.ask(1, "ui/open-link", {"url": "https://example.com"})
        await _until(lambda: bool(browser.question()))
        browser.tell(state="closed")
        await browser.user.should_see("The page was closed")
        assert browser.question() == []


async def test_a_page_that_changes_has_no_new_questions() -> None:
    """The agent could otherwise ask for ever with a page that it sends again."""
    link = {"url": "https://example.com"}
    async with _open() as (browser, session):
        for key in (1, 2, 3):
            browser.ask(key, "ui/open-link", link)
            await _until(lambda: bool(browser.question()))
            browser.press("Cancel")
            await browser.answer(key)
        (item,) = (item for item in session.items if isinstance(item, ActivityItem))
        item.data = {**item.data, "html": "<p>y</p>"}
        await session._change(item)
        await _until(lambda: [name for name, _ in browser.calls].count("openPage") == 2)
        browser.ask(4, "ui/open-link", link)
        assert (await browser.answer(4))[1]["message"] == "the user was asked already"


async def test_the_inspector_keeps_a_page_out_of_the_run() -> None:
    """The page loads during the run, by a request to the same agent."""

    def answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        ids = {"threadId": body["threadId"], "runId": body["runId"]}
        end: dict[str, Any] = {"type": "RUN_FINISHED", **ids}
        events: list[dict[str, Any]] = [{"type": "RUN_STARTED", **ids}]
        if body["forwardedProps"]:
            end["result"] = _weather(AppRequest(method="resources/read", params={}))
        else:
            content = {"resourceUri": "ui://weather/map", "result": {}}
            shown = {"messageId": "m", "activityType": "mcp-apps", "content": content}
            events.append({"type": "ACTIVITY_SNAPSHOT", **shown})
            events += [{"type": "CUSTOM", "name": "x", "value": n} for n in range(20)]

        async def stream() -> AsyncIterator[bytes]:
            for event in [*events, end]:
                yield f"data: {json.dumps(event)}\n\n".encode()
                await asyncio.sleep(0.01)

        headers = {"content-type": "text/event-stream"}
        return httpx.Response(200, headers=headers, content=stream())

    agent = HttpAgent("http://agent.test/", transport=httpx.MockTransport(answer))
    chats: list[ChatSession] = []
    async with user_simulation(
        lambda: chats.append(web.chat(agent, apps=Apps(), inspector=True))
    ) as user:
        await user.open("/")
        browser = _Browser(user)
        await chats[0].send("Show it")
        await _until(lambda: any(name == "openPage" for name, _ in browser.calls))
        assert chats[0].inspector is not None
        (run,) = chats[0].inspector.runs
        kinds = [event.type for event in run.events]
        assert (kinds.count("RUN_STARTED"), kinds.count("RUN_FINISHED")) == (1, 1)
        assert check_stream(run.as_stream()).valid


def test_the_lines_of_a_message_are_tidied_in_no_time() -> None:
    """A long row of spaces held up every user of the program."""
    text = "  a \n \n\n  b  c "
    assert _message({"content": {"type": "text", "text": text}}) == "a\nb  c"
    started = time.perf_counter()
    long = "a" + " " * 900_000 + "b"
    assert _message({"content": {"type": "text", "text": long}}) == ""
    assert time.perf_counter() - started < 2


# What an app keeps, saves and tells


def _file(uri: str, **content: Any) -> dict[str, Any]:
    return {"type": "resource", "resource": {"uri": uri, **content}}


async def test_a_file_is_saved_only_by_the_user() -> None:
    apps = Apps(request=_weather)
    async with _open(APP, apps) as (browser, session):
        saved: list[tuple[Any, ...]] = []
        browser.user.client.download = lambda *file: saved.append(file)  # type: ignore[union-attr,method-assign]
        contents = [
            _file("file:///a/../%2Fetc/export%20\u202e1.json", text="{}"),
            _file("file:///x.png", blob="AAEC"),
        ]
        browser.ask(1, "ui/download-file", {"contents": contents})
        await _until(lambda: bool(browser.question()))
        assert "export 1.json (2 B)\nx.png (3 B)" in browser.question()
        assert not saved
        browser.press("Save")
        assert await browser.answer(1) == ({}, None)
        octets = "application/octet-stream"
        assert saved == [
            (b"{}", "export 1.json", octets),
            (b"\x00\x01\x02", "x.png", octets),
        ]
        assert len([i for i in session.items if isinstance(i, MessageItem)]) == 1
        browser.ask(2, "ui/download-file", {"contents": contents})
        await _until(lambda: bool(browser.question()))
        browser.press("Cancel")
        assert (await browser.answer(2))[1]["code"] == -32000
        assert len(saved) == 2


@pytest.mark.parametrize(
    "contents",
    [
        None,
        [],
        ["x"],
        [_file("file:///x")],
        [_file("file:///x", blob="?")],
        [_file("file:///x", text="x")] * 6,
        [{"type": "resource_link", "uri": "javascript:alert(1)"}],
        [{"type": "resource_link", "uri": "/_nicegui"}],
        [{"type": "resource_link", "uri": "https://a.example"}] * 2,
    ],
)
async def test_a_wrong_file_is_refused(contents: Any) -> None:
    async with _open(APP, Apps(request=_weather)) as (browser, _):
        browser.ask(1, "ui/download-file", {"contents": contents})
        assert (await browser.answer(1))[1]["code"] == -32000
        assert not browser.question()


def _tells(text: str, **more: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], **more}


async def test_an_app_tells_the_agent_what_the_user_sees() -> None:
    """Each text takes the place of the one before, and goes until the user stops it."""
    runs = [APP, say("One"), say("Two"), say("Three")]
    agent = ScriptedAgent(runs)
    chats: list[ChatSession] = []
    apps = Apps(request=_weather, context_servers=["weather"])
    async with user_simulation(
        lambda: chats.append(web.chat(agent, apps=apps))
    ) as user:
        await user.open("/")
        browser, session = _Browser(user), chats[0]
        await session.send("Show it")
        browser.ask(1, "ui/update-model-context", _tells("old"))
        params = _tells(f"Oslo\u200b {HOSTILE}", structuredContent={"id": 7})
        browser.ask(2, "ui/update-model-context", params)
        assert await browser.answer(2) == ({}, None)
        (place,) = browser.find("agk-app-context")
        with user:
            seen = [e.text for e in ElementFilter(kind=ui.label).within(instance=place)]
        assert seen[1] == f'Oslo {HOSTILE}\n{{"id": 7}}'
        await session.send("And now?")
        (context,) = agent.inputs[1].context or []
        assert context.value == seen[1]
        assert "Weather" in context.description
        browser.press("Do not send it")
        assert not place.visible
        browser.ask(3, "ui/update-model-context", _tells("again"))
        assert (await browser.answer(3))[1]["message"] == "the user said no"
        await session.send("And then?")
        assert not agent.inputs[2].context


@pytest.mark.parametrize(
    ("servers", "params"),
    [
        ([], _tells("x")),
        (["other"], _tells("x")),
        (["weather"], _tells("x" * 4001)),
        (["weather"], {"content": [{"type": "image", "data": ""}]}),
        (["weather"], {"content": "x"}),
        (["weather"], {"structuredContent": [1]}),
    ],
)
async def test_a_context_that_is_not_allowed_is_refused(
    servers: list[str], params: dict[str, Any]
) -> None:
    apps = Apps(request=_weather, context_servers=servers)
    async with _open(APP, apps) as (browser, session):
        browser.ask(1, "ui/update-model-context", params)
        assert (await browser.answer(1))[1]["code"] == -32000
        assert not session._contexts_of_pages()


async def test_the_context_goes_with_its_page() -> None:
    apps = Apps(request=_weather, context_servers=["weather"])
    async with _open(APP, apps) as (browser, session):
        browser.ask(1, "ui/update-model-context", _tells("Oslo"))
        await browser.answer(1)
        assert session._contexts_of_pages()
        await session.new()
        assert not session._contexts_of_pages()


async def test_a_page_opens_again_as_the_user_left_it(tmp_path: Path) -> None:
    """The state is in the file and in the next frame, and never with the agent."""
    store = ConversationStore(tmp_path / "chats.db")
    chats: list[ChatSession] = []
    agent = ScriptedAgent([APP, say("One")])
    apps = Apps(request=_weather)
    async with user_simulation(
        lambda: chats.append(
            web.chat(agent, apps=apps, conversations=store, user="ada")
        )
    ) as user:
        await user.open("/")
        browser, session = _Browser(user), chats[0]
        await session.send("Show it")
        for key, state in enumerate(({"tab": 1}, {"tab": 2, "draft": "private"})):
            browser.ask(key, "ui/set-view-state", {"state": state})
        assert await browser.answer(0) == await browser.answer(1) == ({}, None)
        first = session.thread_id
        await session.new()
        browser.calls.clear()
        await session.open(first)
        await _until(lambda: any(name == "openPage" for name, _ in browser.calls))
        settings = next(v[0] for name, v in browser.calls if name == "openPage")
        assert settings["state"] == {"tab": 2, "draft": "private"}
        await session.send("And now?")
        assert "private" not in agent.inputs[1].model_dump_json()
        # The conversation takes it along
        await session.delete(first)
    assert b"private" not in b"".join(p.read_bytes() for p in tmp_path.iterdir())


@pytest.mark.parametrize(
    "params", [{}, {"state": [1]}, {"state": {"a": "x" * 140_000}}]
)
async def test_a_wrong_state_is_refused_for_ever(params: dict[str, Any]) -> None:
    async with _open(APP, Apps(request=_weather)) as (browser, _):
        browser.ask(1, "ui/set-view-state", params)
        assert (await browser.answer(1))[1]["code"] == -32602


async def test_a_state_that_cannot_be_saved_now(tmp_path: Path) -> None:
    """The page learns that a later try may work."""
    store = ConversationStore(tmp_path / "chats.db")
    chats: list[ChatSession] = []
    async with user_simulation(
        lambda: chats.append(
            web.chat(
                ScriptedAgent([APP]),
                apps=Apps(request=_weather),
                conversations=store,
                user="ada",
            )
        )
    ) as user:
        await user.open("/")
        browser = _Browser(user)
        await chats[0].send("Show it")

        def broken(*_: Any, **__: Any) -> bool:
            raise StoreError("the disk is full")

        store.save = broken  # type: ignore[method-assign]
        browser.ask(1, "ui/set-view-state", {"state": {}})
        assert (await browser.answer(1))[1]["code"] == -32603


async def test_a_page_of_the_agent_itself_keeps_nothing() -> None:
    async with _open(HTML) as (browser, _):
        browser.ask(1, "ui/set-view-state", {"state": {}})
        assert (await browser.answer(1))[1]["code"] == -32603
        browser.ask(2, "ui/update-model-context", _tells("x"))
        assert (await browser.answer(2))[1]["code"] == -32000


async def test_a_page_saves_its_work_before_it_goes() -> None:
    """Before another conversation, and before the page is drawn again or removed."""
    changed = show_activity("html", {"title": "New", "html": "<p>y</p>"})
    agent = ScriptedAgent([HTML, changed, HTML])
    chats: list[ChatSession] = []
    async with user_simulation(
        lambda: chats.append(web.chat(agent, apps=Apps()))
    ) as user:
        await user.open("/")
        session = chats[0]
        left: list[str] = []
        user.javascript_rules[re.compile(r".*agk\.closePage.*", re.DOTALL)] = lambda _: (
            left.append(session.thread_id)
        )
        await session.send("Show it")
        page = next(i for i in session.items if isinstance(i, ActivityItem))
        first = session.thread_id
        page.data = {**page.data, "html": "<p>z</p>"}
        await session._change(page)
        assert left == [first]
        await session._change(page)
        assert left == [first]
        await session.new()
        assert left[1] == first


async def test_an_app_learns_that_the_user_stopped_the_run() -> None:
    """A page can be there before the result of its tool."""
    step = show_activity(
        "mcp-apps", {"resourceUri": "ui://weather/map", "serverId": "weather"}
    )
    for is_stopped in (True, False):
        chats: list[ChatSession] = []
        agent = ScriptedAgent([[step, say("Thank you.")]], delay=0.05)
        async with user_simulation(
            partial(_add_chat, chats, agent, Apps(request=_weather))
        ) as user:
            await user.open("/")
            calls, session = _Browser(user).calls, chats[0]
            sending = asyncio.create_task(session.send("Show it"))
            await _until(partial(_has, calls, "openPage"))
            assert not [v for n, v in calls if n == "endCall"]
            if is_stopped:
                await session.stop()
            await asyncio.wait({sending})
            ended = [v for n, v in calls if n == "endCall"]
            assert ended == [["The run ended before the result." if is_stopped else ""]]


def _has(calls: list[tuple[str, list[Any]]], name: str) -> bool:
    return any(called == name for called, _ in calls)


def _add_chat(chats: list[ChatSession], agent: ScriptedAgent, apps: Apps) -> None:
    chats.append(web.chat(agent, apps=apps))


async def test_no_stays_no_when_the_agent_changes_the_page() -> None:
    apps = Apps(request=_weather, context_servers=["weather"])
    async with _open(APP, apps) as (browser, session):
        browser.ask(1, "ui/update-model-context", _tells("Oslo"))
        await browser.answer(1)
        browser.press("Do not send it")
        item = next(i for i in session.items if isinstance(i, ActivityItem))
        item.data = {**item.data, "toolInput": {"order": 2}}
        await session._change(item)
        browser.ask(2, "ui/update-model-context", _tells("Oslo"))
        assert (await browser.answer(2))[1]["message"] == "the user said no"
        assert not session._contexts_of_pages()


async def test_a_second_window_keeps_what_a_page_tells(tmp_path: Path) -> None:
    store = ConversationStore(tmp_path / "chats.db")
    apps = Apps(request=_weather, context_servers=["weather"])
    chats: list[ChatSession] = []
    agent = ScriptedAgent([APP, say("One")])
    async with user_simulation(
        lambda: chats.append(
            web.chat(agent, apps=apps, conversations=store, user="ann")
        )
    ) as user:
        await user.open("/")
        browser, session = _Browser(user), chats[0]
        await session.send("Show it")
        browser.ask(1, "ui/update-model-context", _tells("Oslo"))
        await browser.answer(1)
        second = User(user.http_client)
        await second.open("/")
        await chats[1].open(session.thread_id)
        (place,) = browser.find("agk-app-context")
        assert place.visible
        assert len(session._contexts_of_pages()) == 1
        # A no in one window counts in the other one
        browser.press("Do not send it")
        await _until(lambda: not place.visible)
        assert not chats[1]._contexts_of_pages()
        # Also after the program has started again
        again = ChatSession(ScriptedAgent([]), conversations=store, user="ann")
        saved = partial(store.load, "ann", session.thread_id)
        await _until(lambda: 'quiet_pages":["' in str(saved()))
        await again.open(session.thread_id)
        assert again._quiet_pages


async def test_a_state_after_an_error_of_the_store(tmp_path: Path) -> None:
    """A store of the application can raise anything, and the page asks again."""
    store = ConversationStore(tmp_path / "chats.db")
    chats: list[ChatSession] = []
    async with user_simulation(
        lambda: chats.append(
            web.chat(
                ScriptedAgent([APP]),
                apps=Apps(request=_weather),
                conversations=store,
                user="ada",
            )
        )
    ) as user:
        await user.open("/")
        browser, save = _Browser(user), store.save
        await chats[0].send("Show it")

        def broken(*_: Any, **__: Any) -> bool:
            raise ConnectionError("the database went away")

        store.save = broken  # type: ignore[method-assign]
        browser.ask(1, "ui/set-view-state", {"state": {"n": 1}})
        assert (await browser.answer(1))[1]["code"] == -32603
        store.save = save  # type: ignore[method-assign]
        browser.ask(2, "ui/set-view-state", {"state": {"n": 2}})
        assert await browser.answer(2) == ({}, None)


async def test_what_a_page_tells_reads_no_list_and_keeps_the_suggestions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A page can tell something new with each step of a slider."""
    store = ConversationStore(tmp_path / "chats.db")
    apps = Apps(request=_weather, context_servers=["weather"])
    chats: list[ChatSession] = []
    async with user_simulation(
        lambda: chats.append(
            web.chat(
                ScriptedAgent([APP]),
                apps=apps,
                conversations=store,
                user="ann",
                suggestions=["Go on"],
            )
        )
    ) as user:
        await user.open("/")
        browser = _Browser(user)
        await chats[0].send("Show it")
        await asyncio.sleep(0.05)
        reads: list[str] = []
        read = store.list_conversations

        def count(*arguments: Any, **options: Any) -> Any:
            reads.append("read")
            return read(*arguments, **options)

        monkeypatch.setattr(store, "list_conversations", count)
        (row,) = browser.find("agk-suggestions")
        before = [element.id for element in row]
        for key in range(5):
            browser.ask(key, "ui/update-model-context", _tells(f"step {key}"))
            await browser.answer(key)
        await asyncio.sleep(0.05)
        (place,) = browser.find("agk-app-context")
        assert place.visible
        assert (reads, [element.id for element in row]) == ([], before)
        # Another status with the same suggestions, such as after a new title
        await chats[0]._tell_status()
        assert [element.id for element in row] == before
