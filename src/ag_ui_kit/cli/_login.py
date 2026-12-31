"""Who may use a page that a command serves: `ag-ui-kit serve` and `ag-ui-kit gallery`."""

import os
from pathlib import Path

from ag_ui_kit.cli._common import read_file
from ag_ui_kit.config import HEADER_NAME

PASSWORD = "AG_UI_KIT_PASSWORD"
"""The variable with the password of the one user."""


def check_user_header(name: str, passwords: dict[str, str]) -> None:
    """Refuse what is no name of a header, and a second kind of login.

    Args:
        name: The header.
        passwords: The password of each user.

    Raises:
        ValueError: One of the two is there.
    """
    if not HEADER_NAME.fullmatch(name):
        raise ValueError(f"--user-header has {name!r}, which is no name of a header")
    if passwords:
        raise ValueError(
            "--user-header leaves the login to a proxy, so leave out --user, --users and "
            f"{PASSWORD}"
        )


def read_passwords(user: str | None, users: Path | None) -> dict[str, str]:
    """Read who may log in. No message holds a password.

    Args:
        user: The name for the password in the variable, or None.
        users: The file with a line for each user, or None.

    Returns:
        The password of each user.

    Raises:
        ValueError: The options do not fit together, or a line is wrong.
    """
    password = os.environ.get(PASSWORD, "")
    if users is not None:
        if password or user:
            raise ValueError(
                f"--users names the file of the logins, so leave out --user and {PASSWORD}"
            )
        return _read_users(users)
    if not password:
        if user:
            raise ValueError(f"--user needs a password in the variable {PASSWORD}")
        return {}
    name = user or "user"
    if ":" in name:
        raise ValueError("--user holds a colon. Use a name without one")
    return {name: password}


def _read_users(file: Path) -> dict[str, str]:
    """Read a file with a line `name:password` for each user."""
    found: dict[str, str] = {}
    for number, line in enumerate(read_file(file).splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        name, _, password = line.partition(":")
        name = name.strip()
        if not name or not password:
            raise ValueError(f"line {number} of {file} is not name:password")
        if name in found:
            raise ValueError(f"line {number} of {file} names a user a second time")
        found[name] = password
    if not found:
        raise ValueError(f"{file} holds no user. Write a line name:password for each")
    return found
