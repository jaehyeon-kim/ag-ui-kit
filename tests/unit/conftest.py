"""What all unit tests share."""

from dataclasses import fields
from datetime import datetime
from typing import Any, Literal, get_args, get_origin, get_type_hints

import pytest
from nicegui.testing import User

from ag_ui_kit.client import items, session
from ag_ui_kit.models import Card


@pytest.fixture(autouse=True)
def _patient_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    """Look for an element for 10 seconds, because 0.3 are too few on a busy computer."""
    monkeypatch.setitem(User.should_see.__kwdefaults__, "retries", 100)


@pytest.fixture(autouse=True)
def _sound_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check each change that a session tells, also when nobody listens."""
    tell_all = session.tell_all

    async def check(listeners: Any, change: str, *what: Any) -> None:
        match change:
            case "item_added" | "item_changed" | "item_removed":
                (item,) = what
                _check_item(item)
            case "text_added":
                item, delta = what
                _check_item(item)
                assert isinstance(delta, str) and item.text.endswith(delta)
            case "status_changed":
                status, suggestions = what
                assert status in get_args(session.Status), status
                assert all(isinstance(text, str) for text in suggestions)
            case _:
                pytest.fail(f"a listener has no method {change}")
        await tell_all(listeners, change, *what)

    monkeypatch.setattr(session, "tell_all", check)


def _check_item(item: Any) -> None:
    """Check that the fields of an item hold what their types say."""
    assert isinstance(item, items.Item), item
    assert item.id and item.id != "None"
    assert item.card is None or isinstance(item.card, Card), item
    hints = get_type_hints(type(item))
    for one in fields(item):
        value, hint = getattr(item, one.name), hints[one.name]
        if get_origin(hint) is Literal:
            assert value in get_args(hint), (one.name, value)
        elif hint in (str, bool):
            assert isinstance(value, hint), (one.name, value)
    if isinstance(item, items.MessageItem):
        assert item.role in ("user", "assistant"), item.role
        assert item.time is None or isinstance(item.time, datetime)
        assert item.time is None or item.time.tzinfo is not None
        assert all(isinstance(file, items.Attachment) for file in item.attachments)
