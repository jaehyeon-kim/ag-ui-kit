"""`app.yaml`: what the gallery knows about an app, and the name of its folder."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Annotated
from urllib.parse import urlsplit

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
)

from ag_ui_kit.client.errors import AgUiKitError

SPEC = "app.yaml"
"""The file that makes a folder an app."""
REQUIREMENTS = "requirements.txt"
MAX_NAME = 50
"""The characters of a folder name, without a number at its end."""
_PICTURES = {".gif", ".ico", ".jpeg", ".jpg", ".png", ".svg", ".webp"}
_VARIABLE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# Windows gives these names to devices, in every folder
_DEVICES = {"aux", "con", "nul", "prn"} | {
    f"{kind}{number}" for kind in ("com", "lpt") for number in range(1, 10)
}


class AppError(AgUiKitError):
    """An app cannot be used. The message is a sentence for its author."""


class AppSpec(BaseModel):
    """The content of `app.yaml`."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    title: Annotated[str, Field(min_length=1, max_length=100)]
    """The name in the list."""
    description: Annotated[str, Field(max_length=300)] = ""
    """A sentence below the name."""
    icon: str | None = None
    """A picture in the folder, or an emoji or up to three letters."""
    model: str | None = None
    """The language model with its provider, such as `ollama:qwen3.5:4b`. The app gets it as
    `LLM_MODEL`, with the key of this provider only."""
    agent: str = "agent.py"
    """The program of the agent, or the address of one that already runs."""
    web: str = "web.py"
    """The program of the chat."""
    data: str | None = None
    """A program that loads the data of an example. It runs when the gallery starts, and not
    for a custom app."""
    variables: tuple[str, ...] = ()
    """More variables of the gallery that the app may read."""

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
        if PurePosixPath(value).suffix.lower() not in _PICTURES:
            raise ValueError(
                f"use a picture that ends in {', '.join(sorted(_PICTURES))}, or an emoji"
            )
        return _inside(value)

    @field_validator("variables")
    @classmethod
    def _check_variables(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        for name in value:
            if not _VARIABLE.fullmatch(name):
                raise ValueError(f"{name!r} is not the name of a variable")
            if name.upper().startswith("AG_UI_KIT_"):
                raise ValueError(f"{name} belongs to the gallery")
        return value

    @property
    def is_agent_elsewhere(self) -> bool:
        """Whether the agent already runs at an address."""
        return is_address(self.agent)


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
    try:
        found = yaml.safe_load(file.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise AppError(f"there is no {SPEC} in the folder") from None
    except (OSError, UnicodeDecodeError) as error:
        raise AppError(f"{SPEC} cannot be read: {error}") from None
    except (yaml.YAMLError, RecursionError, ValueError) as error:
        # ValueError: a date that no calendar has, such as 2026-02-30
        raise AppError(f"{SPEC} is not YAML: {error}") from None
    if not isinstance(found, dict):
        raise AppError(f"{SPEC} holds no fields. Write a line such as title: My App")
    try:
        spec = AppSpec.model_validate(found)
    except ValidationError as error:
        raise AppError(_describe(error)) from None
    programs = {"web": spec.web, "data": spec.data, "icon": spec.icon}
    if not spec.is_agent_elsewhere:
        programs["agent"] = spec.agent
    for field, name in programs.items():
        is_file = name is not None and not (field == "icon" and is_text_icon(name))
        if is_file and not (folder / str(name)).is_file():
            raise AppError(f"{SPEC}: {field} names {name}, and there is no such file")
    if not (folder / REQUIREMENTS).is_file():
        raise AppError(f"there is no {REQUIREMENTS}, which names the packages")
    return spec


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
        if one["type"] == "extra_forbidden":
            text = f"there is no such field. Use {', '.join(AppSpec.model_fields)}"
        elif one["type"] == "missing":
            text = "is missing"
        lines.append(f"{SPEC}: {field}: {text}")
    return "\n".join(lines)
