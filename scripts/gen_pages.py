"""Generates the documentation pages that must match what ag-ui-kit runs.

mkdocs-gen-files runs this file during every build. It writes CLI Reference from the
`--help` output of each command, and the section Widgets from the card models and their
example files, with `widget_pages.py`. None is kept in the repository, so a change to a
command or a widget shows up in the next build. It also writes the widgets as a catalog of
A2UI, at the address that its `catalogId` names.

The page builders are plain functions so the tests and the skill's generator can call them.
"""

import json
import sys
from pathlib import Path
from typing import Any
from unittest import mock

from ag_ui_kit.models import list_widgets, widget_example

# MkDocs and the tests load this file by its path, so Python does not search its folder
sys.path.insert(0, str(Path(__file__).resolve().parent))

import widget_pages

# The address of each page that moved or was removed, and the page that took its place, as a
# path from the old page's folder. Each old address gets a page that opens the new one.
MOVED_PAGES = {
    "guides/your-own-style": "../theme-and-layout/",
    "examples/shop-assistant": "../support-desk/",
    "examples/simulation-agent": "../warehouse-operations/",
    "examples/shop-operations": "../warehouse-operations/",
    "examples/local-services-agent": "../",
}


def redirect(target: str) -> str:
    """
    Write the page that sends a reader of an old address to the new one.

    Args:
        target (str): The new page, as a path from the old page's folder.

    Returns:
        str: The HTML of the page.
    """
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        "<title>This page moved</title>"
        f'<link rel="canonical" href="{target}">'
        f'<meta http-equiv="refresh" content="0; url={target}"></head>'
        f'<body><a href="{target}">This page moved here.</a></body></html>\n'
    )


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


def cli_reference() -> str:
    """
    Write the CLI Reference page from the help of each command.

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

    pages = {"cli.md": cli_reference()} | widget_pages.pages() | catalog_file()
    pages |= {f"{old}/index.html": redirect(new) for old, new in MOVED_PAGES.items()}
    for path, content in pages.items():
        with mkdocs_gen_files.open(path, "w") as file:
            file.write(content)


# mkdocs-gen-files runs this file with runpy, which names it "<run_path>".
if __name__ == "<run_path>":
    _write_site_files()
