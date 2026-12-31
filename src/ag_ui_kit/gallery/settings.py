"""`gallery.yaml`: the settings of the gallery itself."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    field_validator,
)

from ag_ui_kit.gallery.spec import AppError, read_yaml


class GallerySettings(BaseModel):
    """The content of `gallery.yaml`."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    title: Annotated[str, Field(min_length=1, max_length=100)] = "Gallery"
    """The title of the page with the list."""
    idle_minutes: Annotated[float, Field(ge=0.1)] = 15
    """The minutes without a page and without a run after which an app stops."""
    users: dict[str, SecretStr] = Field(default_factory=dict)
    """The password of each user. Without one, there is no login."""

    @field_validator("users", mode="before")
    @classmethod
    def _take_nothing(cls, value: Any) -> Any:
        """Take a field without a value for one that is not there."""
        return {} if value is None else value

    @field_validator("users")
    @classmethod
    def _check_users(cls, value: dict[str, SecretStr]) -> dict[str, SecretStr]:
        for name, password in value.items():
            if not name or ":" in name:
                raise ValueError(f"{name!r} is not a name. Use one without a colon")
            if not password.get_secret_value():
                raise ValueError(f"{name} has no password")
        return value

    @property
    def passwords(self) -> dict[str, str]:
        """The password of each user, as the login takes it."""
        return {name: value.get_secret_value() for name, value in self.users.items()}


def read_settings(file: Path) -> GallerySettings:
    """Read and check a `gallery.yaml`. No message holds a password.

    Args:
        file: The file.

    Returns:
        The settings. A field that is not there has its default.

    Raises:
        AppError: The file cannot be read, or a field is wrong.
    """
    found = read_yaml(file, str(file))
    try:
        return GallerySettings.model_validate({} if found is None else found)
    except ValidationError as error:
        raise AppError("\n".join(_describe(file, error))) from None


def _describe(file: Path, error: ValidationError) -> list[str]:
    """Write what is wrong with the fields, one line for each."""
    lines = []
    for one in error.errors():
        field = ".".join(str(part) for part in one["loc"])
        text = one["msg"].removeprefix("Value error, ")
        if one["type"] == "extra_forbidden":
            text = (
                f"there is no such field. Use {', '.join(GallerySettings.model_fields)}"
            )
        elif one["loc"][:1] == ("users",) and one["type"] == "string_type":
            text = "has no password"
        lines.append(f"{file}: {field}: {text}" if field else f"{file}: {text}")
    return lines
