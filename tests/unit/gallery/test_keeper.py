"""The background work of the gallery, with real programs on this computer."""

import asyncio
import contextlib
import json
import os
import shutil
import sys
import threading
import zipfile
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import httpx
import pytest
from gallery_apps import MakeApp, make_wheel

from ag_ui_kit.gallery import keeper as module
from ag_ui_kit.gallery import processes
from ag_ui_kit.gallery.archive import pack
from ag_ui_kit.gallery.keeper import Keeper
from ag_ui_kit.gallery.library import App, Library
from ag_ui_kit.gallery.spec import AppError

MakeKeeper = Callable[..., Keeper]


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "_LOOK_SECONDS", 0.05)
    monkeypatch.setattr(module, "_LOAD_AGAIN_SECONDS", 0.05)


@pytest.fixture
async def make_keeper(
    tmp_path: Path, variables: dict[str, str]
) -> AsyncIterator[MakeKeeper]:
    """Return a function that opens a gallery. Each one is closed at the end."""
    made: list[Keeper] = []

    def make(*, examples: Path | None = None, idle_seconds: float = 60) -> Keeper:
        library = Library(tmp_path / "data", examples)
        keeper = Keeper(library, variables, idle_seconds=idle_seconds)
        made.append(keeper)
        keeper.open()
        return keeper

    yield make
    for keeper in made:
        await keeper.close()


def zip_of(folder: Path) -> Path:
    file = folder.parent / f"{folder.name}.zip"
    with file.open("wb") as target:
        pack(folder, target)
    return file


async def until(app: App, *status: str) -> None:
    """Wait until an app has a status, and fail when it has failed instead."""
    for _ in range(1200):
        if app.status in status:
            return
        assert app.status != "failed", (app.reason, app.lines)
        await asyncio.sleep(0.05)
    raise AssertionError(f"{app.name} is {app.status}: {app.reason}")


async def ask(keeper: Keeper, name: str, path: str) -> str:
    async with httpx.AsyncClient(trust_env=False) as client:
        answer = await client.get(f"http://127.0.0.1:{keeper.port_of(name)}{path}")
    return answer.text


async def start(keeper: Keeper, name: str) -> App:
    app = keeper.start(name)
    await until(app, "running")
    return app


async def test_installs_starts_and_deletes_an_upload(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    keeper = make_keeper()
    changes: list[str] = []
    keeper.on_change(lambda: changes.append("change"))
    more = (
        "env:\n  llm_model: anthropic:claude-sonnet-5-6\n  llm_api_key: key-of-the-app\n"
        "  a_new_name: 007\n"
    )
    folder = make_app(more=more)

    app = await keeper.add(zip_of(folder))
    assert (app.name, app.status, keeper.port_of("my-app")) == (
        "my-app",
        "installing",
        None,
    )
    await until(app, "ready")
    await start(keeper, "my-app")

    assert await ask(keeper, "my-app", "/") == "the page"
    assert await ask(keeper, "my-app", "/agent") == "the agent"
    found = json.loads(await ask(keeper, "my-app", "/variables"))
    assert found["LLM_MODEL"] == "anthropic:claude-sonnet-5-6"
    assert found["ANTHROPIC_API_KEY"] == found["LLM_API_KEY"] == "key-of-the-app"
    assert found["A_NEW_NAME"] == "007"
    # The key of the gallery reaches no program
    assert "key-of-anthropic" not in found.values()
    assert "AG_UI_KIT_PASSWORD" not in found
    assert Path(found["NICEGUI_STORAGE_PATH"]) == tmp_path / "data/state/my-app"
    port = keeper.port_of("my-app")

    await keeper.delete("my-app")

    assert keeper.apps == {}
    assert list((tmp_path / "data/apps").iterdir()) == []
    with pytest.raises(OSError):
        await asyncio.open_connection("127.0.0.1", port)
    assert changes


async def test_two_uploads_of_one_title_need_different_versions_of_a_package(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    keeper = make_keeper()
    apps = []
    for version in ("1.0", "2.0"):
        folder = make_app(folder=tmp_path / f"source-{version}")
        web = (folder / "web.py").read_text().replace('"the page"', "tiny.VERSION")
        (folder / "web.py").write_text(f"import tiny\n{web}")
        (folder / "requirements.txt").write_text(f"tiny=={version}\n")
        make_wheel(folder / "wheels", "tiny", version)
        apps.append(await keeper.add(zip_of(folder)))
    assert [app.name for app in apps] == ["my-app", "my-app-2"]
    # The newest one first
    assert list(keeper.apps) == ["my-app-2", "my-app"]
    for app in apps:
        await until(app, "ready")
        await start(keeper, app.name)

    answers = [await ask(keeper, app.name, "/") for app in apps]

    assert answers == ["1.0", "2.0"]


async def test_says_which_package_cannot_be_installed(
    make_keeper: MakeKeeper, make_app: MakeApp
) -> None:
    keeper = make_keeper()
    folder = make_app()
    (folder / "requirements.txt").write_text("no-such-package==1.0\n")
    (folder / "wheels").mkdir()
    (folder / "wheels" / "note").write_text("")

    app = await keeper.add(zip_of(folder))
    for _ in range(600):
        if app.status == "failed":
            break
        await asyncio.sleep(0.05)

    assert app.reason == "The packages in requirements.txt cannot be installed."
    assert "no-such-package" in "\n".join(app.lines)


async def test_apps_are_there_after_a_restart_of_the_gallery(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    first = make_keeper()
    app = await first.add(zip_of(make_app()))
    await until(app, "ready")
    await first.close()
    (tmp_path / "data/apps/.new-rest").mkdir()

    second = make_keeper()

    assert second.apps["my-app"].status == "ready"
    assert not (tmp_path / "data/apps/.new-rest").exists()
    await second.close()
    # The packages are those of another version of Python
    note = tmp_path / "data/apps/my-app/app.json"
    note.write_text(note.read_text().replace(f"{sys.version_info.major}.", "2."))
    third = make_keeper()
    assert third.apps["my-app"].status == "installing"
    await until(third.apps["my-app"], "ready")
    await start(third, "my-app")


async def test_starts_an_app_again_that_has_ended_but_not_for_ever(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    make_app("Shop", folder=tmp_path / "examples/shop")
    keeper = make_keeper(examples=tmp_path / "examples")
    app = await start(keeper, "shop")
    for count in range(module.MAX_RESTARTS + 1):
        port = keeper.port_of("shop")
        with contextlib.suppress(httpx.HTTPError):
            await ask(keeper, "shop", "/end")
        for _ in range(600):
            if keeper.port_of("shop") not in (port, None) or app.status == "failed":
                break
            await asyncio.sleep(0.05)
        is_last = count == module.MAX_RESTARTS
        assert app.status == ("failed" if is_last else "running")

    assert app.reason == "The app has ended 4 times. The last exit code is 3."
    assert app.lines[-1] == "the app ends now"
    # A user can try again
    await start(keeper, "shop")


async def test_an_app_that_does_not_start_shows_its_log_without_a_key(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    text = 'import os\nraise SystemExit("no database at " + os.environ["SHOP_DB"])'
    folder = tmp_path / "examples/shop"
    more = "env: {shop_db: postgresql://shop:very-secret@db/shop}\n"
    make_app("Shop", folder=folder, more=more, web_py=text)
    keeper = make_keeper(examples=tmp_path / "examples")

    app = keeper.start("shop")
    while app.status == "starting":
        await asyncio.sleep(0.05)

    assert (app.status, app.reason) == ("failed", "A program ended with 1.")
    assert app.lines == ["no database at postgresql://shop:***@db/shop"]


async def test_a_log_line_cannot_steer_a_terminal(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    text = (
        "raise SystemExit("
        "'\\x1b[31mred\\x1b[0m \\x1b]0;title\\x07and\\tplain\\x07 \\u00e9\\r')"
    )
    make_app("Shop", folder=tmp_path / "examples/shop", web_py=text)
    keeper = make_keeper(examples=tmp_path / "examples")

    app = keeper.start("shop")
    while app.status == "starting":
        await asyncio.sleep(0.05)

    assert app.lines == ["red and\tplain é"]


async def test_a_full_disk_is_a_message(
    make_keeper: MakeKeeper, make_app: MakeApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    keeper = make_keeper()

    def refuse(self: Path, target: Path) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "rename", refuse)

    with pytest.raises(AppError, match="cannot be stored: No space left on device"):
        await keeper.add(zip_of(make_app()))


async def test_stops_an_app_that_nobody_uses(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    make_app("Shop", folder=tmp_path / "examples/shop")
    keeper = make_keeper(examples=tmp_path / "examples", idle_seconds=0.3)
    app = await start(keeper, "shop")

    with keeper.used("shop"):
        await asyncio.sleep(0.8)
        assert app.status == "running"
    run = keeper._runs["shop"]
    assert run.relay is not None
    # A run of the agent, whose page is closed
    _, writer = await asyncio.open_connection("127.0.0.1", run.relay.port)
    await asyncio.sleep(0.8)
    assert app.status == "running"
    writer.close()
    for _ in range(100):
        if app.status == "ready":
            break
        await asyncio.sleep(0.05)

    assert (app.status, keeper.port_of("shop")) == ("ready", None)
    await start(keeper, "shop")


async def test_loads_the_data_of_an_example_once_its_service_answers(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    text = (
        "import pathlib, sys\n"
        "if not pathlib.Path('service').exists():\n"
        "    sys.exit('PostgreSQL does not answer. Start it: odctl up desflow-lite')\n"
    )
    folder = tmp_path / "examples/shop"
    make_app("Shop", folder=folder, more="data: load.py\n", load_py=text)
    keeper = make_keeper(examples=tmp_path / "examples")
    app = keeper.apps["shop"]
    for _ in range(200):
        if app.reason.startswith("PostgreSQL"):
            break
        await asyncio.sleep(0.05)
    assert app.reason == ("PostgreSQL does not answer. Start it: odctl up desflow-lite")
    # A user who opens it waits too
    assert keeper.start("shop").status == "starting"

    (folder / "service").touch()

    await until(app, "ready")
    await start(keeper, "shop")


async def test_the_data_program_of_an_upload_does_not_run(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    keeper = make_keeper()
    text = "import pathlib\npathlib.Path('loaded').touch()"
    app = await keeper.add(zip_of(make_app(more="data: load.py\n", load_py=text)))
    await until(app, "ready")
    await start(keeper, "my-app")

    assert not (app.folder / "loaded").exists()


async def test_says_where_to_write_the_key_that_is_missing(
    make_keeper: MakeKeeper, make_app: MakeApp, variables: dict[str, str]
) -> None:
    # A key of the gallery itself does not count
    variables["OPENAI_API_KEY"] = "key-of-openai"
    keeper = make_keeper()
    app = await keeper.add(zip_of(make_app(more="env: {llm_model: openai:gpt-5}\n")))
    await until(app, "ready")
    text = (
        "openai:gpt-5 needs a key. Write it in app.yaml under env, as llm_api_key, and "
        "upload the app again."
    )

    # Before anybody opens it too
    assert keeper.hint(app) == text
    while keeper._works:
        await asyncio.sleep(0.01)
    app = keeper.start("my-app")

    assert (app.status, app.reason) == ("failed", text)


async def test_an_upload_of_the_release_before_says_what_to_change(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    """A folder as 0.6.0 left it, with the fields that `env` has taken the place of."""
    place = tmp_path / "data/apps/shop"
    old = "model: ollama:qwen3.5:4b\nvariables: [SHOP_DB]\n"
    make_app("Shop", folder=place / "code", more=old)
    (place / "app.json").write_text(
        '{"uploaded": "2026-12-30T10:00:00+00:00", "python": "3.14"}'
    )

    keeper = make_keeper()

    app = keeper.start("shop")
    assert app.status == "failed"
    assert "model: write it under env, as llm_model: " in app.reason
    assert "variables: write each variable under env" in app.reason
    assert app.reason.endswith("upload the app again, and delete this one.")
    await keeper.delete("shop")
    assert not place.exists()


async def test_a_connected_agent_is_one_file_and_goes_with_its_conversations(
    make_keeper: MakeKeeper, tmp_path: Path
) -> None:
    keeper = make_keeper()
    folder = tmp_path / "orders"
    folder.mkdir()
    (folder / "app.yaml").write_text(
        "title: Order Assistant\nagent: http://127.0.0.1:1/\n"
        "headers: {Authorization: Bearer my-token}\n"
        "gallery: {password: password-of-the-gallery}\n"
    )

    app = await keeper.add(zip_of(folder))

    # Nothing is installed
    assert (app.status, app.is_example, app.can_be_deleted) == ("ready", False, True)
    await start(keeper, app.name)
    assert "Order Assistant" in await ask(keeper, app.name, "/")
    place = tmp_path / "data/apps/order-assistant"
    assert (place / "code/conversations.db").is_file()
    assert not (place / "env").exists()
    # The list is the same after a restart of the gallery
    again = Library(tmp_path / "data").read()["order-assistant"]
    assert (again.status, again.is_served) == ("ready", True)

    await keeper.delete(app.name)

    assert not place.exists()


async def test_takes_the_login_out_of_a_zip_file_that_a_user_has_made(
    make_app: MakeApp, tmp_path: Path
) -> None:
    file = tmp_path / "own.zip"
    with zipfile.ZipFile(file, "w") as made:
        for one in make_app(more="gallery: {password: my-secret}\n").iterdir():
            made.write(one, one.name)

    app = Library(tmp_path / "data").add(file, set())

    assert "my-secret" not in (app.folder / "app.yaml").read_text()
    assert app.spec.title == "My App"


async def test_an_agent_elsewhere_gets_the_chat_of_serve(
    tmp_path: Path, variables: dict[str, str]
) -> None:
    variables |= {
        "AG_UI_KIT_TITLE": "Shop Assistant",
        "AG_UI_KIT_CONVERSATIONS": str(tmp_path / "conversations.db"),
        "AG_UI_KIT_USER": "ana",
    }
    keeper = Keeper(
        Library(tmp_path / "data"),
        variables,
        agent="http://127.0.0.1:1/",
        has_login=True,
    )
    keeper.open()
    try:
        app = await start(keeper, "shop-assistant")
        address = f"http://127.0.0.1:{keeper.port_of(app.name)}/"
        async with httpx.AsyncClient(trust_env=False) as client:
            stranger = await client.get(address)
            user = await client.get(address, headers={"X-Forwarded-User": "ana"})

        assert not app.is_example
        assert stranger.status_code == 401
        assert user.status_code == 200
        assert "Shop Assistant" in user.text
        with pytest.raises(AppError, match="as long as AG_UI_KIT_AGENT names it"):
            await keeper.delete(app.name)
    finally:
        await keeper.close()


async def test_an_example_cannot_be_deleted(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    make_app("Shop", folder=tmp_path / "examples/shop")
    keeper = make_keeper(examples=tmp_path / "examples")

    with pytest.raises(AppError, match="Shop is an example"):
        await keeper.delete("shop")
    with pytest.raises(AppError, match="there is no app other"):
        await keeper.delete("other")
    app = await keeper.add(zip_of(make_app("Shop")))
    assert app.name == "shop-2"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no process groups")
async def test_ends_what_an_app_has_started(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    folder = make_app("Shop", folder=tmp_path / "examples/shop")
    child = (
        "import subprocess, sys, pathlib\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(99)'])\n"
        "pathlib.Path('child').write_text(str(child.pid))\n"
    )
    (folder / "agent.py").write_text(child + (folder / "agent.py").read_text())
    keeper = make_keeper(examples=tmp_path / "examples")
    await start(keeper, "shop")
    number = int((folder / "child").read_text())

    await keeper.close()

    for _ in range(100):
        try:
            os.kill(number, 0)
        except ProcessLookupError:
            return
        await asyncio.sleep(0.05)
    raise AssertionError("the child still runs")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no process groups")
async def test_ends_what_a_crashed_program_has_started(
    make_keeper: MakeKeeper,
    make_app: MakeApp,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(module, "MAX_RESTARTS", 0)
    folder = make_app("Shop", folder=tmp_path / "examples/shop")
    child = (
        "import subprocess, sys, pathlib\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(99)'])\n"
        "pathlib.Path('child').write_text(str(child.pid))\n"
    )
    (folder / "web.py").write_text(child + (folder / "web.py").read_text())
    keeper = make_keeper(examples=tmp_path / "examples")
    app = await start(keeper, "shop")
    number = int((folder / "child").read_text())

    with contextlib.suppress(httpx.HTTPError):
        await ask(keeper, "shop", "/end")

    for _ in range(200):
        try:
            os.kill(number, 0)
        except ProcessLookupError:
            break
        await asyncio.sleep(0.05)
    else:
        raise AssertionError("the child still runs")
    await asyncio.sleep(0.1)
    assert app.status == "failed"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no SIGTERM to ignore")
async def test_a_gallery_that_closes_during_a_stop_leaves_no_program(
    make_keeper: MakeKeeper,
    make_app: MakeApp,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(processes, "STOP_SECONDS", 0.5)
    folder = make_app("Shop", folder=tmp_path / "examples/shop")
    deaf = "import signal\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
    (folder / "web.py").write_text(deaf + (folder / "web.py").read_text())
    keeper = make_keeper(examples=tmp_path / "examples", idle_seconds=0.2)
    app = await start(keeper, "shop")
    programs = keeper._runs["shop"].programs
    await until(app, "ready")

    await keeper.close()

    assert not any(program.is_running for program in programs)


async def test_an_app_cannot_start_while_it_is_deleted(
    make_keeper: MakeKeeper, make_app: MakeApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    keeper = make_keeper()
    app = await keeper.add(zip_of(make_app()))
    await until(app, "ready")
    while keeper._works:
        await asyncio.sleep(0.01)
    may_go_on, delete = threading.Event(), keeper._library.delete

    def slowly(app: App) -> None:
        may_go_on.wait(10)
        delete(app)

    monkeypatch.setattr(keeper._library, "delete", slowly)
    work = asyncio.create_task(keeper.delete("my-app"))
    await asyncio.sleep(0.05)

    keeper.start("my-app")
    with pytest.raises(AppError, match="being deleted already"):
        await keeper.delete("my-app")
    may_go_on.set()
    await work

    assert (keeper.apps, keeper._runs, keeper._works) == ({}, {}, {})


async def test_a_delete_that_fails_says_why_and_can_be_tried_again(
    make_keeper: MakeKeeper, make_app: MakeApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    keeper = make_keeper()
    app = await keeper.add(zip_of(make_app()))
    await until(app, "ready")
    await start(keeper, "my-app")

    def refuse(app: App) -> None:
        raise AppError("a file is open")

    with monkeypatch.context() as patch:
        patch.setattr(keeper._library, "delete", refuse)
        with pytest.raises(AppError, match="a file is open"):
            await keeper.delete("my-app")

    assert (app.status, app.reason) == ("failed", "a file is open")
    await keeper.delete("my-app")
    assert keeper.apps == {}


async def test_opening_an_app_without_its_packages_installs_them_again(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    keeper = make_keeper()
    folder = make_app()
    (folder / "requirements.txt").write_text("tiny==1.0\n")
    (folder / "wheels").mkdir()
    (folder / "wheels" / "note").write_text("")
    app = await keeper.add(zip_of(folder))
    while keeper._works:
        await asyncio.sleep(0.05)
    assert app.status == "failed"
    # What was missing is there now, as after a failure of the network
    make_wheel(app.folder / "wheels", "tiny", "1.0")

    assert keeper.start("my-app").status == "installing"

    await until(app, "ready")
    await start(keeper, "my-app")


async def test_two_uploads_at_once_get_two_names(
    make_app: MakeApp, tmp_path: Path
) -> None:
    library, file = Library(tmp_path / "data"), zip_of(make_app())

    works = [asyncio.to_thread(library.add, file, set()) for _ in range(6)]
    names = {app.name for app in await asyncio.gather(*works)}

    assert names == {"my-app", *(f"my-app-{number}" for number in range(2, 7))}


async def test_an_upload_makes_place_for_a_new_example_of_its_name(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    first = make_keeper()
    await until(await first.add(zip_of(make_app("Shop"))), "ready")
    await first.close()
    make_app("Shop", folder=tmp_path / "examples/shop")

    second = make_keeper(examples=tmp_path / "examples")

    found = {name: app.is_example for name, app in second.apps.items()}
    assert found == {"shop": True, "shop-2": False}
    await until(second.apps["shop-2"], "ready")
    await start(second, "shop-2")


async def test_an_app_with_an_agent_elsewhere_outlives_a_run(
    make_keeper: MakeKeeper, make_app: MakeApp, tmp_path: Path
) -> None:
    more = "agent: http://127.0.0.1:1/\n"
    make_app("Far", folder=tmp_path / "examples/far", more=more)
    make_app("Near", folder=tmp_path / "examples/near")
    keeper = make_keeper(examples=tmp_path / "examples", idle_seconds=0.3)

    assert keeper._idle_limit(keeper.apps["far"]) == 3600
    assert keeper._idle_limit(keeper.apps["near"]) == 0.3


async def test_says_what_to_do_for_ollama(
    make_app: MakeApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    models = {"data": [{"id": "qwen3.5:4b"}, {"id": "mistral:latest"}]}
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=models))
    )
    wanted = {"one": "qwen3.5:4b", "two": "mistral", "three": "llama4"}

    notice, notes = await module._notes_on(client, "http://gpu/v1", None, wanted)

    assert notice == ""
    assert notes == {"three": "Ollama does not have this model yet: ollama pull llama4"}

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    client = httpx.AsyncClient(transport=httpx.MockTransport(refuse))
    notice, notes = await module._notes_on(
        client, "http://a:b@gpu/v1", None, {"one": "x"}
    )
    assert "Ollama does not answer at http://gpu/v1" in notice
    assert "OLLAMA_HOST=0.0.0.0" in notice
    assert notes == {"one": "Ollama does not answer at http://gpu/v1"}
    notice, _ = await module._notes_on(client, "http://gpu:abc/v1", None, {"one": "x"})
    assert "at http://gpu:abc/v1." in notice


async def test_asks_each_ollama_that_an_app_names(
    make_keeper: MakeKeeper,
    make_app: MakeApp,
    tmp_path: Path,
    variables: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    variables["LLM_BASE_URL"] = "http://own/v1"
    asked: list[tuple[str, str | None, list[str]]] = []

    async def note(
        client: object, address: str, key: str | None, wanted: dict[str, str]
    ) -> tuple[str, dict[str, str]]:
        asked.append((address, key, list(wanted)))
        return f"{address} is off", dict.fromkeys(wanted, "off")

    monkeypatch.setattr(module, "_notes_on", note)
    for name, more in (
        ("one", "llm_model: ollama:x"),
        (
            "two",
            "llm_model: ollama:x, llm_base_url: http://gpu/v1, llm_api_key: key-of-gpu",
        ),
        ("three", "llm_model: openai:x, llm_api_key: k"),
    ):
        folder = tmp_path / "examples" / name
        make_app(name.title(), folder=folder, more=f"env: {{{more}}}\n")

    keeper = make_keeper(examples=tmp_path / "examples")
    for _ in range(100):
        if keeper.notes:
            break
        await asyncio.sleep(0.01)

    assert sorted(asked, key=str) == [
        ("http://gpu/v1", "key-of-gpu", ["two"]),
        ("http://own/v1", None, ["one"]),
    ]
    assert keeper.notes == {"one": "off", "two": "off"}
    # The line above the list is for the Ollama of the gallery only
    assert keeper.notice == "http://own/v1 is off"


def test_a_delete_waits_for_a_file_that_is_still_in_use(
    tmp_path: Path, make_app: MakeApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    library = Library(tmp_path / "data")
    app = library.add(zip_of(make_app()), set())
    remove, tries = shutil.rmtree, []

    def in_use(folder: Path) -> None:
        tries.append(folder)
        if len(tries) < 3:
            raise PermissionError(13, "in use", str(folder))
        remove(folder)

    monkeypatch.setattr("ag_ui_kit.gallery.library.shutil.rmtree", in_use)
    library.delete(app)

    assert len(tries) == 3
    assert not app.folder.exists()


def test_a_delete_says_which_file_stays_in_use(
    tmp_path: Path, make_app: MakeApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    library = Library(tmp_path / "data")
    app = library.add(zip_of(make_app()), set())

    def in_use(folder: Path) -> None:
        raise PermissionError(13, "in use", "a.txt")

    monkeypatch.setattr("ag_ui_kit.gallery.library._IN_USE_SECONDS", 0.2)
    monkeypatch.setattr("ag_ui_kit.gallery.library.shutil.rmtree", in_use)
    with pytest.raises(AppError, match="a.txt cannot be removed: in use"):
        library.delete(app)
