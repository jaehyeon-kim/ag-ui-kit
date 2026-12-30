"""Settings of the docs tests: they call no real model and no real database."""

from typing import Any

import psycopg
import pytest
from pydantic_ai import models

models.ALLOW_MODEL_REQUESTS = False


@pytest.fixture(autouse=True)
def _no_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail a test that reaches PostgreSQL, also where one happens to run."""

    def connect(*_: Any, **__: Any) -> None:
        raise RuntimeError("A docs test reached for a real PostgreSQL.")

    monkeypatch.setattr(psycopg, "connect", connect)
