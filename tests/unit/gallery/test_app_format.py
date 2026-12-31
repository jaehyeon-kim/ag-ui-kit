"""`app.yaml`, the name of a folder, the zip file and the variables of an app."""

import io
import os
import stat
import zipfile
from pathlib import Path

import pytest
from gallery_apps import MakeApp

from ag_ui_kit.gallery import archive
from ag_ui_kit.gallery.archive import pack, unpack
from ag_ui_kit.gallery.spec import AppError, AppSpec, folder_name, read_app
from ag_ui_kit.gallery.variables import (
    Censor,
    key_of,
    missing_key,
    ollama_address,
    variables_of,
    variables_of_chat,
    without_login,
)


class TestAppYaml:
    def test_reads_every_field(self, make_app: MakeApp) -> None:
        more = (
            "description: Answers questions\nicon: 📦\nmodel: ollama:qwen3.5:4b\n"
            "agent: http://127.0.0.1:9000/\ndata: load.py\nvariables: [SHOP_DB]\n"
        )
        spec = read_app(make_app(more=more, load_py="", agent_py=""))

        assert (spec.title, spec.icon, spec.model) == (
            "My App",
            "📦",
            "ollama:qwen3.5:4b",
        )
        assert spec.is_agent_elsewhere
        assert (spec.web, spec.data, spec.variables) == (
            "web.py",
            "load.py",
            ("SHOP_DB",),
        )

    @pytest.mark.parametrize(
        ("more", "message"),
        [
            ("modle: openai:gpt-5\n", "modle: there is no such field. Use title"),
            ("web: ../web.py\n", "web: '../web.py' is not in the folder of the app"),
            ("web: C:\\web.py\n", "is not in the folder of the app"),
            ("web: /web.py\n", "is not in the folder of the app"),
            ("agent: ftp://host/\n", "agent: 'ftp://host/' is not a Python file"),
            ("web: chat.py\n", "web names chat.py, and there is no such file"),
            ("icon: icon.txt\n", "icon: use a picture that ends in"),
            ("icon: icon.svg\n", "icon names icon.svg, and there is no such file"),
            ("variables: [A-B]\n", "variables: 'A-B' is not the name of a variable"),
            (
                "variables: [AG_UI_KIT_PASSWORD]\n",
                "AG_UI_KIT_PASSWORD belongs to the gallery",
            ),
            ("description: [\n", "app.yaml is not YAML"),
        ],
    )
    def test_names_the_field_that_is_wrong(
        self, make_app: MakeApp, more: str, message: str
    ) -> None:
        with pytest.raises(AppError) as error:
            read_app(make_app(more=more))

        assert message in str(error.value)

    def test_names_what_is_missing(self, make_app: MakeApp, tmp_path: Path) -> None:
        folder = make_app()
        (folder / "requirements.txt").unlink()
        with pytest.raises(AppError, match=r"there is no requirements\.txt"):
            read_app(folder)
        (folder / "app.yaml").write_text("model: ollama:x\n")
        with pytest.raises(AppError, match="title: is missing"):
            read_app(folder)
        (folder / "app.yaml").write_text("My App\n")
        with pytest.raises(AppError, match="holds no fields"):
            read_app(folder)
        with pytest.raises(AppError, match=r"there is no app\.yaml"):
            read_app(tmp_path)


@pytest.mark.parametrize(
    ("title", "taken", "name"),
    [
        ("My App", (), "my-app"),
        ("  My   App!  ", (), "my-app"),
        ("../../etc/passwd", (), "etc-passwd"),
        ("Crème Brûlée", (), "creme-brulee"),
        ("Straße", (), "strasse"),
        ("나의 앱", (), "app"),
        ("나의 앱", ("app",), "app-2"),
        ("My App", ("my-app", "my-app-2"), "my-app-3"),
        ("Support Desk", ("support-desk",), "support-desk-2"),
        ("NUL", (), "app-nul"),
        ("a" * 49 + " b", (), "a" * 49),
        ("a" * 200, (), "a" * 50),
    ],
)
def test_a_title_becomes_a_folder_name(
    title: str, taken: tuple[str, ...], name: str
) -> None:
    assert folder_name(title, taken) == name


def test_a_date_that_no_calendar_has_is_a_message(make_app: MakeApp) -> None:
    with pytest.raises(AppError, match=r"app\.yaml is not YAML"):
        read_app(make_app("2026-02-30"))


class TestArchive:
    def zip_of(self, tmp_path: Path, files: dict[str, str]) -> Path:
        file = tmp_path / "app.zip"
        with zipfile.ZipFile(file, "w") as made:
            for name, text in files.items():
                made.writestr(name, text)
        return file

    def test_packs_and_unpacks_without_what_does_not_belong_to_it(
        self, make_app: MakeApp, tmp_path: Path
    ) -> None:
        folder = make_app()
        (folder / ".env").write_text("KEY=secret")
        (folder / "__pycache__").mkdir()
        (folder / "__pycache__" / "web.pyc").write_text("")
        (folder / "photos").mkdir()
        (folder / "photos" / "one.png").write_bytes(b"\x89PNG")
        with (tmp_path / "app.zip").open("wb") as target:
            pack(folder, target)

        unpack(tmp_path / "app.zip", tmp_path / "code")

        found = {
            file.relative_to(tmp_path / "code").as_posix()
            for file in (tmp_path / "code").rglob("*")
            if file.is_file()
        }
        assert found == {
            "agent.py",
            "app.yaml",
            "photos/one.png",
            "requirements.txt",
            "web.py",
        }

    def test_finds_the_app_in_a_folder_of_the_zip_file(self, tmp_path: Path) -> None:
        files = {"my-app/app.yaml": "title: A", "__MACOSX/my-app/._app.yaml": ""}

        unpack(self.zip_of(tmp_path, files), tmp_path / "code")

        assert [file.name for file in (tmp_path / "code").iterdir()] == ["app.yaml"]

    @pytest.mark.parametrize("name", ["../web.py", "/web.py", "a/../../web.py"])
    def test_writes_nothing_outside(self, tmp_path: Path, name: str) -> None:
        file = self.zip_of(tmp_path, {"app.yaml": "title: A", name: "bad"})

        with pytest.raises(AppError, match="lies outside of its folder"):
            unpack(file, tmp_path / "code")

        assert [one.name for one in tmp_path.iterdir()] == ["app.zip"]

    def test_refuses_a_link(self, tmp_path: Path) -> None:
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(tmp_path / "app.zip", "w") as made:
            made.writestr(link, "/etc/passwd")

        with pytest.raises(AppError, match="is a link"):
            unpack(tmp_path / "app.zip", tmp_path / "code")

    def test_refuses_what_is_too_large(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        file = self.zip_of(tmp_path, {"app.yaml": "title: A", "big": "0" * 3000})
        for name, limit in (("MAX_UNPACKED", 2000), ("MAX_FILES", 1), ("MAX_ZIP", 10)):
            with monkeypatch.context() as patch:
                patch.setattr(archive, name, limit)
                with pytest.raises(AppError, match="larger than|more than"):
                    unpack(file, tmp_path / "code")
        assert not (tmp_path / "code").exists()

    def test_refuses_what_is_no_app(self, tmp_path: Path) -> None:
        with pytest.raises(AppError, match=r"there is no app\.yaml"):
            unpack(self.zip_of(tmp_path, {"readme": ""}), tmp_path / "code")
        (tmp_path / "text.zip").write_text("no zip file")
        with pytest.raises(AppError, match="not a zip file"):
            unpack(tmp_path / "text.zip", tmp_path / "code")

    def test_refuses_a_damaged_file(self, tmp_path: Path) -> None:
        file = tmp_path / "app.zip"
        with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as made:
            made.writestr("app.yaml", "title: A" * 500)
        damaged = bytearray(file.read_bytes())
        start = 30 + len("app.yaml")
        damaged[start : start + 10] = b"\xff" * 10
        file.write_bytes(damaged)

        with pytest.raises(AppError, match="not a zip file that can be read"):
            unpack(file, tmp_path / "code")

    def test_packs_a_file_that_is_older_than_the_format(
        self, make_app: MakeApp
    ) -> None:
        folder, made = make_app(), io.BytesIO()
        os.utime(folder / "web.py", (0, 0))

        pack(folder, made)

        assert "web.py" in zipfile.ZipFile(made).namelist()

    def test_a_zip_file_is_the_same_each_time(self, make_app: MakeApp) -> None:
        folder, first, second = make_app(), io.BytesIO(), io.BytesIO()
        pack(folder, first)
        pack(folder, second)

        assert first.getvalue() == second.getvalue()


class TestVariables:
    @pytest.mark.parametrize(
        ("model", "key"),
        [
            ("ollama:qwen3.5:4b", None),
            (None, None),
            ("qwen", None),
            ("anthropic:claude-sonnet-5-6", "ANTHROPIC_API_KEY"),
            ("openai:gpt-5", "OPENAI_API_KEY"),
            ("openai-responses:gpt-5", "OPENAI_API_KEY"),
            ("google:gemini-3-pro", "GOOGLE_API_KEY"),
            ("groq:llama", "GROQ_API_KEY"),
            ("cohere:command-r", "CO_API_KEY"),
            ("gateway/anthropic:claude", "PYDANTIC_AI_GATEWAY_API_KEY"),
            ("my-cloud:one", "MY_CLOUD_API_KEY"),
        ],
    )
    def test_the_provider_decides_the_key(
        self, model: str | None, key: str | None
    ) -> None:
        assert key_of(model) == key

    def test_an_app_gets_the_key_of_its_own_provider_only(
        self, variables: dict[str, str]
    ) -> None:
        given = variables | {"OPENAI_API_KEY": "key-of-openai", "LLM_MODEL": "other"}
        spec = AppSpec(title="A", model="anthropic:claude-sonnet-5-6")

        found = variables_of(spec, given)

        assert found["LLM_MODEL"] == "anthropic:claude-sonnet-5-6"
        assert found["ANTHROPIC_API_KEY"] == "key-of-anthropic"
        assert found["AG_UI_KIT_GALLERY"] == "true"
        assert not {
            "OPENAI_API_KEY",
            "AG_UI_KIT_PASSWORD",
            "SHOP_DB",
            "OLLAMA_BASE_URL",
        } & set(found)

    def test_an_app_gets_the_variables_that_it_names(
        self, variables: dict[str, str]
    ) -> None:
        spec = AppSpec(title="A", variables=("SHOP_DB", "NOT_SET"))

        found = variables_of(spec, variables)

        assert found["SHOP_DB"] == variables["SHOP_DB"]
        assert "NOT_SET" not in found
        assert "LLM_MODEL" not in found

    def test_ollama_needs_an_address_and_no_key(self) -> None:
        spec = AppSpec(title="A", model="ollama:qwen3.5:4b")
        given = {"OLLAMA_BASE_URL": "http://host.docker.internal:11434/v1"}

        assert missing_key(spec, {}) is None
        assert variables_of(spec, given)["OLLAMA_BASE_URL"] == given["OLLAMA_BASE_URL"]
        assert (
            ollama_address(given | {"LLM_BASE_URL": "http://gpu/v1"}) == "http://gpu/v1"
        )
        assert ollama_address({}) == "http://127.0.0.1:11434/v1"

    def test_only_a_known_provider_has_to_have_a_key(self) -> None:
        claude = AppSpec(title="A", model="anthropic:claude-sonnet-5-6")
        other = AppSpec(title="A", model="my-cloud:one")

        assert missing_key(claude, {}) == "ANTHROPIC_API_KEY"
        assert missing_key(claude, {"ANTHROPIC_API_KEY": ""}) == "ANTHROPIC_API_KEY"
        assert missing_key(claude, {"ANTHROPIC_API_KEY": "k"}) is None
        assert missing_key(other, {}) is None

    def test_the_chat_of_an_agent_gets_its_settings_and_no_password(self) -> None:
        given = {
            "PATH": "/bin",
            "AG_UI_KIT_COLORS": "primary=#0f766e",
            "AG_UI_KIT_GALLERY_IDLE": "15",
            "AG_UI_KIT_PASSWORD": "password-of-the-gallery",
            "OPENAI_API_KEY": "key-of-openai",
        }
        found = variables_of_chat("http://agent/", given, has_login=False)
        assert found == {
            "PATH": "/bin",
            "PYTHONUNBUFFERED": "1",
            "PYTHONUTF8": "1",
            "AG_UI_KIT_COLORS": "primary=#0f766e",
            "AG_UI_KIT_AGENT": "http://agent/",
            "AG_UI_KIT_HOST": "127.0.0.1",
            "AG_UI_KIT_ALLOW_NO_LOGIN": "true",
        }

    def test_a_log_holds_no_key_and_no_password(
        self, variables: dict[str, str]
    ) -> None:
        censor = Censor(variables)

        line = censor.clean(
            "key-of-anthropic failed at postgresql://shop:very-secret@db/shop: "
            "password very-secret, and http://a:b@c"
        )

        assert (
            line == "*** failed at postgresql://shop:***@db/shop: "
            "password ***, and http://a:***@c"
        )

    def test_a_log_holds_no_line_of_a_key_and_no_decoded_password(self) -> None:
        censor = Censor(
            {
                "SHOP_DB": "postgresql://shop:p%40ssw0rd@db/shop",
                "CLOUD_CREDENTIALS": '{\n  "private": "abcdefghi"\n}',
            }
        )

        assert censor.clean("the password p@ssw0rd") == "the password ***"
        assert censor.clean('  "private": "abcdefghi"') == "  ***"
        assert without_login("http://bob:hunter22@gpu/v1") == "http://gpu/v1"
