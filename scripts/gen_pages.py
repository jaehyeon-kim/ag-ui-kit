"""Generates the documentation pages that must match what ag-ui-kit runs.

mkdocs-gen-files runs this file during every build. It writes CLI Reference from the
`--help` output of each command, and Widgets from the card models. None is kept in the
repository, so a change to a command or a widget shows up in the next build. It also writes
the widgets as a catalog of A2UI, at the address that its `catalogId` names.

The page builders are plain functions so the tests and the skill's generator can call them.
"""

import asyncio
import json
import re
from unittest import mock

from ag_ui_kit.models import WIDGETS, Card, WidgetField, list_widgets, widget_example

# The address of each page that moved or was removed, and the page that took its place, as a
# path from the old page's folder. Each old address gets a page that opens the new one.
MOVED_PAGES: dict[str, str] = {}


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
        list[str]: The names, in the order of the help.
    """
    from ag_ui_kit.cli import app

    return [
        command.name or command.callback.__name__  # type: ignore[union-attr]
        for command in app.registered_commands
        if not command.hidden
    ]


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
        args = [name, "--help"] if name else ["--help"]
        lines += ["", f"## {command}", "", "```text", _help_text(args), "```"]
    return "\n".join(lines) + "\n"


def _default(value: object) -> str:
    """A default as Python writes it, with double quotes around a text."""
    return json.dumps(value) if isinstance(value, str) else repr(value)


def _fields_table(fields: list[WidgetField]) -> list[str]:
    """The table of the fields, or a sentence when there are none."""
    if not fields:
        return ["It has no fields."]
    lines = ["| Field | Type | Default | Description |", "|---|---|---|---|"]
    for field in fields:
        # A | inside a table cell is read as the end of the cell on GitHub
        kind = field.type.replace(" | ", " or ")
        default = "required" if field.required else f"`{_default(field.default)}`"
        text = field.description
        if field.allowed:
            text += f": {', '.join(f'`{value}`' for value in field.allowed)}"
        lines.append(f"| `{field.name}` | `{kind}` | {default} | {text} |")
    return lines


def widgets_reference(pictures: bool = False) -> str:
    """
    Write the Widgets page from the card models.

    Args:
        pictures (bool): Show each example as the terminal and the web page draw it. The
            skill's copy of the page has none.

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
        lines += _fields_table(widget.fields)
        for part in widget.parts:
            lines += ["", f"**`{part.class_name}`:** {part.description}", ""]
            lines += _fields_table(part.fields)
        lines += ["", "```python", example.code, "```", ""]
        payload = json.dumps(example.payload, indent=2)
        lines += ["```json", payload, "```"]
        if pictures:
            name = f"The example of {widget.class_name}"
            lines += [
                "",
                "In a web page:",
                "",
                f"![{name} in a web page](assets/widgets/{widget.name}-web.png)",
                "",
                "In a terminal:",
                "",
                f"![{name} in a terminal](assets/widgets/{widget.name}-terminal.svg)",
            ]
    return "\n".join(lines) + "\n"


async def _terminal_picture(title: str, card: Card) -> str:
    """Draw a card in a Textual app without a terminal, and return its screen as SVG."""
    from textual.app import App, ComposeResult

    from ag_ui_kit.terminal import draw_card

    class Picture(App[None]):
        TITLE = title
        CSS = "Screen { padding: 1 2; }"

        def compose(self) -> ComposeResult:
            yield draw_card(card)

    app = Picture()
    async with app.run_test(size=(64, 40)) as pilot:
        await pilot.pause()
        height = app.query_one(".card").region.height
    app = Picture()
    async with app.run_test(size=(64, height + 2)) as pilot:
        app.screen.set_focus(None)
        await pilot.pause()
        return app.export_screenshot(simplify=True)


def terminal_pictures() -> dict[str, str]:
    """
    Draw the example of each widget as the terminal shows it.

    Returns:
        dict[str, str]: An SVG picture for each file name.
    """
    pictures = {}
    for widget in WIDGETS:
        example = widget_example(str(widget.model_fields["type"].default))
        card = Card.model_validate({"widgets": [example.payload]})
        svg = asyncio.run(_terminal_picture(widget.__name__, card))
        # Rich numbers its CSS classes with a random id, which would change every build
        pictures[f"{example.name}-terminal.svg"] = re.sub(
            r"terminal-\d+", f"terminal-{example.name}", svg
        )
    return pictures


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

    pages = {"cli.md": cli_reference(), "widgets.md": widgets_reference(pictures=True)}
    pages |= {f"assets/widgets/{k}": svg for k, svg in terminal_pictures().items()}
    pages |= catalog_file()
    pages |= {f"{old}/index.html": redirect(new) for old, new in MOVED_PAGES.items()}
    for path, content in pages.items():
        with mkdocs_gen_files.open(path, "w") as file:
            file.write(content)


# mkdocs-gen-files runs this file with runpy, which names it "<run_path>".
if __name__ == "<run_path>":
    _write_site_files()
