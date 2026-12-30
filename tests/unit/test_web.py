"""Tests of the web channel in NiceGUI's own simulation of a browser."""

import asyncio
import inspect
import json
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from nicegui import Client, ElementFilter, app, ui
from nicegui.testing import User, user_simulation

from ag_ui_kit import (
    Actions,
    Button,
    Card,
    ChatSession,
    ComponentRegistry,
    Input,
    Interaction,
    Labels,
    Option,
    ScriptedAgent,
    Select,
    Table,
    frontend_tool,
    terminal,
    web,
)
from ag_ui_kit.client.scripted import (
    ask_approval,
    call_frontend_tool,
    call_tool,
    fail,
    finish_tool,
    patch_state,
    say,
    set_state,
    think,
)
from ag_ui_kit.config import KEEP_RUNNING
from ag_ui_kit.models import list_widgets, widget_example
from ag_ui_kit.web.theme import chart_theme

HOSTILE = (
    "<script>alert(1)</script> <img src=x onerror=alert(2)> "
    "[link](javascript:alert(3)) {{ 1 + 1 }}"
)


@asynccontextmanager
async def _open(root: Callable[[], Any]) -> AsyncIterator[User]:
    """Open a page in a simulated browser."""
    async with user_simulation(root) as user:
        await user.open("/")
        yield user


def _chat(agent: ScriptedAgent, **options: Any) -> AbstractAsyncContextManager[User]:
    """Open a page that holds a chat."""
    return _open(lambda: web.chat(agent, **options))


def _send(user: User, text: str) -> None:
    """Write a message and press Enter."""
    user.find(ui.textarea).type(text).trigger("keydown.enter.exact")


def _elements(user: User, kind: type[Any]) -> list[Any]:
    """List the elements of a kind on the page, in the order they were made."""
    with user:
        return sorted(ElementFilter(kind=kind), key=lambda element: element.id)


async def test_a_message_is_answered() -> None:
    """The answer is drawn as Markdown, and the box is free again."""
    async with _chat(ScriptedAgent([say("Hello, **Ann**.")]), title="Shop") as user:
        await user.should_see("Shop")
        _send(user, "Hi")
        await user.should_see("Hi")
        await user.should_see(kind=ui.markdown, content="Hello, **Ann**.")
        (box,) = _elements(user, ui.textarea)
        assert (box.value, box.enabled, "readonly" in box.props) == ("", True, False)
        (markdown,) = _elements(user, ui.markdown)
        assert "<strong>Ann</strong>" in markdown.props["innerHTML"]


async def test_a_long_answer_is_not_drawn_for_each_word(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The server draws the whole answer each time, and other users wait meanwhile."""
    drawn: list[str] = []
    original = ui.markdown.set_content

    def set_content(self: ui.markdown, content: str) -> None:
        drawn.append(content)
        original(self, content)

    monkeypatch.setattr(ui.markdown, "set_content", set_content)
    words = " ".join(str(number) for number in range(100))
    agent = ScriptedAgent([[think(words), say(words)]], delay=0.002)
    async with _chat(agent) as user:
        _send(user, "Count")
        start = asyncio.get_running_loop().time()
        # On Windows each of the 200 pieces waits at least 16 ms
        for _ in range(500):
            texts = [element.content for element in _elements(user, ui.markdown)]
            if texts == [words, words]:
                break
            await asyncio.sleep(0.02)
        took = asyncio.get_running_loop().time() - start
        # Some pieces on the way, and in the end all of it
        assert 4 < len(drawn) <= 2 * (took / 0.05 + 2)
        await user.should_see("99")
        assert texts == [words, words]


async def test_a_page_has_the_language_of_its_texts() -> None:
    """A screen reader takes the pronunciation from it."""
    labels = Labels(language="de", welcome="Womit kann ich helfen?")
    async with _chat(ScriptedAgent([say("Ja.")]), labels=labels) as user:
        chats = [e for e in _elements(user, ui.element) if "agk-chat" in e.classes]
        assert [chat.props["lang"] for chat in chats] == ["de"]


async def test_a_page_that_goes_draws_nothing_more() -> None:
    """The timer of a text that still arrives ends with its page."""
    agent = ScriptedAgent([say("a " * 500)], delay=0.001)
    channels: list[Any] = []
    original = web.WebChannel.start

    async def start(self: Any) -> None:
        channels.append(self)
        await original(self)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(web.WebChannel, "start", start)
        async with _chat(agent) as user:
            _send(user, "Go")
            async with asyncio.timeout(5):
                while not channels[0]._late:
                    await asyncio.sleep(0.001)
            (view,) = channels[0]._late
            timer = view.late
            await channels[0].stop()
            assert timer.cancelled()
            assert channels[0]._late == []


async def test_the_page_shows_that_the_agent_works() -> None:
    """The dots are there while a run goes, and the buttons of an answer are not."""
    go_on = asyncio.Event()

    @frontend_tool
    async def wait() -> str:
        """Wait."""
        await go_on.wait()
        return "done"

    agent = ScriptedAgent([call_frontend_tool("wait"), say("Ready.")])
    async with _chat(agent, tools=[wait]) as user:

        def shown() -> tuple[bool, bool]:
            with user:
                marked = list(ElementFilter(kind=ui.element))
                dots = [e for e in ElementFilter(only_visible=True) if _is_dots(e)]
            return bool(dots), any("agk-busy" in e.classes for e in marked)

        assert shown() == (False, False)
        _send(user, "Go")
        await user.should_see("Wait: running")
        assert shown() == (True, True)
        go_on.set()
        await user.should_see("Ready.")
        await asyncio.sleep(0.05)
        assert shown() == (False, False)


def _is_dots(element: ui.element) -> bool:
    """Tell whether an element is the sign that the agent works."""
    return "agk-working" in element.classes


async def test_the_suggestions_stand_where_the_tab_key_finds_them() -> None:
    """They follow the box of an empty chat, and stand before it once there are messages."""
    async with _chat(ScriptedAgent([say("Hello.")]), suggestions=["Hi"]) as user:

        def order() -> list[str]:
            names = ("agk-composer", "agk-suggestions")
            with user:
                found = [
                    name for e in ElementFilter() for name in names if name in e.classes
                ]
            return found

        await user.should_see("Hi")
        assert order() == ["agk-composer", "agk-suggestions"]
        user.find("Hi").click()
        await user.should_see("Hello.")
        assert order() == ["agk-suggestions", "agk-composer"]


async def test_a_suggestion_is_sent() -> None:
    """A click sends its text, and new suggestions follow the run."""

    def suggest(session: ChatSession) -> list[str]:
        return ["Thanks"] if session.messages else ["Which orders are late?"]

    agent = ScriptedAgent([say("Order 1042.")])
    async with _chat(agent, suggestions=suggest) as user:
        await user.should_see("Which orders are late?")
        user.find("Which orders are late?").click()
        await user.should_see("Order 1042.")
        await user.should_see("Thanks")
        assert agent.inputs[0].messages[0].content == "Which orders are late?"


async def test_tools_and_state_are_drawn_as_cards() -> None:
    """A result becomes a table, and the table of the state changes in place."""
    cards = ComponentRegistry()
    cards.state("/orders")(lambda orders: Card(widgets=[Table.from_records(orders)]))
    cards.tool("count")(
        lambda result: Card(widgets=[Button(id="n", label=f"{result} late")])
    )
    script = [
        call_tool("count", {"status": "late"}, result=1),
        set_state({"orders": [{"id": 1042, "status": "late"}]}),
        patch_state(
            [{"op": "replace", "path": "/orders/0/status", "value": "cancelled"}]
        ),
    ]
    async with _chat(ScriptedAgent([script]), cards=cards) as user:
        _send(user, "Go")
        await user.should_see("1 late")
        await user.should_see(ui.table)
        (table,) = _elements(user, ui.table)
        assert table.rows == [{"key": 0, "0": 1042, "0-text": "1042", "1": "cancelled"}]
        (tool,) = _elements(user, ui.expansion)
        assert tool.text == "Count: done"
        # The name of the function and the arguments are in the details
        await user.should_see("count")
        await user.should_see('"status": "late"')


@pytest.mark.parametrize(
    ("button", "status", "tool_status"),
    [("Approve", "Approved", "done"), ("Deny", "Denied", "denied")],
)
async def test_an_approval_is_answered(
    button: str, status: str, tool_status: str
) -> None:
    """The buttons answer the agent and give way to the answer."""

    def second(run_input: Any) -> Any:
        approved = run_input.resume[0].payload["approved"]
        return [finish_tool("gone"), say("Cancelled.")] if approved else say("Kept.")

    agent = ScriptedAgent([ask_approval("cancel_order", {"id": 1042}), second])
    async with _chat(agent) as user:
        _send(user, "Cancel 1042")
        await user.should_see("Cancel order?")
        await user.should_see("1042")
        await user.should_see("Answer the question above, or press Stop")
        # Locked, but not switched off, because it would lose the cursor
        (box,) = _elements(user, ui.textarea)
        assert (box.enabled, box.props["readonly"]) == (True, True)
        user.find(kind=ui.button, content=button).click()
        await user.should_see(status)
        await user.should_see("Cancelled." if button == "Approve" else "Kept.")
        await user.should_not_see(kind=ui.button, content=button)
        assert _elements(user, ui.expansion)[0].text == f"Cancel order: {tool_status}"


async def test_a_component_takes_the_place_of_a_card() -> None:
    """An approval keeps its buttons below the component, and a broken component its card."""
    components = ComponentRegistry()
    components.tool("total")(lambda result: ui.linear_progress(result))
    components.tool("broken")(lambda result: result["x"])
    components.approval("cancel")(
        lambda arguments: ui.label(f"Really {arguments['id']}?")
    )
    cards = ComponentRegistry()
    cards.tool("broken")(
        lambda result: Card(widgets=[Button(id="b", label="The card")])
    )
    script = [
        call_tool("total", result=0.5),
        call_tool("broken", result={}),
        ask_approval("cancel", {"id": 7}),
    ]
    agent = ScriptedAgent([script, say("Done")])
    async with _chat(agent, components=components, cards=cards) as user:
        _send(user, "Go")
        await user.should_see("Really 7?")
        await user.should_see("The card")
        assert _elements(user, ui.linear_progress)[0].value == 0.5
        await user.should_not_see("Cancel?")
        user.find("Approve").click()
        await user.should_see("Done")


async def test_an_element_of_the_application_follows_the_state() -> None:
    """A function that draws a part of the state runs again when the state changes."""
    components = ComponentRegistry()
    components.state("/count")(lambda count: ui.label(f"{count} orders"))
    script = [[set_state({"count": 3}), say("Three.")], [set_state({"count": 4})]]
    async with _chat(ScriptedAgent(script), components=components) as user:
        _send(user, "Go")
        await user.should_see("3 orders")
        await user.should_see("Three.")
        _send(user, "Again")
        await user.should_see("4 orders")
        await user.should_not_see("3 orders")


async def test_a_chart_gets_the_colours_of_the_chat() -> None:
    """A chart with a theme of its own keeps it."""
    components = ComponentRegistry()
    components.tool("plain")(lambda result: ui.echart({"series": []}))
    components.tool("own")(lambda result: ui.echart({"series": []}, theme="dark"))
    script = [call_tool("plain", result=1), call_tool("own", result=1), say("Done.")]
    async with _chat(ScriptedAgent([script]), components=components) as user:
        _send(user, "Go")
        await user.should_see("Done.")
        plain, own = _elements(user, ui.echart)
        assert plain.props["theme"] == chart_theme()
        assert plain.props["renderer"] == "svg"
        assert own.props["theme"] == "dark"


async def test_a_click_carries_the_values_of_its_card() -> None:
    """The handler gets what the user typed and picked."""
    seen: list[Interaction] = []
    cards = ComponentRegistry()

    @cards.tool("form")
    def form(result: Any) -> Card:
        options = [Option(label="Damaged", value="d"), Option(label="Late", value="l")]
        return Card(
            widgets=[
                Input(id="note", label="Note", value="Sorry"),
                Select(id="reason", label="Reason", options=options, value="d"),
                Actions(items=[Button(id="refund", label="Refund", value=1042)]),
            ]
        )

    def refund(interaction: Interaction, session: ChatSession) -> None:
        seen.append(interaction)
        raise RuntimeError("no money")

    agent = ScriptedAgent([call_tool("form", result=1)])
    async with _chat(agent, cards=cards, actions={"refund": refund}) as user:
        _send(user, "Go")
        await user.should_see("Refund")
        user.find(kind=ui.input).type(" Ann")
        user.find(ui.select).click()
        user.find("Late").click()
        user.find("Refund").click()
        for _ in range(20):
            if user.notify.messages:
                break
            await asyncio.sleep(0.05)
        assert (seen[0].value, seen[0].values) == (
            1042,
            {"note": "Sorry Ann", "reason": "l"},
        )
        assert user.notify.contains("RuntimeError: no money")


async def test_a_choice_alone_is_sent_at_once() -> None:
    """A select in a card without a button is the whole answer."""
    cards = ComponentRegistry()
    options = [
        Option(label="Late orders", value="late"),
        Option(label="All", value="all"),
    ]
    pick = Select(id="which", label="Which", options=options)
    cards.tool("ask")(lambda result: Card(widgets=[pick]))
    agent = ScriptedAgent([call_tool("ask", result=1), say("Here.")])
    async with _chat(agent, cards=cards) as user:
        _send(user, "Go")
        await user.should_see(ui.select)
        user.find(ui.select).click()
        user.find("Late orders").click()
        await user.should_see("Here.")
        assert agent.inputs[1].messages[-1].content == "late"


async def test_a_refused_choice_goes_back() -> None:
    """While a question is open the list keeps its choice, which can be made again later."""
    options = [Option(label="Late", value="late"), Option(label="Lost", value="lost")]
    pick = Select(id="why", label="Why", options=options, value="lost")
    cards = ComponentRegistry()
    cards.tool("ask")(lambda result: Card(widgets=[pick]))
    asked = [call_tool("ask", result=1), ask_approval("wipe", {"id": 1})]
    agent = ScriptedAgent([asked, say("Kept."), say("Here.")])
    async with _chat(agent, cards=cards) as user:
        _send(user, "Go")
        await user.should_see("Wipe?")
        (select,) = _elements(user, ui.select)
        select.set_value("late")
        assert select.value == "lost"
        user.find("Deny").click()
        await user.should_see("Kept.")
        select.set_value("late")
        await user.should_see("Here.")
        assert select.value == "late"
        assert agent.inputs[2].messages[-1].content == "late"


async def test_an_error_is_shown() -> None:
    """The words of the agent are on the page, and the chat goes on."""
    async with _chat(ScriptedAgent([fail("no model"), say("Better.")])) as user:
        _send(user, "Go")
        await user.should_see("no model")
        assert "sym_r_error" in [i.props["name"] for i in _elements(user, ui.icon)]
        _send(user, "Again")
        await user.should_see("Better.")


@pytest.mark.parametrize("name", [info.name for info in list_widgets()])
async def test_each_widget_is_drawn(name: str) -> None:
    """The example of every widget has its text or its element on the page."""
    payload = widget_example(name).payload
    seen: dict[str, Any] = {
        "text": "Order 1042 is two days late.",
        "markdown": ui.markdown,
        "header": "2 of 14 orders",
        "section": "Orders wait longest for a packer.",
        "fields": "Ann Lee",
        "image": "Parcel of order 1042",
        "divider": ui.separator,
        "actions": "Keep the order",
        "button": "Refund the order",
        "select": ui.select,
        "input": ui.textarea,
        "number_input": "Number of parcels",
        "date_input": "Day of the delivery",
        "time_input": "Time of the pickup",
        "password_input": "Code of the voucher",
        "table": "Orders past their date",
        "bar_chart": "Wait for a packer",
        "line_chart": "Orders by hour",
        "pie_chart": "Reasons for a return",
        "scatter_chart": "Weight and price",
        "radar_chart": "Two carriers",
        "gauge_chart": "Warehouse",
        "heatmap_chart": "Orders by day and hour",
        "alert": "Two orders are late",
        "badges": "Gift",
        "code": "model.yaml",
        "metrics": "Wait for a packer",
        "progress": "340 of 500 orders",
        "tasks": "Waits for its port",
        "timeline": "By Ann Lee",
        "tree": ui.tree,
        "diagram": ui.mermaid,
        "columns": "Ann Lee, Bremen",
        "carousel": "Wool scarf",
        "tabs": ui.tabs,
        "collapsible": ui.expansion,
        "tags_input": "Tags of the order",
        "checkbox": ui.checkbox,
        "slider": "Packers at work",
        "rating": ui.rating,
        "gallery": ui.element,
        "video": ui.video,
        "audio": ui.audio,
        "links": "Returns of damaged parcels",
        "map": "Stop 2, about 14:30",
    }
    card = Card.model_validate({"widgets": [payload]})
    async with _open(lambda: web.draw_card(card)) as user:
        await user.should_see(seen[name])


async def test_only_a_message_of_the_user_goes_to_the_end(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An answer does not move the page of a user who reads an earlier part."""
    shown: list[int] = []
    monkeypatch.setattr(web.WebChannel, "_show_end", lambda self: shown.append(1))
    async with _chat(ScriptedAgent([say("Three.")])) as user:
        _send(user, "Go")
        await user.should_see("Three.")
        assert len(shown) == 1


async def test_a_column_is_drawn_by_what_it_holds() -> None:
    """Numbers stand at the right, and only a column of long texts breaks its lines."""
    rows: list[list[Any]] = [[1041, 3, "word " * 30], [1042, None, ""]]
    table = Table(columns=["Order", "Days late", "Note"], rows=rows)
    async with _open(lambda: web.draw_card(Card(widgets=[table]))) as user:
        (drawn,) = _elements(user, ui.table)
        assert [(c["align"], c["classes"]) for c in drawn.columns] == [
            ("left", ""),
            ("right", "agk-cell-number"),
            ("left", "agk-cell-long"),
        ]


async def test_a_number_of_a_table_keeps_its_form() -> None:
    """The browser gets the text of a number, because it would write 59.0 as 59."""
    table = Table(columns=["Packers", "Used"], rows=[[2, 88.6], [3, 59.0], ["?", None]])
    async with _open(lambda: web.draw_card(Card(widgets=[table]))) as user:
        (drawn,) = _elements(user, ui.table)
        assert [row["1"] for row in drawn.rows] == [88.6, 59.0, None]
        assert [row.get("1-text") for row in drawn.rows] == ["88.6", "59.0", None]
        assert "1-text" in drawn.columns[1][":format"]


async def test_only_a_box_with_several_lines_grows() -> None:
    """A text box of one line keeps its height."""
    boxes = [Input(id=str(n), label="Note", multiline=bool(n)) for n in range(2)]
    async with _open(lambda: web.draw_card(Card(widgets=[*boxes]))) as user:
        # The box with several lines is a kind of the other
        line, area = _elements(user, ui.input)
        assert ("autogrow" in line.props, "autogrow" in area.props) == (False, True)


async def test_text_of_an_agent_cannot_run_code() -> None:
    """Hostile text is text everywhere, and Markdown is always sanitized."""
    card = {
        "widgets": [
            {"type": "text", "text": HOSTILE},
            {"type": "markdown", "text": HOSTILE},
            {"type": "header", "text": HOSTILE, "subtitle": HOSTILE},
            {"type": "section", "title": HOSTILE, "text": HOSTILE},
            {"type": "fields", "fields": [{"label": HOSTILE, "value": HOSTILE}]},
            {
                "type": "image",
                "url": "https://example.com/a.png",
                "alt": 'x" onerror="alert(4)',
                "caption": HOSTILE,
            },
            {"type": "button", "id": "b", "label": HOSTILE},
            {
                "type": "select",
                "id": "s",
                "label": HOSTILE,
                "options": [{"label": HOSTILE, "value": "a"}],
            },
            {"type": "input", "id": "i", "label": HOSTILE, "placeholder": HOSTILE},
            {"type": "table", "columns": [HOSTILE], "rows": [[HOSTILE]]},
        ]
    }
    cards = ComponentRegistry()
    cards.tool("t")(Card.model_validate)
    script = [call_tool("t", {"x": HOSTILE}, result=card), say(HOSTILE), fail(HOSTILE)]
    async with _chat(ScriptedAgent([script]), cards=cards) as user:
        _send(user, HOSTILE)
        await user.should_see(kind=ui.markdown, content="alert(1)")
        await user.should_see(kind=ui.label, content="alert(1)")
        with user:
            elements = list(ElementFilter())
        assert not [e for e in elements if isinstance(e, ui.html)]
        markdowns = [e for e in elements if isinstance(e, ui.markdown)]
        assert len(markdowns) == 2
        assert all(e.props["sanitize"] is True for e in markdowns)
        pictures = [e for e in elements if e.tag == "img"]
        (picture,) = [e for e in pictures if "agk-logo" not in e.classes]
        assert picture.props["alt"] == 'x" onerror="alert(4)'
        assert "onerror" not in picture.props
        # Quasar reads HTML in a table or a list only where a slot or a prop asks for it
        assert not [
            e
            for e in elements
            if "html" in json.dumps(list(e.props)).lower()
            and not isinstance(e, ui.markdown)
        ]


async def test_a_reload_keeps_the_conversation(tmp_path: Path) -> None:
    """`run` serves one conversation for each browser tab."""
    main = tmp_path / "main.py"
    main.write_text(
        "from ag_ui_kit import ScriptedAgent, web\n"
        "from ag_ui_kit.client.scripted import say\n"
        "web.run(ScriptedAgent([say('Hello.'), say('Again.')]), title='Shop')\n",
        encoding="utf-8",
    )
    async with user_simulation(main_file=main) as user:
        await user.open("/")
        await user.should_see("Shop")
        _send(user, "Hi")
        await user.should_see("Hello.")
        await user.open("/")
        await user.should_see("Hello.")
        _send(user, "Hi")
        await user.should_see("Again.")
        first, user.tab_id = user.tab_id, "another tab"
        await user.open("/")
        await user.should_see("Shop")
        await user.should_not_see("Hello.")
        # What NiceGUI does for a tab that the user duplicates
        await app.storage._create_tab_storage("a copy", first)
        user.tab_id = "a copy"
        await user.open("/")
        await user.should_see("Shop")
        await user.should_not_see("Hello.")


async def test_a_visit_without_a_browser_is_no_error(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A health check asks for the page and never connects, so NiceGUI drops its page."""
    main = tmp_path / "main.py"
    main.write_text(
        "from ag_ui_kit import ScriptedAgent, web\n"
        "web.run(ScriptedAgent([]), title='Shop')\n",
        encoding="utf-8",
    )
    async with user_simulation(main_file=main) as user:
        before = set(Client.instances)
        assert (await user.http_client.get("/")).status_code == 200
        (visit,) = set(Client.instances) - before
        Client.instances[visit].delete()
        await asyncio.sleep(0.1)
        assert [r.message for r in caplog.records if r.levelname == "ERROR"] == []


async def test_functions_of_the_application_can_use_the_page() -> None:
    """A front-end tool and `on_error` find the page of their user."""

    @frontend_tool
    def tell(text: str) -> str:
        ui.notify(text)
        return "told"

    @frontend_tool(approval=True)
    def ask(text: str) -> str:
        ui.notify(text)
        return "told"

    agent = ScriptedAgent(
        [
            [call_frontend_tool("tell", {"text": "one"})],
            [call_frontend_tool("ask", {"text": "two"})],
            fail("no model"),
        ]
    )
    options = {"tools": [tell, ask], "on_error": lambda e: ui.notify(f"three {e}")}
    async with _chat(agent, **options) as user:
        _send(user, "Go")
        await user.should_see("Approve")
        user.find("Approve").click()
        await user.should_see("Try again")
        assert user.notify.messages == ["one", "two", "three no model"]


async def test_an_error_of_late_suggestions_finds_the_page() -> None:
    """They come from a task of their own, which still knows the page of its user."""

    async def suggest(session: ChatSession) -> list[str]:
        await asyncio.sleep(0)
        raise ValueError("no ideas")

    options = {"suggestions": suggest, "on_error": lambda e: ui.notify(str(e))}
    async with _chat(ScriptedAgent([say("Hi.")]), **options) as user:
        _send(user, "Hello")
        await user.should_see("Hi.")
        async with asyncio.timeout(5):
            while not user.notify.messages:
                await asyncio.sleep(0.01)
        assert set(user.notify.messages) == {"no ideas"}


async def test_the_browser_tab_has_the_name_of_the_agent(tmp_path: Path) -> None:
    """Without a title, the tab takes the name as the title bar does."""
    main = tmp_path / "main.py"
    main.write_text(
        "from ag_ui.core import AgentCapabilities, IdentityCapabilities\n"
        "from ag_ui_kit import ScriptedAgent, web\n"
        "name = IdentityCapabilities(name='Shop')\n"
        "from ag_ui_kit.client.scripted import say\n"
        "agent = ScriptedAgent([say('Hi.')], capabilities=AgentCapabilities(identity=name))\n"
        "web.run(agent, brand=web.Brand(icon='SA'))\n",
        encoding="utf-8",
    )
    async with user_simulation(main_file=main) as user:
        page = await user.open("/")
        await user.should_see("Shop")
        assert page.title == "Shop"
        _send(user, "Hello")
        await user.should_see("Hi.")
        answer = await user.http_client.get("/")
        assert "data:image/svg+xml" in answer.text


async def test_an_answer_is_rated_and_asked_for_again() -> None:
    """The buttons of an answer reach the application and the agent."""
    seen: list[Any] = []
    agent = ScriptedAgent([say("First."), say("Second.")])
    options = {
        "on_rating": lambda item, session: seen.append(item.rating),
        "message_actions": {"Keep": lambda item, session: seen.append(item.text)},
        "labels": Labels(good_answer="Gut", regenerate="Neu"),
    }
    async with _chat(agent, **options) as user:
        _send(user, "Hi")
        await user.should_see("First.")
        await user.should_see("Keep")
        _click(user, "Gut")
        await asyncio.sleep(0.05)
        _click(user, "Gut")
        await asyncio.sleep(0.05)
        user.find(kind=ui.button, content="Keep").click()
        await asyncio.sleep(0.05)
        assert seen == ["up", None, "First."]
        _click(user, "Neu")
        await user.should_see("Second.")
        await user.should_not_see("First.")


async def test_the_rating_is_off_by_default() -> None:
    """Without a function that takes it, an answer has no rating."""
    async with _chat(ScriptedAgent([say("Hello.")])) as user:
        _send(user, "Hi")
        await user.should_see("Hello.")
        names = [e.props.get("aria-label") for e in _elements(user, ui.button)]
        assert "Answer again" in names
        assert "Good answer" not in names


async def test_a_failed_run_is_tried_again() -> None:
    """The error has a button that starts the run again, and then it is gone."""
    errors: list[Exception] = []
    agent = ScriptedAgent([fail("no model"), say("Hello.")])
    async with _chat(agent, on_error=errors.append) as user:
        _send(user, "Hi")
        await user.should_see("no model")
        user.find(kind=ui.button, content="Try again").click()
        await user.should_see("Hello.")
        await user.should_not_see("no model")
        assert len(errors) == 1


async def test_the_texts_are_those_of_the_application() -> None:
    """The box, the greeting and the tool calls take their texts from the labels."""
    labels = Labels(
        welcome="Womit kann ich helfen?",
        hint="Etwa nach einer Bestellung.",
        placeholder="Nachricht schreiben",
        message="Nachricht",
        tools={"list_orders": "Bestellungen"},
        tool_done="fertig",
    )
    agent = ScriptedAgent([call_tool("list_orders", result=1)])
    async with _chat(agent, labels=labels) as user:
        await user.should_see("Womit kann ich helfen?")
        await user.should_see("Etwa nach einer Bestellung.")
        (box,) = _elements(user, ui.textarea)
        assert box.props["placeholder"] == "Nachricht schreiben"
        assert box.props["aria-label"] == "Nachricht"
        _send(user, "Hallo")
        await user.should_see("Bestellungen")
        assert _elements(user, ui.expansion)[0].text == "Bestellungen: fertig"


async def test_reasoning_is_folded_under_one_line() -> None:
    """The line says how long the agent thought, and the thoughts are Markdown."""
    script = [think("An order is **late**."), think(), say("Order 1042.")]
    async with _chat(ScriptedAgent([script])) as user:
        _send(user, "Hi")
        await user.should_see("Order 1042.")
        first, second = _elements(user, ui.expansion)
        assert not first.value
        assert first.props["label"] == "Thought for a moment"
        assert not first.props["disable"]
        await user.should_see(kind=ui.markdown, content="An order is **late**.")
        # An agent that keeps its thoughts to itself has nothing to open
        assert second.props["disable"]


async def test_the_result_of_a_call_is_in_its_details() -> None:
    """Data is JSON with one entry on each line, and a text is as the tool wrote it."""
    script = [
        call_tool("find_order", result={"id": 1042}),
        call_tool("read_note", result="Leave it at the door."),
    ]
    async with _chat(ScriptedAgent([script])) as user:
        _send(user, "Go")
        await user.should_see("Leave it at the door.")
        texts = [label.text for label in _elements(user, ui.label)]
        assert '{\n  "id": 1042\n}' in texts
        assert "Leave it at the door." in texts


async def test_a_question_shows_a_command_in_its_own_order() -> None:
    """The signs that turn the direction of a text are not on the page."""
    agent = ScriptedAgent([ask_approval("run", {"command": "delete \u202eknil.on"})])
    async with _chat(agent) as user:
        _send(user, "Go")
        await user.should_see("delete knil.on")
        # In the text of a list, Python would write the sign as an escape
        assert not [e for e in _elements(user, ui.label) if "\u202e" in e.text]


async def test_calls_in_a_row_are_one_line() -> None:
    """Two calls fold into one line, which opens to them, and a card stands on its own."""
    cards = ComponentRegistry()
    cards.tool("chart")(lambda result: Card(widgets=[Button(id="b", label="Chart")]))
    script = [
        call_tool("find_customer", result=1),
        call_tool("list_parcels", result=2),
        call_tool("chart", result=3),
        call_tool("read_weather", result=4),
        say("Done."),
    ]
    async with _chat(ScriptedAgent([script]), cards=cards) as user:
        _send(user, "Go")
        await user.should_see("Done.")
        await user.should_see("Used 2 tools")

        def folded() -> list[bool]:
            views = [e for e in _elements(user, ui.column) if "agk-tool" in e.classes]
            return ["agk-folded" in view.classes for view in views]

        assert folded() == [True, True, False, False]
        (line,) = [
            e for e in _elements(user, ui.button) if "agk-group-line" in e.classes
        ]
        assert "agk-call-done" in line.classes
        _press(line)
        assert folded() == [False] * 4
        assert line.props["aria-expanded"] == "true"


def _is_open(user: User) -> bool:
    """Tell whether the panel is open."""
    (panel,) = [e for e in _elements(user, ui.element) if "agk-panel" in e.classes]
    return bool(panel.visible)


def _click(user: User, name: str) -> None:
    """Click the button that has a name and no text."""
    (button,) = [
        e for e in _elements(user, ui.button) if e.props.get("aria-label") == name
    ]
    _press(button)


def _press(button: ui.button) -> None:
    """Click a button."""
    for listener in button._event_listeners.values():
        if listener.type == "click":
            button._handle_event({"listener_id": listener.id, "args": {}})


@pytest.mark.parametrize("layout", ["sidebar", "popup"])
async def test_a_panel_opens_and_closes(layout: Any) -> None:
    """The button opens the chat, and the cross closes it."""
    async with _chat(ScriptedAgent([say("Hello.")]), layout=layout) as user:
        assert not _is_open(user)
        _click(user, "Open the chat")
        assert _is_open(user)
        _send(user, "Hi")
        await user.should_see("Hello.")
        _click(user, "Close the chat")
        assert not _is_open(user)
    async with _chat(ScriptedAgent([]), layout=layout, is_open=True) as user:
        assert _is_open(user)


async def test_a_part_is_drawn_by_the_application() -> None:
    """A function takes the place of the title and the greeting, and adds a footer."""
    parts = {
        "title": lambda session: ui.label("My shop"),
        "welcome": lambda session: ui.label(f"{len(session.items)} messages"),
        "footer": lambda session: ui.label("An agent can be wrong."),
    }
    async with _chat(ScriptedAgent([]), title="Orders", parts=parts) as user:
        for text in ("My shop", "0 messages", "An agent can be wrong."):
            await user.should_see(text)
        await user.should_not_see("How can I help?")
        await user.should_not_see("Orders")


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"layout": "window"}, "layout is 'window'"),
        ({"parts": {"header": print}}, "parts has 'header'"),
    ],
)
async def test_a_wrong_option_is_refused(options: Any, message: str) -> None:
    """The message names the option."""

    def root() -> None:
        with pytest.raises(ValueError, match=message):
            web.chat(ScriptedAgent([]), **options)
        ui.label("Refused")

    async with _open(root) as user:
        await user.should_see("Refused")


def test_every_entry_point_has_the_same_options() -> None:
    """A chat moves between web and terminal, and only its look has options of its own."""

    def options(function: Any) -> dict[str, Any]:
        parameters = inspect.signature(function).parameters
        return {n: p.default for n, p in parameters.items() if n != "self"}

    expected = options(ChatSession.__init__)
    look: dict[str, Any] = {"theme": None, "brand": None, "voice": None, "parts": None}
    # A run in the terminal ends with the program
    look["keep_running"] = KEEP_RUNNING
    both = {"times": False, "notices": True}
    look |= both
    place = {"layout": "inline", "is_open": False}
    assert options(web.chat) == {**expected, **look, **place}
    own = {"theme": None, "parts": None, **both}
    assert options(terminal.ChatApp.__init__) == {**expected, **own}
    assert options(terminal.run) == {**expected, **own}
    # A page has many users, so it takes a function that names one
    server = {"host": "127.0.0.1", "port": 8080, "show": True, "user": None}
    assert options(web.run) == {**expected, **look, **server}


async def test_a_refused_tick_goes_back() -> None:
    """The boxes show what the agent knows, and the tick can be made again later."""
    options = [Option(label="Late", value="late"), Option(label="Lost", value="lost")]
    pick = Select(id="why", label="Why", options=options, multiple=True)
    cards = ComponentRegistry()
    cards.tool("ask")(lambda result: Card(widgets=[pick]))
    asked = [call_tool("ask", result=1), ask_approval("wipe", {"id": 1})]
    agent = ScriptedAgent([asked, say("Kept."), say("Here.")])
    async with _chat(agent, cards=cards) as user:
        _send(user, "Go")
        await user.should_see("Wipe?")
        late, _ = _elements(user, ui.checkbox)
        late.set_value(True)
        assert late.value is False
        user.find("Deny").click()
        await user.should_see("Kept.")
        late.set_value(True)
        await user.should_see("Here.")
        assert late.value is True
