"""What all unit tests share."""

import pytest
from nicegui.testing import User


@pytest.fixture(autouse=True)
def _patient_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    """Look for an element for 10 seconds, because 0.3 are too few on a busy computer."""
    monkeypatch.setitem(User.should_see.__kwdefaults__, "retries", 100)
