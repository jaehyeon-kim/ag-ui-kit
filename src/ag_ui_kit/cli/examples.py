"""`ag-ui-kit examples`: lists the examples, or downloads one.

The files are not part of the package. They are downloaded from GitHub at the tag of the
installed release, such as `v0.5.0`, so an example always matches the code it runs on.
"""

import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import httpx
import typer

from ag_ui_kit.cli._common import refuse, show

_RAW_URL = "https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/{ref}/{path}"

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# List the examples[/dim]\n
  $ [bold cyan]ag-ui-kit examples list[/bold cyan]\n\n
  [dim]# Download one into the folder support-desk[/dim]\n
  $ [bold cyan]ag-ui-kit examples get support-desk[/bold cyan]
"""

_LIST_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# List the examples, with what each shows[/dim]\n
  $ [bold cyan]ag-ui-kit examples list[/bold cyan]
"""

_GET_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Download an example into the folder support-desk[/dim]\n
  $ [bold cyan]ag-ui-kit examples get support-desk[/bold cyan]\n\n
  [dim]# Download it into another folder, from the main branch[/dim]\n
  $ [bold cyan]ag-ui-kit examples get support-desk --dest work --ref main[/bold cyan]
"""

_COMMON = (
    "requirements.txt",
    "agent.py",
    "cards.py",
    "database.py",
    "model.py",
    "terminal.py",
    "web.py",
)
# Before the simulation that fills the database
_SERVICES = ("odctl init", "odctl up desflow-lite")


@dataclass(frozen=True)
class Example:
    """An example of the repository."""

    shows: str
    files: tuple[str, ...]
    """The paths in its folder."""
    prepare: tuple[str, ...]
    """The commands between the installation and the start of the agent."""


EXAMPLES = {
    "support-desk": Example(
        "The support chat of an online shop, with a login, forms and photos",
        (
            *_COMMON,
            "chat.py",
            "photos/canvas-bag.png",
            "photos/linen-shirt.png",
            "photos/rain-jacket.png",
            "photos/tea-set.png",
            "photos/wool-scarf.png",
            "refund_form.py",
            "shop.yaml",
        ),
        (
            *_SERVICES,
            "desflow remote sim push shop.yaml --name support-desk",
            "desflow remote run start support-desk --wait",
        ),
    ),
    "warehouse-operations": Example(
        "Two agents that simulate the staff of a warehouse, with charts",
        (*_COMMON, "simulation.py", "warehouse.yaml"),
        (*_SERVICES, "desflow remote sim push warehouse.yaml --name warehouse"),
    ),
    "delivery-dispatch": Example(
        "The dispatcher of five parcel vans, with a map, sound and film",
        (
            *_COMMON,
            "chat.py",
            "dispatch.yaml",
            "media/bakery.mp3",
            "media/front-door.png",
            "media/label.png",
            "media/loading-dock.mp4",
            "media/neighbour.png",
            "media/parcel-locker.png",
            "media/reception.png",
            "routes.py",
        ),
        (
            *_SERVICES,
            "desflow remote sim push dispatch.yaml --name delivery-dispatch",
            "desflow remote run start delivery-dispatch --wait",
        ),
    ),
}

_app = typer.Typer(
    help="List the examples, or download one at the version you have installed.",
    invoke_without_command=True,
)


def register(app: typer.Typer) -> None:
    """Add the `examples` command with its commands `list` and `get` to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.add_typer(
        _app, name="examples", rich_help_panel="Build and Check", epilog=_EPILOG
    )


@_app.callback()
def _examples(ctx: typer.Context) -> None:
    """List the examples, as `ag-ui-kit examples list` does, when no command follows."""
    if ctx.invoked_subcommand is None:
        _list()


@_app.command("list", epilog=_LIST_EPILOG)
def _list() -> None:
    """List the examples, with what each shows.

    Each needs Docker, and Ollama or the key of a model in the cloud.
    """
    width = max(len(name) for name in EXAMPLES)
    for name, example in EXAMPLES.items():
        show(f"{name:<{width}}  {example.shows}")
    show("\nEach needs Docker, and Ollama or the key of a model in the cloud.")
    show("Download one with: ag-ui-kit examples get <name>")


@_app.command("get", epilog=_GET_EPILOG)
def _get(
    name: Annotated[
        str, typer.Argument(help="The example, as `ag-ui-kit examples` lists it.")
    ],
    dest: Annotated[
        Path, typer.Option(help="The folder in which the folder NAME is made.")
    ] = Path("."),
    ref: Annotated[
        str | None,
        typer.Option(
            help="A git tag or branch. Defaults to the tag of the installed release.",
            show_default=False,
        ),
    ] = None,
    force: Annotated[
        bool, typer.Option("--force", help="Replace files that are already there.")
    ] = False,
) -> None:
    """Download the example NAME into a folder of that name.

    The folder is an application of its own, with a requirements.txt.
    The commands that install and start it are printed at the end.
    """
    example = EXAMPLES.get(name)
    if example is None:
        refuse(f"no example is called {name!r}. Choose one of {', '.join(EXAMPLES)}")
    folder = dest / name
    try:
        written = download(name, folder, ref or _installed_ref(), force=force)
    except (OSError, ValueError) as error:
        refuse(str(error))
    for path in written:
        show(f"wrote {path}")
    lines = [
        f"cd {shlex.quote(folder.as_posix())}",
        "pip install -r requirements.txt",
        *example.prepare,
        "python agent.py",
    ]
    show("\nIn a virtual environment, install and start it:")
    show("\n".join(f"  {line}" for line in lines))
    show("\nIn a second terminal, open the chat with one of these:")
    show("  python web.py\n  python terminal.py")


def _installed_ref() -> str:
    """Return the tag of the installed release."""
    from importlib.metadata import version

    return f"v{version('ag-ui-kit')}"


def download(name: str, folder: Path, ref: str, *, force: bool = False) -> list[Path]:
    """Download the files of an example.

    Args:
        name: The example.
        folder: The folder for its files.
        ref: The git tag or branch.
        force: Whether to replace files that are already there.

    Returns:
        The files.

    Raises:
        ValueError: A file is already there, or cannot be downloaded.
    """
    files = EXAMPLES[name].files
    there = [str(folder / file) for file in files if (folder / file).exists()]
    if there and not force:
        raise ValueError(
            f"already there: {', '.join(there)}. Use --force to replace them"
        )
    # Every file is read before the first is written, so an error leaves no half example
    contents = {}
    with httpx.Client(timeout=30) as client:
        for file in files:
            path = f"examples/{name.replace('-', '_')}/{file}"
            contents[folder / file] = _read(client, ref, path)
    for target, content in contents.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return list(contents)


def _read(client: httpx.Client, ref: str, path: str) -> bytes:
    """Read one file from GitHub, or say why it cannot be read."""
    url = _RAW_URL.format(ref=ref, path=path)
    try:
        answer = client.get(url)
    except httpx.HTTPError as error:
        raise ValueError(
            f"{url} cannot be reached: {str(error) or type(error).__name__}"
        ) from None
    if answer.status_code == httpx.codes.NOT_FOUND:
        hint = "" if ref == "main" else ". Try --ref main"
        raise ValueError(f"{url} does not exist{hint}")
    if not answer.is_success:
        raise ValueError(f"{url} answered with {answer.status_code}. Try again later")
    return answer.content
