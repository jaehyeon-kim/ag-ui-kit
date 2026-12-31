"""`ag-ui-kit apps`: checks an app, and lists, uploads and deletes the apps of a gallery."""

import json
import os
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any
from urllib.parse import quote

import httpx
import typer

from ag_ui_kit.cli._common import JsonOption, check_address, refuse, show
from ag_ui_kit.cli._login import PASSWORD
from ag_ui_kit.client.errors import AgUiKitError, MissingExtraError

if TYPE_CHECKING:
    from ag_ui_kit.gallery.spec import AppSpec

_ADDRESS = "http://127.0.0.1:8080"
_LOOK_SECONDS = 1.0

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# List the apps of the gallery on this computer[/dim]\n
  $ [bold cyan]ag-ui-kit apps list[/bold cyan]\n\n
  [dim]# Upload the app in the folder my-app[/dim]\n
  $ [bold cyan]ag-ui-kit apps upload my-app[/bold cyan]
"""
_CHECK_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Look for mistakes in the app.yaml of the folder my-app[/dim]\n
  $ [bold cyan]ag-ui-kit apps check my-app[/bold cyan]
"""
_LIST_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# List the apps of a gallery on another computer[/dim]\n
  $ [bold cyan]ag-ui-kit apps list --url https://gallery.example.com[/bold cyan]
"""
_UPLOAD_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Upload a folder, and wait until its packages are installed[/dim]\n
  $ [bold cyan]ag-ui-kit apps upload my-app[/bold cyan]\n\n
  [dim]# Upload a zip file, and do not wait[/dim]\n
  $ [bold cyan]ag-ui-kit apps upload my-app.zip --no-wait[/bold cyan]
"""
_DELETE_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Delete the second upload of an app, by the name that the list shows[/dim]\n
  $ [bold cyan]ag-ui-kit apps delete my-app-2[/bold cyan]
"""

_app = typer.Typer(
    help="Check an app, and list, upload or delete the apps of a gallery.",
    no_args_is_help=True,
)

UrlOption = Annotated[
    str,
    typer.Option(
        help="Address of the gallery. A login comes from the variables AG_UI_KIT_USER "
        "and AG_UI_KIT_PASSWORD.",
        envvar="AG_UI_KIT_GALLERY_URL",
    ),
]


def register(app: typer.Typer) -> None:
    """Add the `apps` command with its four commands to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.add_typer(_app, name="apps", rich_help_panel="Gallery", epilog=_EPILOG)


@_app.command("check", epilog=_CHECK_EPILOG)
def _check(
    folder: Annotated[Path, typer.Argument(help="The folder with the app.yaml.")],
) -> None:
    """Check the app.yaml of a FOLDER and the files that it names.

    Nothing is installed or started. Needs the gallery extra.
    """
    spec = _check_folder(folder)
    show(f"{spec.title}: {folder} is an app for the gallery")


@_app.command("list", epilog=_LIST_EPILOG)
def _list(url: UrlOption = _ADDRESS, as_json: JsonOption = False) -> None:
    """List the apps of a gallery, the examples first and then the newest upload."""
    apps = _ask("GET", url).json()["apps"]
    if as_json:
        typer.echo(json.dumps(apps, indent=2, ensure_ascii=False))
        return
    if not apps:
        show("No app yet. Upload one with: ag-ui-kit apps upload <folder>")
        return
    rows = [
        (one["name"], one["status"], one["model"] or "-", one["title"]) for one in apps
    ]
    rows.insert(0, ("NAME", "STATUS", "MODEL", "TITLE"))
    widths = [max(len(row[column]) for row in rows) for column in range(3)]
    for row in rows:
        cells = [text.ljust(width) for text, width in zip(row, widths, strict=False)]
        show("  ".join([*cells, row[3]]))


@_app.command("upload", epilog=_UPLOAD_EPILOG)
def _upload(
    app: Annotated[
        Path, typer.Argument(help="The folder of the app, or a zip file of it.")
    ],
    url: Annotated[
        str | None,
        typer.Option(
            help="Address of the gallery. Without it, that in the field gallery of the "
            "app.yaml, and then http://127.0.0.1:8080. The login comes from the "
            "variables AG_UI_KIT_USER and AG_UI_KIT_PASSWORD, or from the same field.",
            envvar="AG_UI_KIT_GALLERY_URL",
        ),
    ] = None,
    wait: Annotated[
        bool, typer.Option(help="Wait until the packages are installed.")
    ] = True,
) -> None:
    """Upload an APP to a gallery, which installs its packages.

    A folder is checked first, which needs the gallery extra. Its field
    gallery can hold the url, the user and the password of the gallery,
    and is not uploaded. Files such as .env, .git and .venv are left out.
    A second upload of an app gets a name of its own, and the first one
    stays.
    """
    user = password = None
    if app.is_dir():
        if (place := _check_folder(app).gallery) is not None:
            url, user = url or place.url, place.user
            if place.password is not None:
                password = place.password.get_secret_value()
        from ag_ui_kit.gallery.archive import pack

        with tempfile.TemporaryFile() as target:
            pack(app, target)
            target.seek(0)
            content = target.read()
    else:
        try:
            content = app.read_bytes()
        except OSError as error:
            refuse(f"{app} cannot be read: {error.strerror}")
    url = url or _ADDRESS
    login = _login(user, password)
    made = _ask("POST", url, login=login, content=content).json()
    name = made["name"]
    if wait:
        shown = ""
        while made["status"] == "installing":
            if made["reason"] and made["reason"] != shown:
                shown = made["reason"]
                show(shown, to_error=True)
            time.sleep(_LOOK_SECONDS)
            made = _ask("GET", url, name, login=login).json()
        if made["status"] == "failed":
            show("\n".join([made["reason"], *made["log"]]))
            raise typer.Exit(code=1)
    show(f"uploaded {made['title']} as {name}: {url.rstrip('/')}/open/{name}")


@_app.command("delete", epilog=_DELETE_EPILOG)
def _delete(
    name: Annotated[
        str, typer.Argument(help="The app, as `ag-ui-kit apps list` names it.")
    ],
    url: UrlOption = _ADDRESS,
) -> None:
    """Delete the app NAME with its code, packages and conversations.

    Tables that the app made in a database stay.
    """
    _ask("DELETE", url, name)
    show(f"deleted {name}")


def _check_folder(folder: Path) -> "AppSpec":
    """Check a folder, and return its app.yaml."""
    try:
        from ag_ui_kit.gallery.spec import read_app
    except ImportError:
        refuse(str(MissingExtraError("ag-ui-kit apps", "gallery")))
    try:
        return read_app(folder)
    except AgUiKitError as error:
        refuse(str(error))


def _login(
    user: str | None = None, password: str | None = None
) -> tuple[str, str] | None:
    """Return the login of the variables, or else that of an app.yaml."""
    password = os.environ.get(PASSWORD) or password
    user = os.environ.get("AG_UI_KIT_USER") or user or "user"
    return (user, password) if password else None


def _ask(
    method: str,
    url: str,
    name: str = "",
    *,
    login: tuple[str, str] | None = None,
    **options: Any,
) -> httpx.Response:
    """Call the gallery, and end the command when it refuses."""
    check_address(url)
    place = f"{url.rstrip('/')}/api/apps"
    if name:
        place += "/" + quote(name, safe="")
    try:
        answer = httpx.request(
            method,
            place,
            auth=login or _login(),
            timeout=httpx.Timeout(10, read=300, write=300),
            **options,
        )
    except httpx.HTTPError as error:
        refuse(
            f"no gallery answers at {url}: {str(error) or type(error).__name__}. "
            "Name its address with --url"
        )
    if answer.status_code == httpx.codes.UNAUTHORIZED:
        refuse(
            f"the gallery needs a login. Set {PASSWORD}, and AG_UI_KIT_USER for "
            "another name than user. For an upload, app.yaml can hold both, as password "
            "and user in the field gallery"
        )
    if not answer.is_success:
        try:
            reason = str(answer.json()["error"])
        except (ValueError, KeyError, TypeError):
            reason = f"{place} answered with {answer.status_code}"
        refuse(reason)
    return answer
