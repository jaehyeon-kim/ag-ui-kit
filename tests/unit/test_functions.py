"""Tests of the functions behind a card, which the card or the agent calls."""

import asyncio
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

import jsonschema
import pytest
from ag_ui.core import RunAgentInput, UserMessage
from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

from ag_ui_kit import (
    A2UI,
    Button,
    Catalog,
    CatalogFunction,
    ChatBusyError,
    ChatSession,
    ConversationStore,
    Input,
    Interaction,
    Labels,
    ScriptedAgent,
    Text,
    catalog_function,
)
from ag_ui_kit.client import store as holds
from ag_ui_kit.client.catalog import CATALOG_ID
from ag_ui_kit.client.function_calls import PREFIX, ids_of_calls
from ag_ui_kit.client.items import ActivityItem, MessageItem, NoticeItem
from ag_ui_kit.client.scripted import (
    Step,
    ask_approval,
    call_frontend_tool,
    call_tool,
    fail,
    finish_tool,
    say,
    show_activity,
)
from ag_ui_kit.config import MAX_FUNCTION_CALLS, MAX_FUNCTION_RUNS

SHOP = "https://example.com/shop/v1"
OTHER = "https://example.com/other/v1"
STOCK = {"KB-1": 4, "KB-2": 0}


def stock(sku: str) -> int:
    """Say how many of an article are there."""
    return STOCK[sku]


def is_known(sku: str) -> bool:
    """Tell whether an article exists."""
    return sku in STOCK


@catalog_function(called_by="both")
def double(number: int) -> int:
    """Double a number."""
    return number * 2


@catalog_function(called_by="agent")
def secret_price(sku: str) -> float:
    """Return the price that only the agent sees."""
    return 12.5


def _options(*functions: Any, **more: Any) -> A2UI:
    listed = functions or (stock, is_known, double, secret_price)
    return A2UI(catalog=Catalog(functions=listed, id=SHOP), **more)


def _call(name: str, catalog: str | None = None, **arguments: Any) -> dict[str, Any]:
    call: dict[str, Any] = {"@call": name, "args": arguments}
    return call | ({"catalogId": catalog} if catalog else {})


def _surface(
    *components: dict[str, Any],
    data: Any = None,
    catalog: str | None = SHOP,
    name: str = "s",
) -> list[dict[str, Any]]:
    """Write the changes that make an interface of A2UI 1.0."""
    place = {"surfaceId": name}
    return [
        {
            "version": "1.0",
            "createSurface": place | ({"catalogId": catalog} if catalog else {}),
        },
        {"version": "1.0", "updateDataModel": place | {"value": data or {}}},
        {
            "version": "1.0",
            "updateComponents": place | {"components": list(components)},
        },
    ]


def _part(name: str, kind: str, **fields: Any) -> dict[str, Any]:
    return {"id": name, "component": kind, **fields}


def _card(*parts: dict[str, Any], **more: Any) -> list[dict[str, Any]]:
    names = [part["id"] for part in parts]
    return _surface(_part("root", "Card", widgets=names), *parts, **more)


def _show(*operations: dict[str, Any]) -> Step:
    return show_activity("a2ui-surface", {"a2ui_operations": list(operations)})


def _asks(call_id: str, name: str, **more: Any) -> dict[str, Any]:
    """Write a call of the agent."""
    arguments = more.pop("args", {})
    function = {"@call": name, "catalogId": more.pop("catalog", SHOP)}
    return {
        "version": "1.0",
        "callRendererFunction": {
            "functionCallId": call_id,
            "callFunction": function | {"args": arguments},
            **more,
        },
    }


def _hidden(run_input: RunAgentInput) -> list[dict[str, Any]]:
    """Read the messages of A2UI in the last message of the user."""
    message = [m for m in run_input.messages if isinstance(m, UserMessage)][-1]
    assert isinstance(message.content, str)
    if not message.content.startswith(PREFIX):
        return []
    found: list[dict[str, Any]] = json.loads(message.content.removeprefix(PREFIX))[
        "messages"
    ]
    return found


def _reply(**result: Any) -> Callable[[RunAgentInput], Step]:
    """Answer the first call of a function of the agent."""

    def run(run_input: RunAgentInput) -> Step:
        call = next(m for m in _hidden(run_input) if "callAgentFunction" in m)
        call_id = call["callAgentFunction"]["functionCallId"]
        body = {"functionCallId": call_id, **result}
        return _show({"version": "1.0", "agentFunctionResponse": body})

    return run


def _widgets(session: ChatSession, number: int = -1) -> list[Any]:
    item = [i for i in session.items if isinstance(i, ActivityItem)][number]
    return item.card.widgets if item.card else []


def _texts(session: ChatSession) -> list[str]:
    return [w.text for w in _widgets(session) if isinstance(w, Text)]


async def _press(session: ChatSession, **typed: str) -> None:
    """Press the button of the last card, with what stands in its boxes."""
    item = [i for i in session.items if isinstance(i, ActivityItem)][-1]
    assert item.card is not None
    button = next(w for w in item.card.widgets if isinstance(w, Button))
    boxes = {w.label: w for w in item.card.widgets if isinstance(w, Input)}
    values = {box.id: typed.get(label, box.value) for label, box in boxes.items()}
    await session.interact(
        Interaction(item_id=item.id, widget_id=button.id, value=None, values=values)
    )


def _bubbles(session: ChatSession) -> list[str]:
    return [
        i.text for i in session.items if isinstance(i, MessageItem) and i.role == "user"
    ]


# The functions themselves


def test_a_function_is_read_from_its_type_hints() -> None:
    class Order(BaseModel):
        id: int

    def many(
        sku: str, look: Literal["a", "b"] = "a", at: int | None = None
    ) -> list[Order]:
        """List orders."""
        return [Order(id=1)]

    made = CatalogFunction(many)
    assert (made.name, made.description, made.returns) == (
        "many",
        "List orders.",
        "array",
    )
    assert made.parameters["required"] == ["sku"]
    assert made.run({"sku": "x"}) == [{"id": 1}]
    assert made("x")[0].id == 1


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        ({"name": "two words"}, "no name of a function"),
        ({"called_by": "all"}, "Use card, agent or both"),
        ({"needs_click": True, "called_by": "both"}, "needs a click"),
    ],
)
def test_a_wrong_option_is_refused(options: dict[str, Any], reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        catalog_function(**options)(stock)


@pytest.mark.parametrize(
    ("functions", "catalog_id", "reason"),
    [
        ([stock], CATALOG_ID, "Set `id` of the catalog"),
        ([stock, stock], SHOP, "two functions"),
        ([CatalogFunction(stock, name="required")], SHOP, "A2UI has a function"),
    ],
)
def test_a_catalog_refuses_functions(
    functions: Any, catalog_id: str, reason: str
) -> None:
    with pytest.raises(ValueError, match=reason):
        Catalog(functions=functions, id=catalog_id)


def test_the_catalog_describes_its_functions() -> None:
    """The schema takes the call that an agent writes, and refuses another one."""
    catalog = Catalog(functions=[stock, double, secret_price], id=SHOP)
    written = catalog.as_json()
    schema = written["functions"]["stock"]
    assert schema["returnType"] == "number"
    assert schema["allowedCallers"] == "rendererOnly"
    assert written["functions"]["double"]["allowedCallers"] == "rendererOrAgent"
    assert written["functions"]["secret_price"]["allowedCallers"] == "agentOnly"
    # The parts of A2UI itself are in another file
    plain = schema["properties"]["args"]["properties"]["sku"]["anyOf"][0]
    schema["properties"]["args"]["properties"]["sku"] = plain
    jsonschema.validate(_call("stock", sku="KB-1"), schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(_call("stock", number=1), schema)
    text = catalog.as_text()
    assert "- stock(sku: text): number. Say how many of an article are there." in text
    assert "secret_price" not in text
    assert "Functions:" not in Catalog().as_text()


# A value, a check and a button


async def test_a_value_shows_what_a_function_returns() -> None:
    """Also inside a text, and in the components of A2UI itself."""
    template = "Left: ${stock(sku: /sku)}"
    card = _card(
        _part("a", "Text", text=_call("formatString", value=template)),
        data={"sku": "KB-1"},
    )
    basic = _surface(
        _part("root", "Text", text=_call("stock", SHOP, sku="KB-1"), variant="caption"),
        catalog=OTHER,
        name="t",
    )
    session = ChatSession(ScriptedAgent([_show(*card, *basic)]), a2ui=_options())
    await session.send("Go")
    assert _texts(session) == ["Left: 4", "4"]


@pytest.mark.parametrize(
    ("function", "arguments", "reason"),
    [
        (stock, {"sku": "none"}, "KeyError"),
        (stock, {"sku": [1]}, "valid string"),
        (secret_price, {"sku": "KB-1"}, "only the agent"),
        (CatalogFunction(stock, needs_click=True), {"sku": "KB-1"}, "presses a button"),
    ],
)
async def test_a_value_that_fails_is_empty_and_the_agent_hears_of_it(
    function: Any, arguments: dict[str, Any], reason: str
) -> None:
    """The rest of the card stays, and the error goes with the next message."""
    name = function.name if isinstance(function, CatalogFunction) else "stock"
    errors: list[Exception] = []
    card = _card(
        _part("a", "Text", text=_call(name, **arguments)),
        _part("b", "Text", text="Stays"),
    )
    agent = ScriptedAgent([_show(*card), say("Sorry")])
    session = ChatSession(agent, a2ui=_options(function), on_error=errors.append)
    await session.send("Go")
    assert _texts(session) == ["Stays"]
    assert len(agent.inputs) == 1
    assert len(errors) == (reason == "KeyError")
    await session.send("And?")
    first, second = agent.inputs[1].messages[-2:]
    assert "EXPRESSION_ERROR" in str(first.content)
    assert reason in str(first.content)
    assert second.content == "And?"
    assert _bubbles(session) == ["Go", "And?"]


async def test_the_tool_tells_of_a_failed_value_at_once() -> None:
    call = call_frontend_tool(
        "render_a2ui",
        {
            "surfaceId": "s",
            "components": [
                _part("root", "Card", widgets=["a", "b"]),
                _part("a", "Text", text=_call("stock", sku="none")),
                _part("b", "Text", text="Stays"),
            ],
        },
    )
    agent = ScriptedAgent([call, say("Done")])
    session = ChatSession(agent, a2ui=_options(tool=True))
    await session.send("Go")
    assert "KeyError" in str(agent.inputs[1].messages[-1].content)


def _checked(function: str, **more: Any) -> list[dict[str, Any]]:
    rule = {
        "condition": _call(function, sku={"@path": "/sku"}),
        "message": "No such article.",
    }
    return _card(
        _part(
            "sku",
            "Input",
            label="Article",
            value={"@path": "/sku"},
            **{"@checks": [rule]},
        ),
        _part("go", "Button", label="Send"),
        data={"sku": ""},
        **more,
    )


async def test_a_check_calls_a_function() -> None:
    """A function that raises an error lets nothing through either."""
    for function in ("is_known", "stock"):
        agent = ScriptedAgent([_show(*_checked(function)), say("Taken")])
        session = ChatSession(agent, a2ui=_options())
        await session.send("Go")
        await _press(session, Article="none")
        assert _texts(session) == ["No such article."]
        assert len(agent.inputs) == 1
        await _press(session, Article="KB-1")
        assert len(agent.inputs) == 2


async def test_the_text_of_a_function_explains_a_failed_check() -> None:
    def fits(sku: str) -> dict[str, Any]:
        return {"valid": False, "message": f"{sku} is sold out."}

    card = _checked("fits")
    del card[2]["updateComponents"]["components"][1]["@checks"][0]["message"]
    session = ChatSession(ScriptedAgent([_show(*card)]), a2ui=_options(fits))
    await session.send("Go")
    await _press(session, Article="KB-2")
    assert _texts(session) == ["KB-2 is sold out."]


def _pressed(name: str, *, kind: str = "Button", **arguments: Any) -> dict[str, Any]:
    action = {"functionCall": _call(name, **arguments)}
    return _part("go", kind, label="Order", action=action)


@pytest.mark.parametrize("is_async", [False, True])
async def test_a_button_runs_a_function(is_async: bool) -> None:
    """The agent is not asked, and the text of the function stands below the button."""
    seen: list[str] = []

    @catalog_function(needs_click=True)
    def reorder(sku: str) -> str:
        seen.append(sku)
        return f"Ordered {sku}"

    async def later(sku: str) -> str:
        await asyncio.sleep(0)
        return reorder(sku)  # type: ignore[no-any-return]

    function = CatalogFunction(later, name="reorder") if is_async else reorder
    card = _card(
        _part("sku", "Input", label="Article", value={"@path": "/sku"}),
        _pressed("reorder", sku={"@path": "/sku"}),
        data={"sku": "KB-1"},
    )
    agent = ScriptedAgent([_show(*card)])
    session = ChatSession(agent, a2ui=_options(function))
    await session.send("Go")
    assert seen == []
    await _press(session, Article="KB-2")
    assert seen == ["KB-2"]
    assert _texts(session) == ["Ordered KB-2"]
    assert len(agent.inputs) == 1
    assert session.status == "idle"


async def test_a_function_of_a_button_that_fails_says_so() -> None:
    errors: list[Exception] = []
    card = _card(_pressed("stock", sku="none"))
    agent = ScriptedAgent([_show(*card), say("Sorry")])
    session = ChatSession(agent, a2ui=_options(), on_error=errors.append)
    await session.send("Go")
    await _press(session)
    assert _texts(session) == ["Stock failed."]
    assert [type(error) for error in errors] == [KeyError]
    await session.send("And?")
    assert "EXECUTION_ERROR" in str(agent.inputs[1].messages[-2].content)


async def test_a_stopped_function_leaves_a_button_that_works() -> None:
    started = asyncio.Event()

    async def slow() -> str:
        started.set()
        await asyncio.sleep(60)
        return "done"

    session = ChatSession(
        ScriptedAgent([_show(*_card(_pressed("slow")))]), a2ui=_options(slow)
    )
    await session.send("Go")
    pressing = asyncio.create_task(_press(session))
    await started.wait()
    assert _texts(session) == [Labels().function_waiting]
    await session.stop()
    await asyncio.wait({pressing})
    assert _texts(session) == []
    assert session.status == "idle"


async def test_a_result_below_a_button_in_a_row_of_buttons() -> None:
    """The row takes no text, so it stands below the row."""
    parts = [
        _part("root", "Card", widgets=["row"]),
        _part("row", "Actions", items=["go"]),
        _pressed("word"),
    ]
    session = ChatSession(
        ScriptedAgent([_show(*_surface(*parts))]),
        a2ui=_options(CatalogFunction(lambda: "Done", name="word")),
    )
    await session.send("Go")
    item = next(i for i in session.items if isinstance(i, ActivityItem))
    assert item.card is not None
    (button,) = item.card.actions()
    await session.interact(
        Interaction(item_id=item.id, widget_id=button.id, value=None, values={})
    )
    assert [w.type for w in _widgets(session)] == ["actions", "text"]
    assert _texts(session) == ["Done"]


# Functions that the agent calls


def _answer_of(agent: ScriptedAgent, run: int = 1) -> dict[str, Any]:
    (message,) = _hidden(agent.inputs[run])
    answer: dict[str, Any] = message["rendererFunctionResponse"]
    return answer


async def test_the_agent_calls_a_function() -> None:
    """It gets the value in a run of its own, and the chat shows no message for it."""
    call = _asks("c1", "double", surfaceId="s", args={"number": {"@path": "/n"}})
    card = _card(_part("a", "Text", text="Card"), data={"n": 4})
    # A later change does not count for a call before it
    later = {
        "version": "1.0",
        "updateDataModel": {"surfaceId": "s", "path": "/n", "value": 50},
    }
    agent = ScriptedAgent([_show(*card, call, later), say("It is 8.")])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    assert _answer_of(agent) == {"functionCallId": "c1", "value": 8}
    assert _bubbles(session) == ["Go"]
    assert len(session.messages) == 4


async def test_a_call_in_the_result_of_a_tool() -> None:
    """It names an interface that an earlier activity drew."""
    call = _asks("c1", "double", surfaceId="s", args={"number": {"@path": "/n"}})
    free = _asks("c2", "double", args={"number": 1})
    card = _card(_part("a", "Text", text="Card"), data={"n": 4})
    agent = ScriptedAgent(
        [
            _show(*card),
            call_tool("ask", result={"a2ui_operations": [call, free]}),
            say("Done"),
        ]
    )
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    await session.send("Ask")
    answers = [m["rendererFunctionResponse"] for m in _hidden(agent.inputs[2])]
    assert [a["value"] for a in answers] == [8, 2]


def _nothing() -> None:
    """Return nothing."""


@pytest.mark.parametrize(
    ("call", "expected"),
    [
        (_asks("c", "nothing"), {"value": None}),
        (_asks("c", "stock", args={"sku": "KB-1"}), "INVALID_FUNCTION_CALL"),
        (_asks("c", "unknown"), "INVALID_FUNCTION_CALL"),
        (_asks("c", "double", catalog=OTHER), "INVALID_FUNCTION_CALL"),
        (_asks("c", "double", args={"number": "x"}), "INVALID_FUNCTION_CALL"),
        (_asks("c", "double", args={"much": 1}), "INVALID_FUNCTION_CALL"),
        (
            _asks("c", "double", surfaceId="none", args={"number": 1}),
            "INVALID_FUNCTION_CALL",
        ),
        (
            _asks("c", "double", args={"number": _call("stock", sku="KB-1")}),
            "INVALID_FUNCTION_CALL",
        ),
        (
            _asks("c", "double", args={"number": _call("formatString", value="1")}),
            "INVALID_FUNCTION_CALL",
        ),
        (
            _asks("c", "double", args={"number": _call("double", number=3)}),
            {"value": 12},
        ),
        (_asks("c", "double", args={"number": _call("@index")}), "EXECUTION_ERROR"),
        (_asks("c", "broken"), "EXECUTION_ERROR"),
        (_asks("c", "strange"), "EXECUTION_ERROR"),
    ],
)
async def test_every_call_is_answered(call: dict[str, Any], expected: Any) -> None:
    @catalog_function(called_by="agent")
    def broken() -> None:
        raise RuntimeError("no")

    @catalog_function(called_by="agent")
    async def strange() -> Any:
        return object()

    options = _options(
        stock,
        double,
        broken,
        strange,
        CatalogFunction(_nothing, name="nothing", called_by="agent"),
    )
    agent = ScriptedAgent([_show(call), say("Done")])
    session = ChatSession(agent, a2ui=options)
    await session.send("Go")
    answer = _answer_of(agent)
    assert answer.pop("functionCallId") == "c"
    if isinstance(expected, str):
        assert answer["error"]["code"] == expected
    else:
        assert answer == expected


async def test_a_malformed_call_gets_an_error() -> None:
    call = _asks("c1", "double")
    del call["callRendererFunction"]["callFunction"]["catalogId"]
    nameless = _asks("c2", "double")
    del nameless["callRendererFunction"]["functionCallId"]
    agent = ScriptedAgent([_show(call, nameless), say("Done")])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    # No function ran, so no run starts for it
    assert len(agent.inputs) == 1
    await session.send("And?")
    (message,) = json.loads(
        str(agent.inputs[1].messages[-2].content).removeprefix(PREFIX)
    )["messages"]
    assert message["error"]["code"] == "INVALID_FUNCTION_CALL"
    assert message["error"]["functionCallId"] == "c1"


async def test_a_call_that_comes_again_runs_once() -> None:
    """An agent sends the whole list with each change of an activity."""
    call = _asks("c1", "double", args={"number": 2})
    agent = ScriptedAgent([[_show(call), _show(call)], _show(call), say("Never")])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    assert len(agent.inputs) == 2
    assert _answer_of(agent)["value"] == 4


async def test_an_agent_that_calls_again_and_again_stops() -> None:
    """The last call still gets its answer, with the next message of the user."""

    def run(run_input: RunAgentInput) -> Step:
        return _show(_asks(run_input.run_id, "double", args={"number": 1}))

    agent = ScriptedAgent([run], repeat=True)
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    assert len(agent.inputs) == MAX_FUNCTION_RUNS + 1
    assert any(isinstance(i, NoticeItem) and "Stopped" in i.text for i in session.items)
    assert session.status == "idle"
    last = agent.inputs[-1].run_id
    assert last in str(session.messages[-1].content)


async def test_too_many_calls_at_once() -> None:
    calls = [
        _asks(f"c{n}", "double", args={"number": n})
        for n in range(MAX_FUNCTION_CALLS + 1)
    ]
    agent = ScriptedAgent([_show(*calls), say("Done")])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    answers = [m["rendererFunctionResponse"] for m in _hidden(agent.inputs[1])]
    assert len(answers) == len(calls)
    assert answers[-1]["error"]["message"] == "too many calls are open"


async def test_a_stopped_run_still_answers_the_call(tmp_path: Path) -> None:
    """Also when the program starts again before the next message."""
    started = asyncio.Event()

    @catalog_function(called_by="agent")
    async def slow() -> None:
        started.set()
        await asyncio.sleep(60)

    agent = ScriptedAgent([_show(_asks("c1", "slow")), say("Done")])
    store = ConversationStore(tmp_path / "chats.db")
    session = ChatSession(agent, a2ui=_options(slow), conversations=store)
    sending = asyncio.create_task(session.send("Go"))
    await started.wait()
    await session.stop()
    await asyncio.wait({sending})
    again = ChatSession(agent, a2ui=_options(slow), conversations=store)
    await again.open(session.thread_id)
    await again.send("And?")
    assert "EXECUTION_ERROR" in str(agent.inputs[1].messages[-2].content)
    assert "c1" in str(agent.inputs[1].messages[-2].content)
    assert _bubbles(again) == ["Go", "And?"]


async def test_a_call_waits_for_an_open_question() -> None:
    """The answer to the call would otherwise stand between a tool call and its result."""
    call = _asks("c1", "double", args={"number": 2})
    agent = ScriptedAgent(
        [[_show(call), ask_approval("pay")], finish_tool("paid"), say("Done")]
    )
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    assert session.status == "waiting"
    question = session.items[-1]
    await session.interact(
        Interaction(item_id=question.id, widget_id="approve", value=None, values={})
    )
    assert _answer_of(agent, 2)["value"] == 4


# Functions of the agent


async def test_a_button_calls_a_function_of_the_agent() -> None:
    """The button waits, and then shows the text of the answer."""
    card = _card(
        _part("sku", "Input", label="Article", value={"@path": "/sku"}),
        _pressed("reserve", sku={"@path": "/sku"}),
        data={"sku": ""},
    )
    seen: list[list[str]] = []

    def run(run_input: RunAgentInput) -> Step:
        seen.append(_texts(session))
        return _reply(value="Reserved")(run_input)

    agent = ScriptedAgent([_show(*card), run])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    await _press(session, Article="KB-1")
    (message,) = _hidden(agent.inputs[1])
    call = message["callAgentFunction"]
    assert call["surfaceId"] == "s"
    assert call["callFunction"] == {
        "@call": "reserve",
        "catalogId": SHOP,
        "args": {"sku": "KB-1"},
    }
    assert seen == [[Labels().function_waiting]]
    assert _texts(session) == ["Reserved"]
    assert _bubbles(session) == ["Go", "Order"]


@pytest.mark.parametrize(
    ("run", "words"),
    [
        (say("I do not know that."), Labels().function_unanswered),
        (_reply(error={"code": "X", "message": "Sold out"}), "Sold out"),
        (_reply(), "it has no value"),
        (fail("gone"), Labels().function_unanswered),
    ],
)
async def test_a_button_whose_function_has_no_answer(run: Any, words: str) -> None:
    """An answer without the function, an error, and a run that breaks."""
    agent = ScriptedAgent([_show(*_card(_pressed("reserve"))), run])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    await _press(session)
    assert _texts(session) == [words]
    assert session.status == "idle"


@pytest.mark.parametrize("breaks", [True, False])
async def test_the_answer_to_a_button_comes_with_a_second_try(breaks: bool) -> None:
    """After a broken run and after an answer that the user asks for again."""

    def first(run_input: RunAgentInput) -> list[Step]:
        if breaks:
            return [fail("gone")]
        return [_reply(value="One")(run_input), say("Done")]

    card = _show(*_card(_pressed("reserve")))
    agent = ScriptedAgent([card, first, _reply(value="Two")])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    await _press(session)
    await (session.retry() if breaks else session.regenerate())
    assert _texts(session) == ["Two"]


@pytest.mark.parametrize("name", ["c1", "1"])
async def test_a_call_with_the_same_id_after_a_second_try(name: str) -> None:
    """An agent with fixed ids still gets its answer, also when many texts hold the id."""
    call = _show(_asks(name, "double", args={"number": 2}))
    agent = ScriptedAgent([[call, say("Hm")], say("4"), call, say("4 again")])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    first = session.messages[0]
    await session.edit(first.id, "Go on")
    assert _answer_of(agent, 3)["value"] == 4


async def test_a_button_of_the_basic_components() -> None:
    parts = [
        _part("root", "Column", children=["go"]),
        _part(
            "go",
            "Button",
            child="words",
            action={"functionCall": _call("reserve")},
        ),
        _part("words", "Text", text="Reserve"),
    ]
    agent = ScriptedAgent([_show(*_surface(*parts, catalog=OTHER)), _reply(value=1)])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    await _press(session)
    (message,) = _hidden(agent.inputs[1])
    assert message["callAgentFunction"]["callFunction"]["catalogId"] == OTHER
    assert _texts(session) == []


async def test_a_call_without_a_catalog_is_not_sent() -> None:
    parts = [
        _part("root", "Button", label="Go", action={"functionCall": _call("reserve")})
    ]
    agent = ScriptedAgent([_show(*_surface(*parts, catalog=None)), say("Ok")])
    session = ChatSession(agent, a2ui=A2UI())
    await session.send("Go")
    assert not any(isinstance(w, Button) for w in _widgets(session))
    await session.send("And?")
    assert "CATALOG_ERROR" in str(agent.inputs[1].messages[-2].content)


async def test_a_password_for_the_agent_is_not_saved(tmp_path: Path) -> None:
    parts = [
        _part("root", "Column", children=["pin", "go"]),
        _part(
            "pin",
            "TextField",
            label="Pin",
            variant="obscured",
            value={"@path": "/pin"},
        ),
        _part(
            "go",
            "Button",
            label="Go",
            action={"functionCall": _call("unlock", pin={"@path": "/pin"})},
        ),
    ]
    agent = ScriptedAgent([_show(*_surface(*parts)), say("Ok")])
    file = tmp_path / "chats.db"
    session = ChatSession(
        agent, a2ui=A2UI(), conversations=ConversationStore(file), user="a"
    )
    await session.send("Go")
    item = next(i for i in session.items if isinstance(i, ActivityItem))
    assert item.card is not None
    pin, button = item.card.widgets
    await session.interact(
        Interaction(
            item_id=item.id,
            widget_id=button.id,  # type: ignore[union-attr]
            value=None,
            values={pin.id: "hunter2"},  # type: ignore[union-attr]
        )
    )
    (message,) = _hidden(agent.inputs[1])
    arguments = message["callAgentFunction"]["callFunction"]["args"]
    assert arguments == {"pin": "hunter2"}
    assert b"hunter2" not in b"".join(p.read_bytes() for p in tmp_path.iterdir())


async def test_a_value_asks_the_agent_only_when_that_is_allowed() -> None:
    card = _card(
        _part("a", "Text", text=_call("price", sku="KB-1")),
        _part("b", "Text", text="Stays"),
    )
    agent = ScriptedAgent([_show(*card), _reply(value="12 Euro"), say("More")])
    session = ChatSession(agent, a2ui=_options(agent_values=True))
    await session.send("Go")
    assert _texts(session) == ["12 Euro", "Stays"]
    assert len(agent.inputs) == 2
    agent = ScriptedAgent([_show(*card)])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    assert len(agent.inputs) == 1
    assert "price is not known" in _texts(session)[0]


async def test_an_answer_for_a_value_is_kept(tmp_path: Path) -> None:
    """A chat that is opened again does not ask a second time."""
    card = _card(_part("a", "Text", text=_call("price", sku="KB-1")))
    agent = ScriptedAgent([_show(*card), _reply(value="12 Euro"), say("Ok")])
    store = ConversationStore(tmp_path / "chats.db")
    options = _options(agent_values=True)
    session = ChatSession(agent, a2ui=options, conversations=store)
    await session.send("Go")
    again = ChatSession(agent, a2ui=options, conversations=store)
    await again.open(session.thread_id)
    assert _texts(again) == ["12 Euro"]
    await again.send("And?")
    assert len(agent.inputs) == 3


async def test_a_value_without_an_answer_is_asked_again_after_a_broken_run() -> None:
    card = _card(
        _part("a", "Text", text=_call("price")), _part("b", "Text", text="Stays")
    )
    agent = ScriptedAgent([_show(*card), fail("gone"), say("Hm"), _reply(value="12")])
    session = ChatSession(agent, a2ui=_options(agent_values=True))
    await session.send("Go")
    assert _texts(session) == ["Stays"]
    await session.retry()
    assert _texts(session) == ["12", "Stays"]


async def test_a_check_asks_the_agent_and_the_click_goes_on() -> None:
    """The user presses once, for a value that passes and for one that does not."""
    for value, runs in ((True, 3), (False, 2)):
        agent = ScriptedAgent(
            [_show(*_checked("is_free")), _reply(value=value), say("Taken")]
        )
        session = ChatSession(agent, a2ui=_options(agent_values=True))
        await session.send("Go")
        await _press(session, Article="KB-1")
        assert len(agent.inputs) == runs
        assert _texts(session) == ([] if value else ["No such article."])


# An interface that is drawn a second time


async def test_a_second_interface_of_the_same_name_is_an_error() -> None:
    """The first one stays, and a name can be used again once it is deleted."""
    first, second = (_card(_part("a", "Text", text=text)) for text in ("One", "Two"))
    agent = ScriptedAgent([_show(*first, second[0]), say("Ok")])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    assert _texts(session) == ["One"]
    await session.send("And?")
    assert "INTEGRITY_ERROR" in str(agent.inputs[1].messages[-2].content)

    delete = {"version": "1.0", "deleteSurface": {"surfaceId": "s"}}
    agent = ScriptedAgent([_show(*first, delete, *second), say("Ok")])
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    await session.send("And?")
    assert _texts(session) == ["Two"]
    assert len(agent.inputs[1].messages) == 2


async def test_an_agent_draws_an_interface_again_in_a_later_list() -> None:
    """Google ADK does so without `deleteSurface`, also in A2UI 1.0."""
    first, second = (_card(_part("a", "Text", text=text)) for text in ("One", "Two"))
    agent = ScriptedAgent(
        [
            [
                call_tool("a", result={"a2ui_operations": first}),
                call_tool("b", result={"a2ui_operations": second}),
            ],
            say("Ok"),
        ]
    )
    session = ChatSession(agent, a2ui=_options())
    await session.send("Go")
    assert _texts(session) == ["Two"]
    await session.send("And?")
    assert "INTEGRITY_ERROR" not in str(agent.inputs[1].messages)


async def test_two_users_share_no_answers() -> None:
    """The functions are shared, and what a card got from its agent is not."""
    options = _options(agent_values=True)
    card = _card(_part("a", "Text", text=_call("price")))
    sessions = [
        ChatSession(ScriptedAgent([_show(*card), _reply(value=v)]), a2ui=options)
        for v in ("1", "2")
    ]
    await asyncio.gather(*(session.send("Go") for session in sessions))
    assert [_texts(session) for session in sessions] == [["1"], ["2"]]


# What a function must not give away or break


async def test_a_password_in_an_error_reaches_neither_the_agent_nor_the_file(
    tmp_path: Path,
) -> None:
    """The application still gets the whole error."""

    @catalog_function(needs_click=True)
    def unlock(pin: str) -> str:
        raise ValueError(f"the pin {pin!r} is wrong")

    card = _surface(
        _part("root", "Column", children=["pin", "go"]),
        _part(
            "pin",
            "TextField",
            label="Pin",
            variant="obscured",
            value={"@path": "/pin"},
        ),
        _part(
            "go",
            "Button",
            label="Go",
            action={"functionCall": _call("unlock", SHOP, pin={"@path": "/pin"})},
        ),
        catalog=None,
    )
    errors: list[Exception] = []
    agent = ScriptedAgent([_show(*card), say("Ok")])
    session = ChatSession(
        agent,
        a2ui=_options(unlock),
        conversations=ConversationStore(tmp_path / "chats.db"),
        on_error=errors.append,
    )
    await session.send("Go")
    item = next(i for i in session.items if isinstance(i, ActivityItem))
    assert item.card is not None
    pin, button = item.card.widgets
    await session.interact(
        Interaction(
            item_id=item.id,
            widget_id=button.id,  # type: ignore[union-attr]
            value=None,
            values={pin.id: "hunter2"},  # type: ignore[union-attr]
        )
    )
    await session.send("And?")
    assert "hunter2" in str(errors[0])
    assert "ValueError" in str(agent.inputs[1].messages[-2].content)
    assert "hunter2" not in agent.inputs[1].model_dump_json()
    assert all(b"hunter2" not in f.read_bytes() for f in tmp_path.iterdir())


async def test_a_plain_function_that_returns_a_coroutine() -> None:
    """Only its result shows that it is async, and the chat goes on."""

    async def ask(sku: str) -> int:
        return 4

    def left(sku: str) -> Any:
        return ask(sku)

    card = _card(
        _part("a", "Text", text=_call("left", sku="KB-1")),
        _part("b", "Text", text="Stays"),
    )
    agent = ScriptedAgent([_show(*card), say("Sorry")])
    session = ChatSession(agent, a2ui=_options(left))
    await session.send("Go")
    assert _texts(session) == ["Stays"]
    await session.send("And?")
    assert "it is async" in str(agent.inputs[1].messages[-2].content)


async def test_a_button_that_was_refused_can_be_pressed_again(tmp_path: Path) -> None:
    """Another window worked on the conversation at that moment."""
    seen: list[str] = []

    @catalog_function(needs_click=True)
    def order() -> str:
        seen.append("x")
        return "Ordered"

    store = ConversationStore(tmp_path / "chats.db")
    agent = ScriptedAgent([_show(*_card(_pressed("order")))])
    session = ChatSession(agent, a2ui=_options(order), conversations=store)
    await session.send("Go")
    other = object()
    assert holds.hold(store, "", session.thread_id, other)
    with pytest.raises(ChatBusyError):
        await _press(session)
    holds.release(other)
    await _press(session)
    assert seen == ["x"]
    assert _texts(session) == ["Ordered"]


@pytest.mark.parametrize(
    ("wrong", "value"),
    [
        (lambda value: ValueError(f"{value} is too short"), "hunter2"),
        (lambda value: ValueError(f"{value!r} is too short"), "hunt\\er2"),
        (lambda value: ValueError(f"{value.strip()} is too short"), "hunter2 "),
        (lambda value: PydanticCustomError("short", "{v}", {"v": value}), "hunter2"),
    ],
    ids=["as it is", "as code", "without spaces", "an error of Pydantic"],
)
def test_an_error_does_not_repeat_a_value(wrong: Any, value: str) -> None:
    """The message of a validator can hold a password that the user wrote."""

    class Login(BaseModel):
        password: str

        @field_validator("password")
        @classmethod
        def _check(cls, value: str) -> str:
            raise wrong(value)

    def enter(login: Login) -> str:
        return "in"

    with pytest.raises(ValueError, match="the value is not valid") as caught:
        CatalogFunction(enter).run({"login": {"password": value}})
    assert "hunt" not in str(caught.value)


def test_an_error_does_not_repeat_a_tag_or_a_key() -> None:
    class Card(BaseModel):
        kind: Literal["card"]

    class Cash(BaseModel):
        kind: Literal["cash"]
        coins: dict[str, int] = {}

    def pay(by: Annotated[Card | Cash, Field(discriminator="kind")]) -> str:
        return "paid"

    def count(codes: dict[str, Cash]) -> str:
        return "counted"

    with pytest.raises(ValueError, match="pay: by: the value is not valid"):
        CatalogFunction(pay).run({"by": {"kind": "hunter2"}})
    words = r"count: codes\.\*\.coins\.\*: Input should be a valid integer"
    with pytest.raises(ValueError, match=words):
        CatalogFunction(count).run(
            {"codes": {"hunter2": {"kind": "cash", "coins": {"hunter2": "x"}}}}
        )


def test_a_default_with_the_keys_of_a_schema() -> None:
    def find(filters: dict[str, Any] = {"properties": None}) -> str:  # noqa: B006
        return "found"

    assert CatalogFunction(find).run({}) == "found"


def test_an_error_of_pydantic_keeps_its_words() -> None:
    def book(seats: Annotated[int, Field(le=9)]) -> str:
        return "done"

    with pytest.raises(ValueError, match="seats: Input should be less than or equal"):
        CatalogFunction(book).run({"seats": 12})


@pytest.mark.parametrize("call", ["c1", 'c"1', "c\\", 'c\\"', "a b", "é", '"'])
def test_the_id_of_a_call_is_found_in_any_depth(call: str) -> None:
    text = json.dumps({"functionCallId": call})
    for _ in range(5):
        assert ids_of_calls(text) == {call}
        text = json.dumps({"content": text})


def test_a_long_row_of_backslashes_is_read_at_once() -> None:
    text = ('"functionCallId":"' + "\\" * 20_000 + "x") * 10
    start = time.perf_counter()
    assert ids_of_calls(text) == set()
    # It took 10 seconds when each backslash began a new search
    assert time.perf_counter() - start < 2
