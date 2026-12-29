"""`ag-ui-kit serve`: the chat with an agent as a web page, from settings alone."""

import os
import re
from pathlib import Path
from typing import Annotated, Any, Literal, cast
from urllib.parse import urlsplit

import typer

from ag_ui_kit.cli._common import read_file, refuse, show_line
from ag_ui_kit.client import ConversationStore
from ag_ui_kit.client.agent import shown_address
from ag_ui_kit.client.errors import AgUiKitError, MissingExtraError

_PASSWORD = "AG_UI_KIT_PASSWORD"
_HEADERS = "AG_UI_KIT_HEADERS"
# RFC 9110, sections 5.1 and 5.5: a name is a token, and a value has no control character
_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_HEADER_VALUE = re.compile(r"[\x21-\x7e](?:[\t\x20-\x7e]*[\x21-\x7e])?")
# A run sets these itself, and another value would break it
_OWN_HEADERS = {
    "accept",
    "connection",
    "content-length",
    "content-type",
    "transfer-encoding",
}
# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Chat with an agent on this computer, at http://127.0.0.1:8080[/dim]\n
  $ [bold cyan]ag-ui-kit serve http://127.0.0.1:8000/[/bold cyan]\n\n
  [dim]# Let others in, once AG_UI_KIT_PASSWORD holds a password[/dim]\n
  $ [bold cyan]ag-ui-kit serve http://127.0.0.1:8000/ --host 0.0.0.0[/bold cyan]
"""
_EVERYBODY = ":everybody"
"""Whose conversations a chat without a login keeps. A user name holds no colon."""


def register(app: typer.Typer) -> None:
    """Add the `serve` command to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.command("serve", rich_help_panel="Chat", epilog=_EPILOG)(_serve)


def _serve(
    agent: Annotated[
        str,
        typer.Argument(
            help="Address of the agent's AG-UI endpoint, with http:// or https://.",
            metavar="URL",
            envvar="AG_UI_KIT_AGENT",
        ),
    ],
    headers_file: Annotated[
        Path | None,
        typer.Option(
            help="File with a line Name: value for each header that the agent needs, "
            "such as a token. The variable AG_UI_KIT_HEADERS holds the same lines.",
            envvar="AG_UI_KIT_HEADERS_FILE",
        ),
    ] = None,
    title: Annotated[
        str | None,
        typer.Option(
            help="Title of the chat. Without it, Chat.", envvar="AG_UI_KIT_TITLE"
        ),
    ] = None,
    logo: Annotated[
        str | None,
        typer.Option(
            help="File or web address of a picture before the title.",
            envvar="AG_UI_KIT_LOGO",
        ),
    ] = None,
    colors: Annotated[
        str | None,
        typer.Option(
            help="Colours by role, such as primary=#0f766e,quiet=#eef6f5.",
            envvar="AG_UI_KIT_COLORS",
        ),
    ] = None,
    dark_colors: Annotated[
        str | None,
        typer.Option(
            help="Colours of the dark mode, written the same way.",
            envvar="AG_UI_KIT_DARK_COLORS",
        ),
    ] = None,
    mode: Annotated[
        str,
        typer.Option(
            help="light, dark, or system for that of the browser.",
            envvar="AG_UI_KIT_MODE",
        ),
    ] = "system",
    host: Annotated[
        str,
        typer.Option(
            help="Address to listen on. 0.0.0.0 lets other computers in.",
            envvar="AG_UI_KIT_HOST",
        ),
    ] = "127.0.0.1",
    port: Annotated[
        int,
        typer.Option(
            help="Port to listen on.", envvar="AG_UI_KIT_PORT", min=1, max=65535
        ),
    ] = 8080,
    user: Annotated[
        str | None,
        typer.Option(
            help="Name for the login whose password AG_UI_KIT_PASSWORD holds. "
            "Without it, user.",
            envvar="AG_UI_KIT_USER",
        ),
    ] = None,
    users: Annotated[
        Path | None,
        typer.Option(
            help="File with a line name:password for each user, in place of one login.",
            envvar="AG_UI_KIT_USERS",
        ),
    ] = None,
    allow_no_login: Annotated[
        bool,
        typer.Option(
            "--allow-no-login",
            help="Listen for other computers without a login. Everybody who reaches the "
            "port then uses the agent and sees every conversation.",
            envvar="AG_UI_KIT_ALLOW_NO_LOGIN",
        ),
    ] = False,
    conversations: Annotated[
        Path | None,
        typer.Option(
            help="SQLite file that keeps the conversations. Without it, none is kept.",
            envvar="AG_UI_KIT_CONVERSATIONS",
        ),
    ] = None,
) -> None:
    """Serve a chat with the AG-UI agent at URL as a web page.

    Each option can also be set by the variable that its line names. The
    agent may start later than the chat. A login comes from the variable
    AG_UI_KIT_PASSWORD or from a file of users, and each user sees only
    their own conversations. Needs the web extra.
    """
    _check_address(agent)
    try:
        from nicegui import app as page_server

        from ag_ui_kit import web
        from ag_ui_kit.web import login
        from ag_ui_kit.web.app import is_this_computer
    except (ImportError, MissingExtraError):
        refuse(str(MissingExtraError("ag-ui-kit serve", "web")))
    try:
        headers = _read_headers(headers_file)
        passwords = _read_passwords(user, users)
        is_open = not is_this_computer(host)
        if is_open and not passwords and not allow_no_login:
            raise ValueError(
                f"other computers can reach {host}, and there is no login. Set the "
                f"variable {_PASSWORD}, or --users. With --allow-no-login, or "
                "AG_UI_KIT_ALLOW_NO_LOGIN=true, everybody who reaches the port uses the "
                "agent"
            )
        theme = web.Theme(
            light=web.Colors(**_read_colors("--colors", colors)),
            dark=web.Colors(**_read_colors("--dark-colors", dark_colors)),
            mode=cast(Literal["light", "dark", "system"], mode),
        )
        brand = web.Brand(logo=logo, icon=logo)
        store = None if conversations is None else ConversationStore(conversations)
        page = login.draw_page(title or "Chat", theme, logo)
    except (ValueError, OSError, AgUiKitError) as error:
        refuse(str(error))
    show_line(
        f"Starting the chat with the agent at {shown_address(agent)} on port {port}. "
        "Ctrl+C stops it."
    )
    if passwords:
        show_line(f"Login: needed, for {len(passwords)} user(s).")
    elif is_open:
        show_line("Login: none. Everybody who reaches the port uses the agent.")
    page_server.add_middleware(
        login.Gate,
        passwords=passwords,
        page=page,
        accepts=None if is_open or allow_no_login else is_this_computer,
    )
    web.run(
        agent,
        headers=headers,
        title=title,
        theme=theme,
        brand=brand,
        conversations=store,
        user=login.user_of_page if passwords else lambda: _EVERYBODY,
        host=host,
        port=port,
        show=False,
    )


def _check_address(agent: str) -> None:
    """Refuse what is no address, and one that would show a password to every user."""
    if not agent.lower().startswith(("http://", "https://")):
        refuse(
            f"{shown_address(agent)!r} is not an address. Start it with http:// or https://"
        )
    try:
        parts = urlsplit(agent)
        has_login = "@" in parts.netloc
        host = parts.hostname
    except ValueError:
        has_login, host = False, None
    if has_login:
        refuse(
            "the address of the agent holds a user name or a password, which the chat "
            "would show in an error. Leave them out"
        )
    if not host:
        refuse(f"{shown_address(agent)!r} names no computer")


def _read_colors(option: str, text: str | None) -> dict[str, Any]:
    """Read colours such as `primary=#0f766e,quiet=#eef6f5`."""
    from ag_ui_kit.web import Colors

    found: dict[str, Any] = {}
    for part in (text or "").split(","):
        if not part.strip():
            continue
        role, sign, color = (piece.strip() for piece in part.partition("="))
        roles = Colors.__dataclass_fields__
        if not sign or role not in roles:
            raise ValueError(
                f"{option} has {part.strip()!r}. Write role=#rrggbb, with one of "
                f"{', '.join(roles)}"
            )
        found[role] = color
    return found


def _read_headers(file: Path | None) -> dict[str, str]:
    """Read the headers for the agent. No message holds a part of a line, because a wrong one
    may be the token alone."""
    text = os.environ.get(_HEADERS, "")
    place = f"the variable {_HEADERS}"
    if file is not None:
        if text.strip():
            raise ValueError(
                f"--headers-file names the headers, so leave out {_HEADERS}"
            )
        text, place = read_file(file), str(file)
    found: dict[str, str] = {}
    for number, line in enumerate(text.split("\n"), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        name, _, value = line.partition(":")
        name, value = name.strip(), value.strip(" \t\r")
        if not _HEADER_NAME.fullmatch(name) or not _HEADER_VALUE.fullmatch(value):
            raise ValueError(f"line {number} of {place} is not a header, Name: value")
        if name.lower() in _OWN_HEADERS:
            raise ValueError(f"line {number} of {place} is a header that the chat sets")
        if name.lower() in {other.lower() for other in found}:
            raise ValueError(f"line {number} of {place} names a header a second time")
        found[name] = value
    if file is not None and not found:
        raise ValueError(f"{file} holds no header. Write a line Name: value for each")
    return found


def _read_passwords(user: str | None, users: Path | None) -> dict[str, str]:
    """Read who may log in. No message holds a password."""
    password = os.environ.get(_PASSWORD, "")
    if users is not None:
        if password or user:
            raise ValueError(
                f"--users names the file of the logins, so leave out --user and {_PASSWORD}"
            )
        return _read_users(users)
    if not password:
        if user:
            raise ValueError(f"--user needs a password in the variable {_PASSWORD}")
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
