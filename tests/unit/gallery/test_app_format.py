"""`app.yaml`, the name of a folder, the zip file and the variables of an app."""

import io
import os
import stat
import zipfile
from pathlib import Path

import pytest
import yaml
from gallery_apps import MakeApp

from ag_ui_kit.gallery import archive
from ag_ui_kit.gallery.archive import pack, unpack, without_gallery
from ag_ui_kit.gallery.spec import SPEC, AppError, AppSpec, folder_name, read_app
from ag_ui_kit.gallery.variables import (
    Censor,
    key_of,
    needs_key,
    ollama_address,
    variables_of,
    variables_of_chat,
    variables_of_made_chat,
    without_login,
)


class TestAppYaml:
    def test_reads_every_field(self, make_app: MakeApp) -> None:
        more = (
            "description: Answers questions\nicon: 📦\n"
            "agent: http://127.0.0.1:9000/\nweb: chat.py\ndata: load.py\n"
            "env:\n  llm_model: ollama:qwen3.5:4b\n"
            "gallery: {url: 'http://127.0.0.1:8091', user: ana, password: 0123}\n"
        )
        spec = read_app(make_app(more=more, load_py="", chat_py=""))

        assert (spec.title, spec.icon, spec.model) == (
            "My App",
            "📦",
            "ollama:qwen3.5:4b",
        )
        assert spec.is_agent_elsewhere
        assert (spec.web, spec.data) == ("chat.py", "load.py")
        assert spec.gallery is not None and spec.gallery.password is not None
        assert (spec.gallery.url, spec.gallery.user) == ("http://127.0.0.1:8091", "ana")
        # YAML itself makes the number 83 of it
        assert spec.gallery.password.get_secret_value() == "0123"
        assert "0123" not in repr(spec)

    @pytest.mark.parametrize(
        ("more", "message"),
        [
            ("titel: A\n", "titel: there is no such field. Use title"),
            ("model: openai:gpt-5\n", "model: write it under env, as llm_model: "),
            (
                "variables: [SHOP_DB]\n",
                "variables: write each variable under env, with",
            ),
            ("web: ../web.py\n", "web: '../web.py' is not in the folder of the app"),
            ("web: C:\\web.py\n", "is not in the folder of the app"),
            ("web: /web.py\n", "is not in the folder of the app"),
            ("agent: ftp://host/\n", "agent: 'ftp://host/' is not a Python file"),
            ("web: chat.py\n", "web names chat.py, and there is no such file"),
            ("icon: icon.txt\n", "icon: use a picture that ends in"),
            ("icon: icon.svg\n", "icon names icon.svg, and there is no such file"),
            ("env: {A-B: x}\n", "env: 'A-B' is not the name of a variable"),
            ("env: {llm_api_key:abc: x}\n", "Write a space after the colon"),
            ("env: {agent_port: 1}\n", "env: the gallery sets AGENT_PORT itself"),
            ("env: {path: /bin}\n", "env: the gallery sets PATH itself"),
            ("env: {ag_ui_kit_title: A}\n", "the gallery sets AG_UI_KIT_TITLE itself"),
            ("env: {shop_db: a, SHOP_DB: }\n", "env: shop_db is there a second time"),
            ("env: {shop_db: [a, b]}\n", "env: shop_db is a list or a section"),
            ("env: [a]\n", "env: write each entry as name: value"),
            ('env: {shop_db: "a\\0b"}\n', "a character that no variable can hold"),
            (
                "env:\n  llm_model: <provider>:<model>\n",
                "llm_model is a placeholder. Write a provider and a model, such as "
                + "anthropic:claude-sonnet-5-6",
            ),
            ("env: {llm_base_url: !!bool true}\n", "llm_base_url is not an address"),
            ("env: {llm_base_url: gpu/v1}\n", "llm_base_url is not an address"),
            ("logo: logo.svg\n", "logo is for an agent that already runs"),
            ("headers: {A: b}\n", "headers is for an agent that already runs"),
            ("gallery: {url: gallery}\n", "gallery.url: write an address with http://"),
            ("gallery: {url: 'http://a:b@c'}\n", "gallery.url: write the login in the"),
            ("gallery: {pasword: a}\n", "no such field. Use url, user, password"),
        ],
    )
    def test_names_the_field_that_is_wrong(
        self, make_app: MakeApp, more: str, message: str
    ) -> None:
        with pytest.raises(AppError) as error:
            read_app(make_app(more=more))

        assert message in str(error.value)

    @pytest.mark.parametrize(
        "more",
        [
            "env:\n  llm_api_key: top-secret\n  broken: [\n",
            "env:\n  llm_api_key: [top-secret]\n",
            "env:\n  llm_api_key:top-secret\n",
            "env: {llm_api_key:top-secret: }\n",
            "env: {llm_base_url: top-secret}\n",
            "env: top-secret\n",
            "gallery: {password: [top-secret]}\n",
            "gallery: top-secret\n",
            'agent: http://a/\nweb:\nheaders: {Authorization: "top-secret\\n\\n"}\n',
        ],
    )
    def test_no_message_holds_a_key(self, make_app: MakeApp, more: str) -> None:
        folder = make_app(more=more)
        with pytest.raises(AppError) as error:
            read_app(folder)

        assert "top-secret" not in str(error.value)

    def test_env_takes_any_name_and_each_kind_of_value(self, make_app: MakeApp) -> None:
        more = (
            "env:\n  shop_db: postgresql://a:b@c/d\n  Page_Size: 050\n  rate: 1.50\n"
            "  debug: true\n  answer: no\n  day: 2026-02-30\n  empty:\n  none: ''\n"
        )
        spec = read_app(make_app(more=more))

        found = {name: value.get_secret_value() for name, value in spec.env.items()}
        assert found == {
            "SHOP_DB": "postgresql://a:b@c/d",
            "PAGE_SIZE": "050",
            "RATE": "1.50",
            "DEBUG": "true",
            "ANSWER": "no",
            "DAY": "2026-02-30",
        }

    def test_an_agent_that_runs_needs_one_file(self, tmp_path: Path) -> None:
        (tmp_path / "logo.svg").write_text("<svg/>")
        text = (
            "title: Orders\nagent: http://127.0.0.1:9000/\nlogo: logo.svg\n"
            "colors: {primary: '#0f766e'}\ndark_colors: {primary: '#5eead4'}\n"
            "headers: {Authorization: Bearer my-token}\n"
        )
        (tmp_path / SPEC).write_text(text)

        spec = read_app(tmp_path)

        assert not spec.has_own_chat
        # YAML keeps the spaces inside quotes
        (tmp_path / SPEC).write_text(
            "title: Orders\nagent: ' http://127.0.0.1:9000/ '\n"
        )
        assert read_app(tmp_path).agent == "http://127.0.0.1:9000/"
        (tmp_path / SPEC).write_text(text)
        assert "my-token" not in repr(spec)
        # With a web.py it has a chat of its own, and nothing reads the look
        (tmp_path / "web.py").write_text("")
        with pytest.raises(AppError, match=r"logo is for an agent.*Set it in web\.py"):
            read_app(tmp_path)

    @pytest.mark.parametrize(
        ("more", "message"),
        [
            ("logo: logo.txt\n", "logo: use a picture that ends in"),
            ("logo: logo.svg\n", "logo names logo.svg, and there is no such file"),
            ("colors: {primary: #0f766e\n}\n", "colors.primary: write the colour in"),
            ("colors: {primary: green}\n", "primary is 'green'. Write the colour as"),
            ("colors: {main: '#0f766e'}\n", "colors has 'main'. Use one of primary"),
            ("dark_colors: {main: '#0f766e'}\n", "dark_colors has 'main'"),
            ("headers: {A B: c}\n", "'A B' is not the name of a header"),
            ("headers: {A: ü}\n", "the value of A is not that of a header"),
            ("headers: {A: }\n", "headers.A: write a text"),
            ("headers: {Accept: b}\n", "the chat sets Accept itself"),
            ("headers: {A: b, a: c}\n", "A is there a second time"),
            ("env: {shop_db: a}\n", "env is for the programs of an app"),
        ],
    )
    def test_names_what_is_wrong_for_an_agent_that_runs(
        self, tmp_path: Path, more: str, message: str
    ) -> None:
        (tmp_path / SPEC).write_text(f"title: A\nagent: http://a/\n{more}", "utf-8")
        with pytest.raises(AppError) as error:
            read_app(tmp_path)

        assert message in str(error.value)

    def test_the_address_of_an_agent_holds_no_login(self, tmp_path: Path) -> None:
        (tmp_path / SPEC).write_text("title: A\nagent: http://bob:hunter22@a/\n")
        with pytest.raises(AppError, match="Send them in headers") as error:
            read_app(tmp_path)

        assert "hunter22" not in str(error.value)

    def test_names_what_is_missing(self, make_app: MakeApp, tmp_path: Path) -> None:
        folder = make_app()
        (folder / "requirements.txt").unlink()
        with pytest.raises(AppError, match=r"there is no requirements\.txt"):
            read_app(folder)
        (folder / "app.yaml").write_text("description: A\n")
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

    def test_leaves_out_the_login_of_the_gallery(
        self, make_app: MakeApp, tmp_path: Path
    ) -> None:
        more = (
            "# The database\nenv:\n  shop_db: a # local\n"
            "gallery:  # my own\n  url: http://127.0.0.1:8091\n\n"
            "# password: old-secret\n  password: my-secret\n"
            "# A picture\nicon: 📦\n"
        )
        folder = make_app(more=more)
        with (tmp_path / "app.zip").open("wb") as target:
            pack(folder, target)

        unpack(tmp_path / "app.zip", tmp_path / "code")

        assert (tmp_path / "code" / SPEC).read_text("utf-8") == (
            "title: My App\n# The database\nenv:\n  shop_db: a # local\n"
            "# A picture\nicon: 📦\n"
        )
        assert "my-secret" in (folder / SPEC).read_text("utf-8")

    @pytest.mark.parametrize(
        "text",
        [
            '{title: A, env: {a: "050"}, gallery: {password: my-secret}}',
            'title: A\n"gallery": {password: my-secret}\nenv: {a: "050"}\n',
            "title: A\ngallery: &g {password: my-secret}\nenv: {a: 050}\n",
            "title: A\nenv: {a: 050}\ngallery:\n  user: me\n# password: my-secret\n",
        ],
    )
    def test_leaves_out_the_login_in_each_form(self, text: str) -> None:
        short = without_gallery(text)

        assert "my-secret" not in short
        assert yaml.load(short, yaml.BaseLoader) == {"title": "A", "env": {"a": "050"}}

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
            ("ollama:qwen3.5:4b", "OLLAMA_API_KEY"),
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

    def test_an_app_gets_its_entries_and_nothing_of_the_gallery(
        self, variables: dict[str, str]
    ) -> None:
        given = variables | {"LLM_API_KEY": "key", "LLM_MODEL": "other", "DEBUG": "1"}
        env = {
            "llm_model": "anthropic:claude-sonnet-5-6",
            "new_name": "x",
            "debug": "0",
        }

        found = variables_of(AppSpec.model_validate({"title": "A", "env": env}), given)

        assert found["LLM_MODEL"] == "anthropic:claude-sonnet-5-6"
        assert (found["NEW_NAME"], found["DEBUG"]) == ("x", "0")
        assert found["AG_UI_KIT_GALLERY"] == "true"
        assert not {
            "ANTHROPIC_API_KEY",
            "LLM_API_KEY",
            "AG_UI_KIT_PASSWORD",
            "SHOP_DB",
            "OLLAMA_BASE_URL",
        } & set(found)

    @pytest.mark.parametrize(
        ("model", "names"),
        [
            ("anthropic:claude", ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL")),
            ("openai-chat:gpt-5", ("OPENAI_API_KEY", "OPENAI_BASE_URL")),
            ("ollama:qwen3.5:4b", ("OLLAMA_API_KEY", "OLLAMA_BASE_URL")),
        ],
    )
    def test_the_client_of_the_provider_finds_the_key_and_the_address(
        self, model: str, names: tuple[str, str]
    ) -> None:
        env = {"llm_model": model, "llm_api_key": "k", "llm_base_url": "http://gpu/v1"}

        found = variables_of(
            AppSpec.model_validate({"title": "A", "env": env}),
            {"OLLAMA_BASE_URL": "http://other/v1"},
        )

        assert [found[name] for name in names] == ["k", "http://gpu/v1"]
        assert (found["LLM_API_KEY"], found["LLM_BASE_URL"]) == ("k", "http://gpu/v1")
        # An entry with that name is what the author wants
        env[names[0]] = "other"
        spec = AppSpec.model_validate({"title": "A", "env": env})
        assert variables_of(spec, {})[names[0]] == "other"

    def test_the_gallery_can_move_the_services_of_an_example(self) -> None:
        env = {"shop_db": "one", "llm_model": "ollama:x", "size": "1"}
        given = {"SHOP_DB": "two", "LLM_MODEL": "ollama:y", "SIZE": "", "OTHER": "3"}
        spec = AppSpec.model_validate({"title": "A", "env": env})

        example = variables_of(spec, given, is_example=True)

        assert (example["SHOP_DB"], example["SIZE"]) == ("two", "1")
        assert example["LLM_MODEL"] == "ollama:x"
        assert "OTHER" not in example
        assert variables_of(spec, given)["SHOP_DB"] == "one"

    def test_ollama_needs_an_address_and_no_key(self) -> None:
        spec = AppSpec.model_validate(
            {"title": "A", "env": {"llm_model": "ollama:qwen3.5:4b"}}
        )
        given = {"OLLAMA_BASE_URL": "http://host.docker.internal:11434/v1"}

        assert not needs_key(spec)
        assert variables_of(spec, given)["OLLAMA_BASE_URL"] == given["OLLAMA_BASE_URL"]
        assert (
            ollama_address(given | {"LLM_BASE_URL": "http://gpu/v1"}) == "http://gpu/v1"
        )
        assert ollama_address({}) == "http://127.0.0.1:11434/v1"

    @pytest.mark.parametrize(
        ("env", "is_missing"),
        [
            ({"llm_model": "anthropic:claude-sonnet-5-6"}, True),
            ({"llm_model": "anthropic:claude-sonnet-5-6", "llm_api_key": ""}, True),
            ({"llm_model": "anthropic:claude-sonnet-5-6", "llm_api_key": "k"}, False),
            ({"llm_model": "my-cloud:one"}, False),
            ({}, False),
        ],
    )
    def test_only_a_known_provider_has_to_have_a_key(
        self, env: dict[str, str], is_missing: bool
    ) -> None:
        spec = AppSpec.model_validate({"title": "A", "env": env})

        assert needs_key(spec) == is_missing

    def test_the_chat_that_the_gallery_makes_has_the_look_of_app_yaml(self) -> None:
        spec = AppSpec.model_validate(
            {
                "title": "Orders",
                "agent": "http://agent/",
                "logo": "logo.svg",
                "colors": {"primary": "#0f766e", "quiet": "#eef6f5"},
                "dark_colors": {"primary": "#5eead4"},
                "headers": {"Authorization": "Bearer my-token", "X-Team": "shop"},
            }
        )
        given = {"AG_UI_KIT_TITLE": "Other", "AG_UI_KIT_MODE": "dark", "SHOP_DB": "x"}

        found = variables_of_made_chat(spec, given, has_login=True)

        assert found == {
            "PYTHONUNBUFFERED": "1",
            "PYTHONUTF8": "1",
            "AG_UI_KIT_AGENT": "http://agent/",
            "AG_UI_KIT_HOST": "127.0.0.1",
            "AG_UI_KIT_USER_HEADER": "X-Forwarded-User",
            "FORWARDED_ALLOW_IPS": "127.0.0.1",
            "AG_UI_KIT_TITLE": "Orders",
            "AG_UI_KIT_CONVERSATIONS": "conversations.db",
            "AG_UI_KIT_LOGO": "logo.svg",
            "AG_UI_KIT_COLORS": "primary=#0f766e,quiet=#eef6f5",
            "AG_UI_KIT_DARK_COLORS": "primary=#5eead4",
            "AG_UI_KIT_HEADERS": "Authorization: Bearer my-token\nX-Team: shop",
        }
        censor = Censor(found)
        assert censor.clean("sent Bearer my-token") == "sent ***"
        assert censor.clean("the token my-token") == "the token ***"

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
