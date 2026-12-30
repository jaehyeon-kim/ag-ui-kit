"""Generates the documentation pages that must match what ag-ui-kit runs.

mkdocs-gen-files runs this file during every build. It writes the `--help` output of each
command into the pages of Command Line, and the section Widgets from the card models and
their example files, with `widget_pages.py`. None is kept in the repository, so a change to
a command or a widget shows up in the next build. It also writes the widgets as a catalog of
A2UI, at the address that its `catalogId` names, and with `moved_pages.py` a page at each
former address of the site.

The page builders are plain functions so the tests and the skill's generator can call them.
"""

import json
import re
import sys
from pathlib import Path
from typing import Any
from unittest import mock

from ag_ui_kit.models import list_widgets, widget_example

# MkDocs and the tests load this file by its path, so Python does not search its folder
sys.path.insert(0, str(Path(__file__).resolve().parent))

import moved_pages
import widget_pages

DOCS = Path(__file__).resolve().parent.parent / "docs"

# A line of a page in docs/cli/ that the help of the command takes the place of
_HELP = re.compile(r"(?m)^<!-- help: (ag-ui-kit(?: [a-z-]+)*) -->$")


def _help_text(args: list[str]) -> str:
    """Capture `ag-ui-kit <args>` as a user sees it, without colour codes."""
    from typer import rich_utils
    from typer.testing import CliRunner

    from ag_ui_kit.cli import app

    # GitHub Actions makes Typer force terminal output, which adds colour codes, and the
    # width otherwise follows the machine that builds.
    with mock.patch.multiple(rich_utils, FORCE_TERMINAL=False, MAX_WIDTH=76):
        result = CliRunner().invoke(app, args, prog_name="ag-ui-kit")
    if result.exit_code != 0:
        raise RuntimeError(f"ag-ui-kit {' '.join(args)} exited {result.exit_code}")
    return "\n".join(line.rstrip() for line in result.output.strip().splitlines())


def visible_commands() -> list[str]:
    """
    List the commands that `ag-ui-kit --help` shows.

    Returns:
        list[str]: The names, each group before its own commands.
    """
    from typer.main import get_command

    from ag_ui_kit.cli import app

    root: Any = get_command(app)
    names = []
    for name, command in root.commands.items():
        if not command.hidden:
            names.append(name)
            names += [f"{name} {part}" for part in getattr(command, "commands", ())]
    return names


def command_pages() -> dict[str, str]:
    """
    Write the help into the pages of Command Line.

    Returns:
        dict[str, str]: The Markdown, by the path in the site.
    """

    def text(found: re.Match[str]) -> str:
        args = [*found[1].split()[1:], "--help"]
        return f"```text\n{_help_text(args)}\n```"

    return {
        f"cli/{page.name}": _HELP.sub(text, page.read_text(encoding="utf-8"))
        for page in sorted((DOCS / "cli").glob("*.md"))
    }


def cli_reference() -> str:
    """
    Write the help of each command on one page, for the skill.

    Returns:
        str: The Markdown of the page.
    """
    lines = [
        "# CLI Reference",
        "",
        (
            "This page holds the output of `ag-ui-kit --help` and of "
            "`ag-ui-kit <command> --help`, captured when the site was built."
        ),
    ]
    for name in ["", *visible_commands()]:
        command = f"ag-ui-kit {name}".strip()
        args = [*name.split(), "--help"]
        lines += ["", f"## {command}", "", "```text", _help_text(args), "```"]
    return "\n".join(lines) + "\n"


def widgets_reference() -> str:
    """
    Write all widgets on one page from the card models, for the skill.

    Returns:
        str: The Markdown of the page.
    """
    lines = [
        "# Widgets",
        "",
        (
            "A card is a list of widgets. This page shows each widget with its fields, the "
            "Python code of an example and the same example as JSON."
        ),
    ]
    for widget in list_widgets():
        example = widget_example(widget.name)
        lines += ["", f"## {widget.class_name}", "", widget.description, ""]
        lines += widget_pages.fields_table(widget.fields)
        for part in widget.parts:
            lines += ["", f"**`{part.class_name}`:** {part.description}", ""]
            lines += widget_pages.fields_table(part.fields)
        lines += ["", "```python", example.code, "```", ""]
        payload = json.dumps(example.payload, indent=2)
        lines += ["```json", payload, "```"]
    return "\n".join(lines) + "\n"


def catalog_file() -> dict[str, str]:
    """
    Write the widgets as a catalog of A2UI.

    Returns:
        dict[str, str]: The JSON, by its path in the site.
    """
    from ag_ui_kit import Catalog

    catalog = Catalog().as_json()
    path = catalog["catalogId"].partition("/latest/")[2]
    return {path: json.dumps(catalog, indent=2) + "\n"}


def _write_site_files() -> None:
    """Write the generated pages into the site that MkDocs builds."""
    import mkdocs_gen_files

    pages = command_pages() | widget_pages.pages() | catalog_file()
    pages |= moved_pages.pages()
    for path, content in pages.items():
        with mkdocs_gen_files.open(path, "w") as file:
            file.write(content)


# mkdocs-gen-files runs this file with runpy, which names it "<run_path>".
if __name__ == "<run_path>":
    _write_site_files()
