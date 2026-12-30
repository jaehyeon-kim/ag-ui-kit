"""Writes the section Widgets of the docs from the card models and their example files.

Each widget has one file in `docs/snippets/widgets/`, which a reader can run. Its docstring
says when to use the widget, and a paragraph each for `Keyboard:` and `Terminal:`. Each
example is a section of the file, with a comment above it that holds its heading and what it
shows. A section has the name of the setting that it shows, and the first one, `example`, is
the shortest code. `chart_data.py` and `form_fields.py` hold what several widgets share.

`gen_pages.py` writes the pages into the site, `still_pictures.py` takes the pictures of the
examples, and `tests/docs/test_widget_pages.py` fails when a widget or a setting has none.
"""

import ast
import importlib.util
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any

from pydantic import BaseModel

from ag_ui_kit.models import WIDGETS, Card, WidgetField, list_widgets, walk
from ag_ui_kit.models.charts import SeriesChart
from ag_ui_kit.models.forms import Box

REPO = Path(__file__).resolve().parent.parent
FOLDER = REPO / "docs" / "snippets" / "widgets"
SECTION = "components/widgets"
"""The folder of the pages in the site."""

PICTURES = "assets/widgets"
WIDTH = 640
"""The width of a picture on a page, in pixels."""

GROUPS = {
    "text": ("Text", "Titles, paragraphs, values, messages and code."),
    "charts": (
        "Charts",
        (
            "Numbers as a picture. [Chart Data](chart-data.md) holds what the charts "
            "share."
        ),
    ),
    "data": ("Data", "Tables, figures, and how far a piece of work has come."),
    "layout": ("Layout", "Widgets that divide a card, three of which hold others."),
    "forms": (
        "Forms",
        (
            "Buttons, lists and boxes. [Form Fields](form-fields.md) holds what the "
            "boxes share, and when a button sends them."
        ),
    ),
    "media": ("Media and Links", "Pictures, films, sounds, links and maps."),
}
"""The title of each group and what it holds, by the module of its models."""

_START = re.compile(r"# --8<-- \[start:([\w]+)\]")
_CLASSES = {widget.__name__: widget for widget in WIDGETS}


@dataclass(frozen=True)
class Example:
    """One section of an example file."""

    name: str
    """The name of the section, which is the setting that it shows."""
    title: str
    text: str
    code: str
    card: Card
    box: Box | None
    """The box, when the example is one box alone."""


@dataclass(frozen=True)
class ExampleFile:
    """The examples of one widget, or those that several share."""

    path: Path
    use: str
    keyboard: str
    terminal: str
    examples: tuple[Example, ...]
    module: ModuleType

    @property
    def stem(self) -> str:
        """The start of the names of its pictures."""
        return self.path.stem.removesuffix("_widget")


# ----------------------------------------------------------------------- Example files


def _load(path: Path) -> ModuleType:
    """Import an example file without opening its examples."""
    spec = importlib.util.spec_from_file_location(f"example_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sections(source: str) -> Iterator[tuple[str, str, str]]:
    """Find each section, as its name, the comment above it and its code."""
    lines = source.splitlines()
    for number, line in enumerate(lines):
        if not (start := _START.match(line)):
            continue
        above = number
        while lines[above - 1].startswith("#"):
            above -= 1
        end = lines.index(f"# --8<-- [end:{start[1]}]")
        comment = " ".join(one.removeprefix("# ") for one in lines[above:number])
        yield start[1], comment, "\n".join(lines[number + 1 : end])


def _drawn(code: str, module: ModuleType) -> Any:
    """Return the widget or the card that a section makes, which is its last one."""
    found = None
    for part in ast.parse(code).body:
        if isinstance(part, ast.Assign) and isinstance(part.targets[0], ast.Name):
            value = getattr(module, part.targets[0].id)
            if isinstance(value, (Card, *WIDGETS)):
                found = value
    if found is None:
        raise ValueError(f"{module.__name__} has a section without a widget: {code}")
    return found


def read_file(path: Path) -> ExampleFile:
    """
    Read an example file.

    Args:
        path (Path): The file.

    Returns:
        ExampleFile: Its examples and its texts.
    """
    module = _load(path)
    words = {"": "", "Keyboard": "", "Terminal": ""}
    for paragraph in (module.__doc__ or "").strip().split("\n\n"):
        name, colon, rest = paragraph.partition(": ")
        if colon and name in words:
            words[name] = rest
        else:
            words[""] += f"\n\n{paragraph}"
    examples = []
    for name, comment, code in _sections(path.read_text(encoding="utf-8")):
        title, _, text = comment.partition(": ")
        value = _drawn(code, module)
        examples.append(
            Example(
                name=name,
                title=title,
                text=text,
                code=code,
                card=value if isinstance(value, Card) else Card(widgets=[value]),
                box=value if isinstance(value, Box) else None,
            )
        )
    return ExampleFile(
        path,
        words[""].strip(),
        words["Keyboard"],
        words["Terminal"],
        tuple(examples),
        module,
    )


def file_of(widget: type) -> Path:
    """
    Name the example file of a widget.

    The name ends in `_widget`, because a file `select.py` would hide the module `select` of
    Python from everything that runs beside it.

    Args:
        widget (type): The class.

    Returns:
        Path: The file.
    """
    name = widget.model_fields["type"].default  # type: ignore[attr-defined]
    return FOLDER / f"{name}_widget.py"


SHARED: dict[str, tuple[str, Path, type[BaseModel], str]] = {
    "charts": ("Chart Data", FOLDER / "chart_data.py", SeriesChart, "BarChart"),
    "forms": ("Form Fields", FOLDER / "form_fields.py", Box, "Input"),
}
"""The page of a group that holds what its widgets share: the title, the examples, the class
with the shared fields, and a widget that has them."""


def example_files() -> list[ExampleFile]:
    """
    Read every example file.

    Returns:
        list[ExampleFile]: The files of the widgets, then the shared ones.
    """
    paths = [file_of(widget) for widget in WIDGETS]
    return [read_file(path) for path in [*paths, *(s[1] for s in SHARED.values())]]


# ------------------------------------------------------------------------------- Pages


def group_of(widget: type) -> str:
    """
    Name the group of a widget.

    Args:
        widget (type): The class.

    Returns:
        str: A key of `GROUPS`.
    """
    return widget.__module__.rpartition(".")[2]


def slug(title: str) -> str:
    """
    Write a name as a part of an address.

    Args:
        title (str): A class such as `BarChart`, or a title such as `Chart Data`.

    Returns:
        str: Such as `bar-chart`.
    """
    return re.sub(r"(?<=[a-z])(?=[A-Z])| ", "-", title).lower()


def _page_of(widget: type) -> str:
    return f"{group_of(widget)}/{slug(widget.__name__)}.md"


def _linked(text: str, own: str) -> str:
    """Link the first mention of each other widget to its page."""
    seen = {own}

    def link(found: re.Match[str]) -> str:
        name = found[1]
        if name in seen or name not in _CLASSES:
            return found[0]
        seen.add(name)
        return f"[`{name}`](../{_page_of(_CLASSES[name])})"

    return re.sub(r"(?<!\[)`(\w+)`(?!\])", link, text)


def default(value: object) -> str:
    """
    Write a value as Python does, with double quotes around a text.

    Args:
        value (object): A default, or an answer of a box.

    Returns:
        str: The code.
    """
    if isinstance(value, dict):
        return (
            f"{{{', '.join(f'{default(k)}: {default(v)}' for k, v in value.items())}}}"
        )
    if isinstance(value, list):
        return f"[{', '.join(default(one) for one in value)}]"
    return (
        json.dumps(value, ensure_ascii=False) if isinstance(value, str) else repr(value)
    )


def fields_table(fields: list[WidgetField]) -> list[str]:
    """
    Write the table of the fields, or a sentence when there are none.

    Args:
        fields (list[WidgetField]): The fields.

    Returns:
        list[str]: The lines.
    """
    if not fields:
        return ["It has no fields."]
    lines = ["| Field | Type | Default | Description |", "|---|---|---|---|"]
    for field in fields:
        # A | inside a table cell is read as the end of the cell on GitHub
        kind = field.type.replace(" | ", " or ")
        value = "required" if field.required else f"`{default(field.default)}`"
        text = field.description
        if field.allowed:
            text += f": {', '.join(f'`{value}`' for value in field.allowed)}"
        lines.append(f"| `{field.name}` | `{kind}` | {value} | {text} |")
    return lines


def _alt(owner: str, example: Example, about: str) -> str:
    """Say what a picture shows, as plain words."""
    plain = re.sub(r"\[([^\]]+)\]\([^)]+\)|`", r"\1", example.text or about)
    first = re.split(r"(?<=\.)\s", plain, maxsplit=1)[0]
    name = f"{owner}, {example.title.lower()}" if example.title else owner
    return f"{name}: {first}".replace("[", "").replace("]", "")


def pictures(stem: str, example: Example, alt: str, up: str = "../../..") -> list[str]:
    """
    Show an example in the browser, light or dark as the page is, and in the terminal.

    Args:
        stem (str): The start of the names of the pictures.
        example (Example): The example.
        alt (str): What it shows.
        up (str): The way from the page to the root of the site.

    Returns:
        list[str]: The lines.
    """
    start = f"{up}/{PICTURES}/{stem}-{example.name}"
    size = f'{{ width="{WIDTH}" loading=lazy }}'
    return [
        '=== "Web"',
        "",
        f"    ![{alt}]({start}-light.png#only-light){size}",
        f"    ![{alt}]({start}-dark.png#only-dark){size}",
        "",
        '=== "Terminal"',
        "",
        f"    ![{alt} In a terminal.]({start}-terminal.png){size}",
    ]


def _shown(file: ExampleFile, owner: str, about: str) -> list[str]:
    """Write each example with its heading, its pictures and its code."""
    lines = []
    for example in file.examples:
        if example.name != "example":
            lines += ["", f"## {example.title}", "", _linked(example.text, owner)]
        name = f"{file.path.relative_to(REPO)}:{example.name}"
        lines += ["", *pictures(file.stem, example, _alt(owner, example, about))]
        lines += ["", f'```python title="{name}"', example.code, "```"]
    return lines


def _answers(file: ExampleFile) -> list[str]:
    """Write what a button sends for the examples of a box."""
    box = file.examples[0].box
    if box is None:
        return []
    typed = getattr(file.module, "typed", None)
    rows = []
    for example in file.examples:
        shown = example.box
        # Only a switch such as `multiple` changes the type of the answer
        is_switch = type(getattr(shown, example.name, None)) is bool
        if shown is None or not (example.name == "example" or is_switch):
            continue
        given = typed if typed is not None else getattr(shown, "value", None)
        answer = default({shown.id: shown.answer(given)})
        name = "The first example" if example.name == "example" else example.title
        rows.append(f"| {name} | `{answer}` |")
    empty = default(box.answer(None))
    lines = [
        "",
        "## What a Button Sends",
        "",
        (
            "A button of the same card sends the answer under the `id` of the box, in "
            "`interaction.values`. [Form Fields](form-fields.md) shows when it is sent."
        ),
        "",
        "| Example | Answer |",
        "|---|---|",
        *rows,
    ]
    if "value" in type(box).model_fields or typed:
        lines += ["", f"Without an answer of the user, it is `{empty}`."]
    return lines


def _as_json(value: Any) -> Any:
    """Write a widget as a card in JSON holds it, with its type and without the defaults."""
    if isinstance(value, BaseModel):
        names = [
            name
            for name in type(value).model_fields
            if name == "type" or name in value.model_fields_set
        ]
        names.sort(key="type".__ne__)
        return {name: _as_json(getattr(value, name)) for name in names}
    if isinstance(value, list):
        return [_as_json(one) for one in value]
    return value


def _divided(lines: list[str]) -> str:
    """Join the lines of a page, with a line between its sections."""
    found: list[str] = []
    in_code = False
    for line in "\n".join(lines).splitlines():
        in_code ^= line.lstrip().startswith("```")
        if line.startswith("## ") and not in_code:
            found += ["---", ""]
        found.append(line)
    return "\n".join(found) + "\n"


def _run(file: ExampleFile) -> list[str]:
    """Say how a reader opens the examples."""
    path = file.path.relative_to(REPO)
    address = f"https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/{path}"
    command = f"uv run --all-extras python {path}"
    return [
        "",
        "## Runnable Example",
        "",
        (
            f"[`{path}`]({address}) holds every example of this page and takes the channel to "
            "open:"
        ),
        "",
        "```bash",
        f"{command} web",
        f"{command} terminal",
        "```",
    ]


def widget_page(widget: type) -> str:
    """
    Write the page of a widget.

    Args:
        widget (type): The class.

    Returns:
        str: The Markdown.
    """
    file = read_file(file_of(widget))
    info = next(one for one in list_widgets() if one.class_name == widget.__name__)
    name = info.class_name
    lines = [f"# {name}", "", f"{info.description} {_linked(file.use, name)}"]
    lines += [*_shown(file, name, info.description), *_answers(file)]
    lines += ["", "## Fields", ""]
    shared = SHARED.get(group_of(widget))
    if shared and issubclass(widget, shared[2]):
        title = shared[0]
        lines += [f"[{title}]({slug(title)}.md) shows the shared fields.", ""]
    lines += fields_table(info.fields)
    for part in info.parts:
        lines += ["", f"**`{part.class_name}`:** {part.description}", ""]
        lines += fields_table(part.fields)
    card = file.examples[0].card
    shown = next(
        place.widget for place in walk(card.widgets) if type(place.widget) is widget
    )
    payload = json.dumps(_as_json(shown), indent=2, ensure_ascii=False)
    lines += ["", '??? note "The first example as JSON"', "", "    ```json"]
    lines += [f"    {line}" for line in payload.splitlines()]
    lines += ["    ```", "", "## Keyboard", "", file.keyboard]
    lines += ["", "## In the Terminal", "", _linked(file.terminal, name), *_run(file)]
    return _divided(lines)


def shared_page(group: str) -> str:
    """
    Write the page that holds what the widgets of a group share.

    Args:
        group (str): A key of `SHARED`.

    Returns:
        str: The Markdown.
    """
    title, path, base, holder = SHARED[group]
    file = read_file(path)
    info = next(one for one in list_widgets() if one.class_name == holder)
    lines = [f"# {title}", "", _linked(file.use, "")]
    lines += _shown(file, title, "What the widgets of this group share.")
    if group == "forms":
        answers = {
            place.widget.id: place.widget.answer(dict(place.widget)["value"])
            for place in walk(file.examples[0].card.widgets)
            if isinstance(place.widget, Box)
        }
        lines += [
            "",
            "## What a Button Sends",
            "",
            (
                "A click sends the answers of all boxes of the card by their ids, also of "
                "those in a closed tab. A function in `actions` gets them as `interaction.values`, see "
                "[Button Clicks](../../../guides/results-and-interfaces/cards-and-widgets.md#what-a-button-does). "
                f"The first example sends `{default(answers)}`."
            ),
        ]
    fields = [field for field in info.fields if field.name in base.model_fields]
    lines += ["", "## Fields", "", *fields_table(fields)]
    if group == "charts":
        for part in info.parts:
            lines += ["", f"**`{part.class_name}`:** {part.description}", ""]
            lines += fields_table(part.fields)
    return _divided([*lines, *_run(file)])


def group_page(group: str) -> str:
    """
    Write the overview of a group, with a picture of every widget.

    Args:
        group (str): A key of `GROUPS`.

    Returns:
        str: The Markdown.
    """
    title, about = GROUPS[group]
    lines = [f"# {title}", "", about, "", '<div class="grid cards" markdown>', ""]
    for info, widget in zip(list_widgets(), WIDGETS, strict=True):
        if group_of(widget) != group:
            continue
        page = f"{slug(info.class_name)}.md"
        start = f"../../../{PICTURES}/{info.name}-example"
        alt = f"{info.class_name}: {info.description}"
        lines += [
            f"- **[{info.class_name}]({page})**",
            "",
            f"    {info.description}",
            "",
            f"    ![{alt}]({start}-light.png#only-light){{ loading=lazy }}",
            f"    ![{alt}]({start}-dark.png#only-dark){{ loading=lazy }}",
            "",
        ]
    return "\n".join([*lines, "</div>"]) + "\n"


def index_page() -> str:
    """
    Write the overview of all widgets.

    Until 0.4.0, one page held all widgets. Each entry has the id of its heading there, and
    `docs/javascripts/moved-headings.js` opens the page behind it.

    Returns:
        str: The Markdown.
    """
    lines = [
        "# Widgets",
        "",
        (
            "A widget is a part of a card, such as a table, a chart or a button. Each one is a "
            "Pydantic model that is imported from `ag_ui_kit`, and the web and the terminal both "
            "draw it. A `Card` takes a list of widgets, and a card function returns the card, see "
            "[Cards and Widgets](../../guides/results-and-interfaces/cards-and-widgets.md). "
            "[`ag-ui-kit widgets`](../../cli/widgets.md) prints this list, and "
            "`ag-ui-kit widgets NAME` the fields of one widget. "
            "[Chat](../chat.md) shows the parts of a chat around the cards."
        ),
    ]
    for group, (title, _) in GROUPS.items():
        lines += ["", f"## [{title}]({group}/index.md) {{ #{group}-widgets }}", ""]
        for info, widget in zip(list_widgets(), WIDGETS, strict=True):
            if group_of(widget) == group:
                name = info.class_name
                mark = f"{{ #{name.lower()} .moved }}"
                lines.append(
                    f"- [`{name}`]({_page_of(widget)}){mark}: {info.description}"
                )
        if group in SHARED:
            shared = SHARED[group][0]
            lines.append(
                f"- [{shared}]({group}/{slug(shared)}.md): what several widgets of "
                "this group share"
            )
    return "\n".join(lines) + "\n"


@cache
def pages() -> dict[str, str]:
    """
    Write every page of the section.

    Returns:
        dict[str, str]: The Markdown, by the path in the site.
    """
    found = {f"{SECTION}/index.md": index_page()}
    for group in GROUPS:
        found[f"{SECTION}/{group}/index.md"] = group_page(group)
        if group in SHARED:
            found[f"{SECTION}/{group}/{slug(SHARED[group][0])}.md"] = shared_page(group)
    for widget in WIDGETS:
        found[f"{SECTION}/{_page_of(widget)}"] = widget_page(widget)
    return found
