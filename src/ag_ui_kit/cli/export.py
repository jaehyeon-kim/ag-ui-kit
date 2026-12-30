"""`ag-ui-kit export`: writes kept conversations as Markdown or JSON files."""

from pathlib import Path
from typing import Annotated, cast

import typer

from ag_ui_kit.cli._common import refuse, show, show_line
from ag_ui_kit.client.errors import AgUiKitError, StoreError
from ag_ui_kit.client.export import Form, export_chat, save_new
from ag_ui_kit.client.store import ConversationStore

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# Write each conversation as a Markdown file into this folder[/dim]\n
  $ [bold cyan]ag-ui-kit export chats.db[/bold cyan]\n\n
  [dim]# Write those of one user as JSON into another folder[/dim]\n
  $ [bold cyan]ag-ui-kit export chats.db --user ann --format json --output saved[/bold cyan]
"""


def register(app: typer.Typer) -> None:
    """Add the `export` command to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.command("export", rich_help_panel="Chat", epilog=_EPILOG)(_export)


def _export(
    file: Annotated[
        Path,
        typer.Argument(help="SQLite file that a chat keeps its conversations in."),
    ],
    user: Annotated[
        str | None,
        typer.Option(help="Only the conversations of this user."),
    ] = None,
    conversation: Annotated[
        str | None,
        typer.Option(help="Only the conversation with this id."),
    ] = None,
    form: Annotated[
        str,
        typer.Option("--format", help="markdown to read them, or json for a program."),
    ] = "markdown",
    output: Annotated[
        Path,
        typer.Option(help="Folder for the files. It is created when it is not there."),
    ] = Path(),
) -> None:
    """Write the conversations in FILE as one file each.

    A password that a user typed into a card is not in them, because the
    chat keeps none. A file that is there already stays. FILE is brought up
    to date first, and an older version of ag-ui-kit cannot open it then.
    """
    if form not in ("markdown", "json"):
        refuse(f"--format is {form!r}. Use markdown or json")
    if not file.is_file():
        # The store would create it
        refuse(f"{file} is not a file")
    count, damaged = 0, 0
    try:
        store = ConversationStore(file)
        output.mkdir(parents=True, exist_ok=True)
        for name in store.users() if user is None else [user]:
            for entry in store.list_conversations(name):
                if conversation not in (None, entry.id):
                    continue
                try:
                    found = store.load(name, entry.id)
                    assert found is not None, "a kept conversation has a revision"
                    export = export_chat(entry, found[1], cast(Form, form), user=name)
                except StoreError as error:
                    # The others can still be read
                    show(f"Error: {entry.id}: {error}", to_error=True)
                    damaged += 1
                    continue
                path = save_new(export.name, export.text, output)
                show_line(f"{path}: {entry.title}")
                count += 1
    except (AgUiKitError, OSError) as error:
        refuse(str(error))
    if not count and not damaged:
        refuse(f"{file} has no such conversation")
    show_line(f"Wrote {count} conversation(s).")
    if damaged:
        raise typer.Exit(code=1)
