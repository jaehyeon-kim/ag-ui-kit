"""`ag-ui-kit gallery`: a page that lists apps, and runs the ones that users open."""

import logging
import os
from pathlib import Path
from typing import Annotated

import typer

from ag_ui_kit.cli._common import refuse, show_line
from ag_ui_kit.cli._login import PASSWORD, check_user_header, read_passwords
from ag_ui_kit.client.errors import AgUiKitError, MissingExtraError

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# List the apps of this computer, at http://127.0.0.1:8080[/dim]\n
  $ [bold cyan]ag-ui-kit gallery[/bold cyan]\n\n
  [dim]# Let others in, once AG_UI_KIT_PASSWORD holds a password[/dim]\n
  $ [bold cyan]ag-ui-kit gallery --host 0.0.0.0[/bold cyan]\n\n
  [dim]# Take the title and the users from a file[/dim]\n
  $ [bold cyan]ag-ui-kit gallery --config gallery.yaml[/bold cyan]
"""


def register(app: typer.Typer) -> None:
    """Add the `gallery` command to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.command("gallery", rich_help_panel="Gallery", epilog=_EPILOG)(_gallery)


def _gallery(  # noqa: C901
    context: typer.Context,
    config: Annotated[
        Path | None,
        typer.Option(
            help="YAML file with title, idle_minutes and users. An option of this "
            "command or its variable comes first.",
            envvar="AG_UI_KIT_GALLERY_CONFIG",
        ),
    ] = None,
    data: Annotated[
        Path,
        typer.Option(
            help="Folder for the uploaded apps, their packages and their state.",
            envvar="AG_UI_KIT_GALLERY_DATA",
        ),
    ] = Path("gallery"),
    examples: Annotated[
        Path | None,
        typer.Option(
            help="Folder with an app in each folder, whose packages this Python has. "
            "Users cannot delete them.",
            envvar="AG_UI_KIT_GALLERY_EXAMPLES",
        ),
    ] = None,
    agent: Annotated[
        str | None,
        typer.Option(
            help="Address of an agent that already runs. It is in the list with the chat "
            "of ag-ui-kit serve, whose variables set its look and its headers.",
            envvar="AG_UI_KIT_AGENT",
        ),
    ] = None,
    idle: Annotated[
        float,
        typer.Option(
            help="Minutes without a page and without a run after which an app stops.",
            envvar="AG_UI_KIT_GALLERY_IDLE",
            min=0.1,
        ),
    ] = 15,
    title: Annotated[
        str,
        typer.Option(
            help="Title of the page with the list.", envvar="AG_UI_KIT_GALLERY_TITLE"
        ),
    ] = "Gallery",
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
    user_header: Annotated[
        str | None,
        typer.Option(
            help="Header in which a login proxy names the user, such as "
            "X-Forwarded-User. Only the addresses in the variable FORWARDED_ALLOW_IPS "
            "then reach the gallery.",
            envvar="AG_UI_KIT_USER_HEADER",
        ),
    ] = None,
    allow_no_login: Annotated[
        bool,
        typer.Option(
            "--allow-no-login",
            help="Listen for other computers without a login. Everybody who reaches the "
            "port can then run programs on this computer.",
            envvar="AG_UI_KIT_ALLOW_NO_LOGIN",
        ),
    ] = False,
) -> None:
    """Serve a page that lists apps, and runs the ones that users open.

    An app is a folder with an app.yaml. It holds an agent and a chat, or
    only the address of an agent that already runs. Users upload it as a
    zip file, and it runs on this computer with packages of its own. Give
    a login only to people who may run programs here. Needs the gallery
    extra.
    """
    try:
        from nicegui import app as page_server

        from ag_ui_kit import web
        from ag_ui_kit.gallery.keeper import Keeper
        from ag_ui_kit.gallery.library import Library
        from ag_ui_kit.gallery.page import add_pages, serve
        from ag_ui_kit.gallery.routes import API, APPS
        from ag_ui_kit.gallery.settings import GallerySettings, read_settings
        from ag_ui_kit.gallery.spec import is_address
        from ag_ui_kit.web import login, proxy_login
        from ag_ui_kit.web.app import is_this_computer
    except (ImportError, MissingExtraError):
        refuse(str(MissingExtraError("ag-ui-kit gallery", "gallery")))
    try:
        settings = GallerySettings() if config is None else read_settings(config)
        if _is_default(context, "title"):
            title = settings.title
        if _is_default(context, "idle"):
            idle = settings.idle_minutes
        passwords = read_passwords(user, users)
        if not passwords and user_header is None:
            passwords = settings.passwords
        if user_header is not None:
            check_user_header(user_header, passwords)
        is_open = not is_this_computer(host)
        if is_open and not (passwords or user_header or allow_no_login):
            raise ValueError(
                f"other computers can reach {host}, and there is no login. Set the "
                f"variable {PASSWORD}, --users, --user-header, or users in the file of "
                "--config. With --allow-no-login, or "
                "AG_UI_KIT_ALLOW_NO_LOGIN=true, everybody who reaches the port can run "
                "programs on this computer"
            )
        if examples is not None and not examples.is_dir():
            raise ValueError(
                f"--examples names {examples}, and there is no such folder"
            )
        if agent and not is_address(agent):
            raise ValueError(
                f"--agent has {agent!r}. Write an address with http:// or https://"
            )
        # Absolute, because an app runs in a folder of its own
        library = Library(data.resolve(), examples.resolve() if examples else None)
        keeper = Keeper(
            library,
            os.environ,
            idle_seconds=idle * 60,
            # Compose gives an empty text for a variable that nobody has set
            agent=agent or None,
            has_login=bool(passwords or user_header),
        )
        page = login.draw_page(title, web.Theme(), str(web.Brand().logo))
        proxies = None if user_header is None else proxy_login.TrustedAddresses.take()
    except (ValueError, OSError, AgUiKitError) as error:
        refuse(str(error))
    show_line(f"Starting the gallery on port {port}. Ctrl+C stops it.")
    if proxies is not None:
        show_line(f"Login: from the header {user_header}, sent by {proxies.text}.")
    elif passwords:
        show_line(f"Login: needed, for {len(passwords)} user(s).")
    elif is_open:
        show_line("Login: none. Everybody who reaches the port can run programs here.")
    # The lines of the apps too, which name their app
    log = logging.getLogger("ag_ui_kit.gallery")
    log.addHandler(logging.StreamHandler())
    log.setLevel(logging.INFO)
    add_pages(keeper, title)
    # The last one stands in front of the others
    if proxies is not None and user_header is not None:
        page_server.add_middleware(
            proxy_login.ProxyGate, user_header=user_header, trusted=proxies
        )
    else:
        page_server.add_middleware(
            login.Gate,
            passwords=passwords,
            page=page,
            accepts=None if is_open or allow_no_login else is_this_computer,
            for_programs=API,
            with_forms=(API, APPS),
        )
    serve(title=title, host=host, port=port)


def _is_default(context: typer.Context, name: str) -> bool:
    """Tell whether nobody has set an option, on the command line or in its variable."""
    source = context.get_parameter_source(name)
    return source is None or source.name == "DEFAULT"
