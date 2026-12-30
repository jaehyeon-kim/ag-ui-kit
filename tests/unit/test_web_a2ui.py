"""Tests of the interfaces that an agent draws with A2UI, on a page."""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

import pytest
from ag_ui.core import UserMessage
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation
from nicegui.testing.user_interaction import UserInteraction

from ag_ui_kit import A2UI, Catalog, ChatSession, ScriptedAgent, web
from ag_ui_kit.client.scripted import Step, say, show_activity
from ag_ui_kit.web.theme import chart_theme

HOSTILE = "<img src=x onerror=alert(1)> {{ 1 + 1 }}"


@asynccontextmanager
async def _open(*components: dict[str, Any]) -> AsyncIterator[tuple[User, ChatSession]]:
    """Open a page with an interface in a simulated browser."""
    chats: list[ChatSession] = []
    agent = ScriptedAgent([_show(*components), say("Thank you.")])
    async with user_simulation(
        lambda: chats.append(web.chat(agent, a2ui=A2UI()))
    ) as user:
        await user.open("/")
        await chats[0].send("Show it")
        yield user, chats[0]


def _show(*components: dict[str, Any]) -> Step:
    name = {"surfaceId": "s"}
    changes: list[dict[str, Any]] = [
        {"createSurface": name},
        {"updateComponents": name | {"components": list(components)}},
        {"updateDataModel": name | {"value": {"size": ["m"], "extras": []}}},
    ]
    operations = [{"version": "v0.9", **change} for change in changes]
    return show_activity("a2ui-surface", {"a2ui_operations": operations})


def _all(user: User, kind: type[Any]) -> list[Any]:
    with user:
        return list(ElementFilter(kind=kind))


async def _until(check: Callable[[], bool]) -> None:
    """Wait until the page has what a test looks for."""
    for _ in range(300):
        if check():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("the page did not change")


async def test_a_form_is_filled_and_sent() -> None:
    """The check boxes, the choice and the texts reach the agent as they were picked."""
    options = [{"label": "Milk", "value": "milk"}, {"label": "Sugar", "value": "sugar"}]
    context = {key: {"path": f"/{key}"} for key in ("name", "agree", "extras")}
    async with _open(
        {
            "id": "root",
            "component": "Column",
            "children": ["name", "agree", "extras", "send"],
        },
        {
            "id": "name",
            "component": "TextField",
            "label": "Name",
            "value": {"path": "/name"},
            "checks": [
                {
                    "condition": {
                        "call": "required",
                        "args": {"value": {"path": "/name"}},
                    },
                    "message": "Write your name.",
                }
            ],
        },
        {
            "id": "agree",
            "component": "CheckBox",
            "label": "I agree",
            "value": {"path": "/agree"},
        },
        {
            "id": "extras",
            "component": "ChoicePicker",
            "variant": "multipleSelection",
            "label": "Extras",
            "options": options,
            "value": {"path": "/extras"},
        },
        {
            "id": "send",
            "component": "Button",
            "label": "Order",
            "action": {"event": {"name": "order", "context": context}},
        },
    ) as (user, session):
        user.find("Order").click()
        await _until(lambda: len(_all(user, ui.checkbox)) == 3)
        await user.should_see("Write your name.")
        assert len([m for m in session.messages if isinstance(m, UserMessage)]) == 1

        # The composer is a text area, which is also an input
        (name,) = (box for box in _all(user, ui.input) if type(box) is ui.input)
        UserInteraction(user, {name}, None).type("Ada")
        for box in _all(user, ui.checkbox)[:2]:
            UserInteraction(user, {box}, None).click()
        user.find("Order").click()
        await _until(lambda: session.status == "idle" and len(session.messages) >= 3)
        sent = [m for m in session.messages if isinstance(m, UserMessage)][-1]
        assert isinstance(sent.content, str)
        action = json.loads(sent.content.partition("\n")[2])
        assert action["context"] == {
            "name": "Ada",
            "agree": True,
            "extras": ["milk"],
        }
        await user.should_see("Thank you.")


async def test_a_card_calls_python_functions() -> None:
    """A value and a button show the text of a function as it is written."""
    shop = "https://example.com/shop/v1"

    def stock(sku: str) -> str:
        return f"{sku} {HOSTILE}"

    def reorder() -> str:
        return f"Ordered {HOSTILE}"

    card = show_activity(
        "a2ui-surface",
        {
            "a2ui_operations": [
                {
                    "version": "1.0",
                    "createSurface": {"surfaceId": "s", "catalogId": shop},
                },
                {
                    "version": "1.0",
                    "updateComponents": {
                        "surfaceId": "s",
                        "components": [
                            {"id": "root", "component": "Card", "widgets": ["a", "b"]},
                            {
                                "id": "a",
                                "component": "Text",
                                "text": {"@call": "stock", "args": {"sku": "KB-1"}},
                            },
                            {
                                "id": "b",
                                "component": "Button",
                                "label": "Reorder",
                                "action": {"functionCall": {"@call": "reorder"}},
                            },
                        ],
                    },
                },
            ]
        },
    )
    options = A2UI(catalog=Catalog(functions=[stock, reorder], id=shop))
    chats: list[ChatSession] = []
    async with user_simulation(
        lambda: chats.append(web.chat(ScriptedAgent([card]), a2ui=options))
    ) as user:
        await user.open("/")
        await chats[0].send("Show it")
        await user.should_see(f"KB-1 {HOSTILE}")
        user.find("Reorder").click()
        await user.should_see(f"Ordered {HOSTILE}")
        words = [label.text for label in _all(user, ui.label)]
        assert f"Ordered {HOSTILE}" in words


async def test_a_chart_has_a_name_for_a_screen_reader() -> None:
    """The title names it when the agent gives no other words."""
    rows = [{"label": HOSTILE, "value": 3}, {"label": "Q2", "value": 4}]
    async with _open(
        {"id": "root", "component": "BarChart", "title": HOSTILE, "data": rows}
    ) as (user, _):
        (chart,) = _all(user, ui.echart)
        assert chart.props["role"] == "img"
        assert HOSTILE in chart.props["aria-label"]
        # The tooltip is drawn as text on the picture, and never as HTML
        assert chart.options["tooltip"]["renderMode"] == "richText"


@pytest.mark.parametrize("kind", ["BarChart", "PieChart"])
async def test_names_that_are_numbers_are_no_values(kind: str) -> None:
    """Years as a series of their own would make the sales look flat."""
    rows = [{"label": 2025, "value": 3}, {"label": 2026, "value": 4}]
    async with _open({"id": "root", "component": kind, "data": rows}) as (user, _):
        (chart,) = _all(user, ui.echart)
        (series,) = chart.options["series"]
        values = [v["value"] if isinstance(v, dict) else v for v in series["data"]]
        assert values == [3, 4]
        assert "2025" in str(chart.options)


async def test_a_chart_stays_visible_below_the_pointer() -> None:
    """ECharts cannot lighten a CSS variable, and drew such a bar without a colour."""
    theme = chart_theme()
    for kind in ("bar", "line", "pie"):
        assert theme[kind]["emphasis"] == {"disabled": True}


def test_the_names_in_a_sankey_diagram_follow_the_dark_mode() -> None:
    """ECharts drew them dark with a white line around, on a dark page too."""
    label = chart_theme()["sankey"]["label"]
    assert label["color"] == "var(--agk-text)"
    assert label["textBorderWidth"] == 0


async def test_a_pie_names_its_parts_in_a_legend() -> None:
    """A name beside the ring was cut at the width of a phone."""
    rows = [{"label": "Europe", "value": 3}, {"label": "Asia", "value": 4}]
    async with _open({"id": "root", "component": "PieChart", "data": rows}) as (
        user,
        _,
    ):
        (chart,) = _all(user, ui.echart)
        assert "legend" in chart.options
        assert chart.options["series"][0]["label"] == {"show": False}


async def test_a_hostile_text_is_never_html() -> None:
    """No element of the page takes a text of the agent as HTML."""
    async with _open(
        {"id": "root", "component": "Column", "children": ["a", "b", "c", "d"]},
        {"id": "a", "component": "Text", "text": HOSTILE, "variant": "h1"},
        {"id": "b", "component": "Text", "text": HOSTILE, "variant": "caption"},
        {"id": "c", "component": "CheckBox", "label": HOSTILE},
        {"id": "d", "component": HOSTILE, "title": HOSTILE, HOSTILE: HOSTILE},
    ) as (user, _):
        for element in _all(user, ui.html):
            assert "onerror" not in element.content
        for label in _all(user, ui.label):
            assert "innerHTML" not in label.props
