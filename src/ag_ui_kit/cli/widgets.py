"""`ag-ui-kit widgets`: the widgets of a card, and an example of each."""

import json
from typing import Annotated

import typer
from pydantic import BaseModel, Field

from ag_ui_kit.cli._common import JsonOption, refuse, show, show_document
from ag_ui_kit.models import WidgetField, WidgetInfo, list_widgets, widget_example

# The examples --help prints after the options
_EPILOG = """
[bold underline]Examples:[/bold underline]\n
  [dim]# List the widgets[/dim]\n
  $ [bold cyan]ag-ui-kit widgets[/bold cyan]\n\n
  [dim]# See a table as JSON and as Python code[/dim]\n
  $ [bold cyan]ag-ui-kit widgets table[/bold cyan]
"""


class WidgetList(BaseModel):
    """The document of `ag-ui-kit widgets --json` and of the MCP tool `list_widgets`."""

    widgets: list[WidgetInfo] = Field(description="The widgets a card can hold")


def register(app: typer.Typer) -> None:
    """Add the `widgets` command to the app.

    Args:
        app: The `ag-ui-kit` Typer app.
    """
    app.command("widgets", rich_help_panel="Build and Check", epilog=_EPILOG)(_widgets)


def _widgets(
    name: Annotated[
        str | None,
        typer.Argument(
            help="A widget, such as table. Without it, every widget is listed.",
            metavar="[NAME]",
            show_default=False,
        ),
    ] = None,
    as_json: JsonOption = False,
) -> None:
    """List the widgets of a card, or show NAME with its fields and an example.

    The fields of what a field holds, such as the options of a list,
    follow. The example is a valid payload as JSON, and the Python code
    that builds it. With --json, the list holds the fields of every widget,
    and NAME gives its example.
    """
    if name is None:
        found = WidgetList(widgets=list_widgets())
        if as_json:
            show_document(found)
            return
        width = max(len(widget.name) for widget in found.widgets)
        for widget in found.widgets:
            show(f"{widget.name:<{width}}  {widget.description}")
        return
    try:
        example = widget_example(name)
    except ValueError as error:
        refuse(str(error))
    if as_json:
        show_document(example)
        return
    (widget,) = [widget for widget in list_widgets() if widget.name == name]
    show(f"{widget.name}: {widget.description}\n\nFields:")
    _show_fields(widget.fields)
    for part in widget.parts:
        show(f"\n{part.class_name}: {part.description}")
        _show_fields(part.fields)
    show(f"\nJSON:\n{json.dumps(example.payload, indent=2, ensure_ascii=False)}")
    show(f"\nPython:\n{example.code}")


def _show_fields(fields: list[WidgetField]) -> None:
    """Print one line for each field."""
    for field in fields:
        kind = " | ".join(field.allowed) or field.type
        default = (
            "required" if field.required else f"default {json.dumps(field.default)}"
        )
        show(f"  {field.name} ({kind}, {default}): {field.description}")
