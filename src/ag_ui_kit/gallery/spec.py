"""`app.yaml`: what the gallery knows about an app, and the name of its folder."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Annotated, Any
from urllib.parse import urlsplit

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    field_validator,
    model_validator,
)

from ag_ui_kit.client.errors import AgUiKitError
from ag_ui_kit.config import HEADER_NAME, HEADER_VALUE, OWN_HEADERS

SPEC = "app.yaml"
"""The file that makes a folder an app."""
REQUIREMENTS = "requirements.txt"
MAX_NAME = 50
"""The characters of a folder name, without a number at its end."""
_PICTURES = {".gif", ".ico", ".jpeg", ".jpg", ".png", ".svg", ".webp"}
_VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# The gallery sets these itself, and no program is found without PATH
_OWN_VARIABLES = {"AGENT_PORT", "AGENT_URL", "NICEGUI_STORAGE_PATH", "PATH", "WEB_PORT"}
_MODEL = "anthropic:claude-sonnet-5-6"
# The fields of 0.6.0 that `env` has taken the place of
_MOVED = {
    "model": f"write it under env, as llm_model: {_MODEL}",
    "variables": "write each variable under env, with its value, such as "
    "database_url: postgresql://user:password@postgres:5432/shop",
}
# Windows gives these names to devices, in every folder
_DEVICES = {"aux", "con", "nul", "prn"} | {
    f"{kind}{number}" for kind in ("com", "lpt") for number in range(1, 10)
}


class AppError(AgUiKitError):
    """An app cannot be used. The message is a sentence for its author."""


class GalleryLogin(BaseModel):
    """Where `ag-ui-kit apps upload` finds the gallery. The upload itself does not hold it."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    url: str | None = None
    """The address of the gallery."""
    user: str = "user"
    """The name for the login."""
    password: SecretStr | None = None
    """The password for the login."""

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        if not is_address(value):
            raise ValueError("write an address with http:// or https://")
        if "@" in urlsplit(value).netloc:
            raise ValueError("write the login in the fields user and password")
        return value


class AppSpec(BaseModel):
    """The content of `app.yaml`."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    title: Annotated[str, Field(min_length=1, max_length=100)]
    """The name in the list."""
    description: Annotated[str, Field(max_length=300)] = ""
    """A sentence below the name."""
    icon: str | None = None
    """A picture in the folder, or an emoji or up to three letters."""
    agent: str = "agent.py"
    """The program of the agent, or the address of one that already runs."""
    web: str | None = None
    """The program of the chat, `web.py` without it. An agent that already runs needs none,
    because the gallery then has a chat for it."""
    data: str | None = None
    """A program that loads the data of an example. It runs when the gallery starts, and not
    for a custom app."""
    env: dict[str, SecretStr] = Field(default_factory=dict)
    """The variables of its programs, by their names in upper case. The gallery itself reads
    `LLM_MODEL`, `LLM_API_KEY` and `LLM_BASE_URL`."""
    logo: str | None = None
    """A picture in the folder, for the chat that the gallery makes."""
    colors: dict[str, str] = Field(default_factory=dict)
    """The colours of this chat by role, such as `primary`."""
    dark_colors: dict[str, str] = Field(default_factory=dict)
    """Its colours in the dark look."""
    headers: dict[str, SecretStr] = Field(default_factory=dict)
    """What each request of this chat to the agent carries, such as a token."""
    gallery: GalleryLogin | None = None
    """Where the upload command finds the gallery."""

    @field_validator("env", mode="before")
    @classmethod
    def _read_env(cls, value: Any) -> Any:
        """Name each entry in upper case, and leave out the empty ones."""
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise ValueError(  # noqa: TRY004 - Pydantic reports only a ValueError
                "write each entry as name: value, on a line of its own"
            )
        found: dict[str, SecretStr] = {}
        seen: set[str] = set()
        for key, entry in value.items():
            name = _variable(key)
            if name in seen:
                raise ValueError(f"{name.lower()} is there a second time")
            seen.add(name)
            if text := _text(name, entry):
                found[name] = SecretStr(text)
        return found

    @field_validator("colors", "dark_colors", "headers", mode="before")
    @classmethod
    def _take_nothing(cls, value: Any) -> Any:
        """Take a field without a value for one that is not there."""
        return {} if value is None else value

    @field_validator("logo")
    @classmethod
    def _check_logo(cls, value: str | None) -> str | None:
        return None if value is None else _picture(value)

    @field_validator("headers")
    @classmethod
    def _check_headers(cls, value: dict[str, SecretStr]) -> dict[str, SecretStr]:
        names = [name.lower() for name in value]
        for name, secret in value.items():
            if not HEADER_NAME.fullmatch(name):
                raise ValueError(f"{name!r} is not the name of a header")
            if not HEADER_VALUE.fullmatch(secret.get_secret_value()):
                raise ValueError(f"the value of {name} is not that of a header")
            if name.lower() in OWN_HEADERS:
                raise ValueError(f"the chat sets {name} itself")
            if names.count(name.lower()) > 1:
                raise ValueError(f"{name} is there a second time")
        return value

    @model_validator(mode="after")
    def _check_chat(self) -> AppSpec:
        """Refuse what would have no effect, and a look that the chat would not take."""
        if self.has_own_chat:
            for name in ("logo", "colors", "dark_colors", "headers"):
                if getattr(self, name):
                    raise ValueError(
                        f"{name} is for an agent that already runs, without a web.py. "
                        "Set it in web.py"
                    )
            return self
        if self.env:
            raise ValueError(
                "env is for the programs of an app, and this one has none. Give the agent "
                "its settings where it runs"
            )
        _check_colors(self.colors, self.dark_colors)
        return self

    @field_validator("agent")
    @classmethod
    def _check_agent(cls, value: str) -> str:
        return value if is_address(value) else _program(value)

    @field_validator("web", "data")
    @classmethod
    def _check_program(cls, value: str | None) -> str | None:
        return None if value is None else _program(value)

    @field_validator("icon")
    @classmethod
    def _check_icon(cls, value: str | None) -> str | None:
        if value is None or is_text_icon(value):
            return value
        return _picture(value, ", or an emoji")

    @property
    def is_agent_elsewhere(self) -> bool:
        """Whether the agent already runs at an address."""
        return is_address(self.agent)

    @property
    def has_own_chat(self) -> bool:
        """Whether the app brings the program of its chat, and the gallery makes none."""
        return self.web is not None or not self.is_agent_elsewhere

    @property
    def model(self) -> str | None:
        """The language model with its provider, such as `ollama:qwen3.5:4b`."""
        return self._entry("LLM_MODEL")

    @property
    def api_key(self) -> str | None:
        """The key of the provider."""
        return self._entry("LLM_API_KEY")

    @property
    def base_url(self) -> str | None:
        """The address of the model server, when it is not where the provider has it."""
        return self._entry("LLM_BASE_URL")

    def _entry(self, name: str) -> str | None:
        value = self.env.get(name)
        return None if value is None else value.get_secret_value()


def is_address(value: str) -> bool:
    """Tell whether the agent is an address and not a program.

    Args:
        value: What `agent` holds.

    Returns:
        Whether it is one.
    """
    if not value.lower().startswith(("http://", "https://")):
        return False
    try:
        return bool(urlsplit(value).hostname)
    except ValueError:
        return False


def is_text_icon(value: str) -> bool:
    """Tell whether an icon is an emoji or letters, and not a file.

    Args:
        value: What `icon` holds.

    Returns:
        Whether it is text.
    """
    # An emoji can be several characters, such as a flag or a person with a skin colour
    return "." not in value and len(value) <= (3 if value.isascii() else 8)


def read_app(folder: Path) -> AppSpec:
    """Read and check the `app.yaml` of a folder, and the files that it names.

    Args:
        folder: The folder of the app.

    Returns:
        The content.

    Raises:
        AppError: A file is missing, or a field is wrong.
    """
    file = folder / SPEC
    if not file.is_file():
        raise AppError(f"there is no {SPEC} in the folder")
    found = read_yaml(file, SPEC)
    if not isinstance(found, dict):
        raise AppError(f"{SPEC} holds no fields. Write a line such as title: My App")
    # web.py is the default, and only an agent elsewhere can do without it
    agent = found.get("agent")
    is_elsewhere = isinstance(agent, str) and is_address(agent.strip())
    if found.get("web") is None and (not is_elsewhere or (folder / "web.py").is_file()):
        found["web"] = "web.py"
    try:
        spec = AppSpec.model_validate(found)
    except ValidationError as error:
        raise AppError(_describe(error)) from None
    programs = {
        "web": spec.web,
        "data": spec.data,
        "icon": spec.icon,
        "logo": spec.logo,
    }
    if not spec.is_agent_elsewhere:
        programs["agent"] = spec.agent
    for field, name in programs.items():
        is_file = name is not None and not (field == "icon" and is_text_icon(name))
        if is_file and not (folder / str(name)).is_file():
            raise AppError(f"{SPEC}: {field} names {name}, and there is no such file")
    if not spec.has_own_chat and "@" in urlsplit(spec.agent).netloc:
        raise AppError(
            f"{SPEC}: agent: the address holds a user name or a password. Send them in "
            "headers"
        )
    if spec.has_own_chat and not (folder / REQUIREMENTS).is_file():
        raise AppError(f"there is no {REQUIREMENTS}, which names the packages")
    return spec


class _TextLoader(yaml.SafeLoader):
    """Reads each value as the text that the file holds, and an empty one as None.

    YAML makes 83 of the key 0123, and false of the password no.
    """

    yaml_implicit_resolvers = {  # noqa: RUF012 - PyYAML declares it without ClassVar
        first: [(tag, form) for tag, form in found if tag.endswith((":null", ":merge"))]
        for first, found in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }


def parse_yaml(text: str) -> Any:
    """Read YAML whose values are all text.

    Args:
        text: The content of a file.

    Returns:
        The content, with None for an empty value.

    Raises:
        yaml.YAMLError: The text is not YAML. The message can hold a line of it.
    """
    return yaml.load(text, Loader=_TextLoader)


def read_yaml(file: Path, name: str) -> Any:
    """Read a YAML file. No message holds a line of it, which can be a password.

    Args:
        file: The file.
        name: Its name for a message.

    Returns:
        The content, as `parse_yaml` returns it.

    Raises:
        AppError: The file cannot be read, or it is not YAML.
    """
    try:
        return parse_yaml(file.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as error:
        raise AppError(f"{name} cannot be read: {error}") from None
    except (yaml.YAMLError, RecursionError, ValueError) as error:
        mark = getattr(error, "problem_mark", None)
        place = f". Look at line {mark.line + 1}" if mark else ""
        raise AppError(f"{name} is not YAML{place}") from None


def folder_name(title: str, taken: Collection[str] = ()) -> str:
    """Make the name of a folder, which is also a part of an address, from a title.

    Args:
        title: The title of an app.
        taken: The names that other apps have.

    Returns:
        A name of small letters, digits and hyphens that is not taken.
    """
    letters = unicodedata.normalize("NFKD", title.casefold())
    plain = "".join(char for char in letters if not unicodedata.combining(char))
    name = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:MAX_NAME].strip("-")
    if not name:
        name = "app"
    elif name in _DEVICES:
        name = f"app-{name}"
    found, number = name, 1
    while found in taken:
        number += 1
        found = f"{name}-{number}"
    return found


def _variable(key: Any) -> str:
    """Return the variable that an entry of `env` becomes, or refuse its name."""
    # Without a space after the colon, the value is a part of the name
    name, colon, _ = str(key).partition(":")
    if colon or not _VARIABLE.fullmatch(name):
        more = ". Write a space after the colon" if colon else ""
        raise ValueError(f"{name!r} is not the name of a variable{more}")
    name = name.upper()
    if name in _OWN_VARIABLES or name.startswith("AG_UI_KIT_"):
        raise ValueError(f"the gallery sets {name} itself")
    return name


def _text(name: str, entry: Any) -> str:
    """Return the value of an entry of `env`. A message never holds it."""
    shown = name.lower()
    if entry is None:
        return ""
    if isinstance(entry, SecretStr):
        entry = entry.get_secret_value()
    if isinstance(entry, bool):
        entry = str(entry).lower()
    if not isinstance(entry, (str, int, float)):
        raise ValueError(  # noqa: TRY004 - the same
            f"{shown} is a list or a section. Write one value"
        )
    text = str(entry).strip()
    if "\0" in text:
        raise ValueError(f"{shown} holds a character that no variable can hold")
    if name == "LLM_MODEL" and ("<" in text or ">" in text):
        raise ValueError(
            f"{shown} is a placeholder. Write a provider and a model, such as {_MODEL}"
        )
    if name == "LLM_BASE_URL" and text and not is_address(text):
        raise ValueError(f"{shown} is not an address with http:// or https://")
    return text


def _check_colors(light: dict[str, str], dark: dict[str, str]) -> None:
    """Refuse a colour that the chat would refuse at its start."""
    if not (light or dark):
        return
    # NiceGUI takes a second to load, and most apps set no colour here
    from ag_ui_kit.web import Colors, Theme

    roles = Colors.__dataclass_fields__
    for field, colors in (("colors", light), ("dark_colors", dark)):
        for role in colors:
            if role not in roles:
                raise ValueError(f"{field} has {role!r}. Use one of {', '.join(roles)}")
    Theme(light=Colors(**light), dark=Colors(**dark))


def _picture(value: str, more: str = "") -> str:
    """Refuse what is no picture in the folder of the app."""
    if PurePosixPath(value).suffix.lower() not in _PICTURES:
        raise ValueError(
            f"use a picture that ends in {', '.join(sorted(_PICTURES))}{more}"
        )
    return _inside(value)


def _program(value: str) -> str:
    """Check the name of a Python program."""
    if not value.endswith(".py"):
        raise ValueError(f"{value!r} is not a Python file, such as web.py")
    return _inside(value)


def _inside(value: str) -> str:
    """Refuse a path that leads out of the folder of the app."""
    ways = (PurePosixPath(value), PureWindowsPath(value))
    if any(way.is_absolute() or way.drive or ".." in way.parts for way in ways):
        raise ValueError(f"{value!r} is not in the folder of the app")
    return value


def _describe(error: ValidationError) -> str:
    """Write what is wrong with the fields, one after the other."""
    lines = []
    for one in error.errors():
        field = ".".join(str(part) for part in one["loc"])
        text = one["msg"].removeprefix("Value error, ")
        section = str(one["loc"][0]) if one["loc"] else ""
        if one["type"] == "extra_forbidden":
            fields = GalleryLogin if len(one["loc"]) > 1 else AppSpec
            text = f"there is no such field. Use {', '.join(fields.model_fields)}"
            text = _MOVED.get(field, text)
        elif one["type"] == "missing":
            text = "is missing"
        elif one["type"] == "string_type" and section in ("colors", "dark_colors"):
            # Without quotes, # begins a comment
            text = 'write the colour in quotes, such as "#0f766e"'
        elif one["type"] == "string_type":
            text = "write a text"
        lines.append(f"{SPEC}: {field}: {text}" if field else f"{SPEC}: {text}")
    return "\n".join(lines)
