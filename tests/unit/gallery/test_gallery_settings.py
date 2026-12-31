"""`gallery.yaml`, and the order in which the settings of the gallery count."""

from pathlib import Path
from typing import Any

import pytest
from nicegui import app as page_server
from typer.testing import CliRunner

from ag_ui_kit.cli import app as command
from ag_ui_kit.gallery import keeper, page
from ag_ui_kit.gallery.settings import GallerySettings, read_settings
from ag_ui_kit.gallery.spec import AppError


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    """Note with what the command starts the gallery, and start nothing."""
    found: dict[str, Any] = {}

    class NoKeeper:
        def __init__(self, library: object, variables: object, **options: Any) -> None:
            found.update(options)

    def note(kind: object, **options: Any) -> None:
        found["passwords"] = options.get("passwords")

    monkeypatch.setattr(keeper, "Keeper", NoKeeper)
    monkeypatch.setattr(page, "add_pages", lambda keeper, title: None)
    monkeypatch.setattr(page, "serve", lambda **options: found.update(options))
    monkeypatch.setattr(page_server, "add_middleware", note)
    for name in ("CONFIG", "TITLE", "IDLE", "DATA", "EXAMPLES"):
        monkeypatch.delenv(f"AG_UI_KIT_GALLERY_{name}", raising=False)
    for name in ("PASSWORD", "USER", "USERS", "USER_HEADER", "AGENT", "HOST"):
        monkeypatch.delenv(f"AG_UI_KIT_{name}", raising=False)
    monkeypatch.chdir(tmp_path)
    return found


def run(*words: str) -> Any:
    return CliRunner().invoke(command, ["gallery", *words])


def test_the_file_sets_the_title_the_time_and_the_users(
    started: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = tmp_path / "gallery.yaml"
    file.write_text("title: Our Apps\nidle_minutes: 5\nusers: {ana: 0123, bob: no}\n")

    made = run("--config", str(file), "--host", "0.0.0.0")

    assert made.exit_code == 0, made.output
    assert (started["title"], started["idle_seconds"]) == ("Our Apps", 300)
    assert started["has_login"]
    assert started["passwords"] == {"ana": "0123", "bob": "no"}
    assert "Login: needed, for 2 user(s)." in made.output
    assert "0123" not in made.output

    # An option comes before the file, and so does a variable
    monkeypatch.setenv("AG_UI_KIT_GALLERY_CONFIG", str(file))
    monkeypatch.setenv("AG_UI_KIT_GALLERY_TITLE", "From a Variable")
    monkeypatch.setenv("AG_UI_KIT_PASSWORD", "of-the-variable")
    # The value of an option counts also when it is the default
    made = run("--idle", "15")
    assert made.exit_code == 0, made.output
    assert (started["title"], started["idle_seconds"]) == ("From a Variable", 900)
    assert started["passwords"] == {"user": "of-the-variable"}


def test_a_proxy_that_logs_in_comes_before_the_users_of_the_file(
    started: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "gallery.yaml").write_text("users: {ana: abc}\n")
    monkeypatch.setenv("FORWARDED_ALLOW_IPS", "127.0.0.1")

    made = run("--config", "gallery.yaml", "--user-header", "X-Forwarded-User")

    assert made.exit_code == 0, made.output
    assert started["passwords"] is None


def test_without_a_file_the_defaults_count(started: dict[str, Any]) -> None:
    assert run().exit_code == 0
    assert (started["title"], started["idle_seconds"]) == ("Gallery", 900)
    assert not started["has_login"]
    missing = run("--config", "gallery.yaml")
    assert (missing.exit_code, "cannot be read" in missing.output) == (2, True)


@pytest.mark.parametrize("text", ["", "# title: A\n", "users:\n"])
def test_an_empty_file_changes_nothing(tmp_path: Path, text: str) -> None:
    (tmp_path / "gallery.yaml").write_text(text)

    assert read_settings(tmp_path / "gallery.yaml") == GallerySettings()


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("titel: A\n", "titel: there is no such field. Use title, idle_minutes, users"),
        ("idle_minutes: 0\n", "idle_minutes: Input should be greater than or equal"),
        ("users: {ana: }\n", "users.ana: has no password"),
        ("users: {ana: ''}\n", "users: ana has no password"),
        ("users: {'a:b': top-secret}\n", "users: 'a:b' is not a name"),
        ("users:\n  ana: top-secret\n  bob: [\n", "is not YAML. Look at line"),
        ("users: [top-secret]\n", "users: Input should be a valid dictionary"),
        ("top-secret\n", "Input should be a valid dictionary"),
    ],
)
def test_names_what_is_wrong_without_a_password(
    tmp_path: Path, text: str, message: str
) -> None:
    (tmp_path / "gallery.yaml").write_text(text)
    with pytest.raises(AppError) as error:
        read_settings(tmp_path / "gallery.yaml")

    assert message in str(error.value)
    assert "top-secret" not in str(error.value)
