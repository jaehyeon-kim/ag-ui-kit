"""Draws the widgets that show data and the state of work."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, ClassVar

from rich.console import Console, ConsoleOptions, RenderableType, RenderResult
from rich.style import Style
from rich.text import Text as RichText
from textual.binding import Binding, BindingType
from textual.containers import HorizontalGroup, ItemGrid, VerticalGroup
from textual.widget import Widget
from textual.widgets import ProgressBar, Sparkline, Static
from textual.widgets import Tree as TextualTree
from textual.widgets.tree import TreeNode

from ag_ui_kit import models
from ag_ui_kit.client.labels import Labels, fill
from ag_ui_kit.terminal.cards.base import SIGNS, Draw, Drawing, as_shown, muted
from ag_ui_kit.terminal.rows import CardTable, colors, rich_text
from ag_ui_kit.terminal.text import content

_TASK_SIGNS = {
    "waiting": ("○", "muted"),
    "running": ("◐", "info"),
    "done": ("✓", "success"),
    "failed": ("✕", "danger"),
    "skipped": ("–", "muted"),
}

_EVENT_SIGNS = {**SIGNS, "normal": "● ", "muted": "○ "}


class TablePages(VerticalGroup, can_focus=True):
    """A table that shows some rows at a time."""

    def __init__(self, table: models.Table, size: int, labels: Labels) -> None:
        """
        Show the first rows.

        Args:
            table (models.Table): The widget of the card.
            size (int): The number of rows on a page.
            labels (Labels): The texts of the interface.
        """
        self._table, self._count, self._labels = table, size, labels
        self._first = 0
        self._rows = CardTable(self._page())
        self._line = Static(classes="card-pages")
        super().__init__(self._rows, self._line)
        self._bindings.bind("left,pageup", "turn(-1)", labels.earlier_rows)
        self._bindings.bind("right,pagedown", "turn(1)", labels.later_rows)
        self._say()

    def _page(self) -> models.Table:
        last = self._first + self._count
        rows = self._table.rows[self._first : last]
        return self._table.model_copy(update={"rows": rows})

    def _say(self) -> None:
        count = len(self._table.rows)
        text = fill(
            self._labels.rows_shown,
            first=str(self._first + 1),
            last=str(min(self._first + self._count, count)),
            count=str(count),
        )
        earlier = "◂" if self._first else " "
        later = "▸" if self._first + self._count < count else " "
        self._line.update(content(f"{earlier} {text} {later}"))

    def action_turn(self, way: int) -> None:
        """
        Go to the earlier or the later rows.

        Args:
            way (int): -1 for the earlier ones, 1 for the later ones.
        """
        first = self._first + way * self._count
        if 0 <= first < len(self._table.rows):
            self._first = first
            self._rows.show(self._page())
            self._say()


def _table(widget: models.Table, drawing: Drawing) -> Widget:
    lines: list[Widget] = []
    if widget.page_size is not None and len(widget.rows) > widget.page_size:
        lines.append(TablePages(widget, widget.page_size, drawing.labels))
    else:
        lines.append(CardTable(widget))
    if not widget.rows:
        lines.append(muted(drawing.labels.no_rows))
    if widget.caption:
        lines.append(muted(widget.caption))
    return VerticalGroup(*lines)


def _metrics(widget: models.Metrics, drawing: Drawing) -> Widget:
    """Each figure with its change and its trend, as many beside each other as fit."""
    figures = [_metric(item) for item in widget.items]
    return ItemGrid(*figures, min_column_width=22, regular=False, classes="card-grid")


def _metric(item: models.Metric) -> Widget:
    look = {None: "muted", True: "success", False: "danger"}[item.is_good]
    value = content(as_shown(item.value)).stylize("bold")
    if item.unit:
        value += content(f" {item.unit}")
    lines: list[Widget] = [muted(item.label), Static(value)]
    if item.change is not None:
        sign = {"up": "↑ ", "down": "↓ ", None: ""}[item.way]
        change = as_shown(item.change).strip().lstrip("+-−")
        lines.append(Static(content(f"{sign}{change}"), classes=f"card-text -{look}"))
    trend = [float(value) for value in item.trend if value is not None]
    if trend:
        lines.append(Sparkline(trend, classes=f"-{look}"))
    return VerticalGroup(*lines, classes="card-metric")


def _progress(widget: models.Progress, drawing: Drawing) -> Widget:
    share = min(widget.value / widget.max, 1)
    text = f"{round(share * 100)} %" if widget.text is None else widget.text
    # Without the time that is left, because nobody knows when the work started
    bar = ProgressBar(total=1, show_percentage=False, show_eta=False)
    bar.update(progress=share)
    name = Static(content(f"{SIGNS[widget.style]}{widget.label}"), classes="card-name")
    line = HorizontalGroup(name, muted(text).add_class("card-beside"))
    return VerticalGroup(line, bar, classes=f"card-progress -{widget.style}")


def _tasks(widget: models.Tasks, drawing: Drawing) -> Widget:
    done = sum(item.status == "done" for item in widget.items)
    count = fill(
        drawing.labels.tasks_done, done=str(done), count=str(len(widget.items))
    )
    rows = [
        (*_TASK_SIGNS[item.status], item.title, "", item.text or "")
        for item in widget.items
    ]
    return VerticalGroup(muted(count), _Events(rows, has_rule=False))


def _timeline(widget: models.Timeline, drawing: Drawing) -> Widget:
    rows = [
        (
            _EVENT_SIGNS[event.style].strip(),
            "info" if event.style == "normal" else event.style,
            event.title,
            event.time or "",
            event.text or "",
        )
        for event in widget.events
    ]
    return _Events(rows, has_rule=True)


class _Events(Static):
    """Entries below each other, each behind its sign."""

    COMPONENT_CLASSES: ClassVar[set[str]] = {
        "events--info",
        "events--muted",
        "events--success",
        "events--warning",
        "events--danger",
        "events--rule",
    }
    DEFAULT_CSS = """
    _Events {
        height: auto;
        & > .events--info { color: $text-primary; }
        & > .events--muted { color: $text-muted; }
        & > .events--success { color: $text-success; }
        & > .events--warning { color: $text-warning; }
        & > .events--danger { color: $text-error; }
        & > .events--rule { color: $text-muted; }
    }
    """

    def __init__(
        self, rows: Sequence[tuple[str, str, str, str, str]], *, has_rule: bool
    ) -> None:
        """
        Prepare the entries.

        Args:
            rows (Sequence[tuple[str, str, str, str, str]]): The sign, its style, the title, the
                time before it and the text below.
            has_rule (bool): Whether a line joins the signs.
        """
        super().__init__()
        self._rows, self._has_rule = rows, has_rule

    def render(self) -> RenderableType:
        """
        Draw the entries.

        Returns:
            RenderableType: What Rich draws in the width that the card has.
        """
        styles = colors(self, "events")
        return _EventLines(self._rows, styles, self._has_rule)


class _EventLines:
    """The lines of the entries, whose texts wrap beside the rule."""

    def __init__(
        self,
        rows: Sequence[tuple[str, str, str, str, str]],
        styles: dict[str, Style],
        has_rule: bool,
    ) -> None:
        self._rows, self._styles, self._has_rule = rows, styles, has_rule

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> RenderResult:
        room = max(options.max_width - 2, 8)
        lines = []
        for number, (sign, style, title, time, text) in enumerate(self._rows):
            head = RichText()
            if time:
                head.append(f"{rich_text(time).plain}  ", self._styles["muted"])
            head.append(rich_text(title).plain, Style(bold=self._has_rule))
            below = rich_text(text)
            below.stylize(self._styles["muted"])
            wrapped = [*head.wrap(console, room)]
            if text:
                wrapped += below.wrap(console, room)
            is_last = number == len(self._rows) - 1
            for place, part in enumerate(wrapped):
                start = RichText("  ")
                if not place:
                    start = RichText(f"{sign} ", self._styles[style])
                elif self._has_rule and not is_last:
                    start = RichText("│ ", self._styles["rule"])
                lines.append(RichText.assemble(start, part))
        yield RichText("\n").join(lines)


class CardTree(TextualTree[None]):
    """Entries that open to those below them."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("right", "open_entry", show=False),
        Binding("left", "close_entry", show=False),
    ]

    def __init__(self, tree: models.Tree) -> None:
        """
        Draw the entries.

        Args:
            tree (models.Tree): The widget of the card.
        """
        super().__init__(RichText(""))
        self.show_root = False
        self.guide_depth = 3
        for node in tree.nodes:
            self._add(self.root, node)
        self.root.expand()

    def _add(self, above: TreeNode[None], node: models.TreeNode) -> None:
        label = RichText(" ".join(rich_text(node.label).plain.split()))
        if node.value is not None:
            value = " ".join(rich_text(as_shown(node.value)).plain.split())
            label.append(f"  {value}", Style(dim=True))
        if not node.nodes:
            above.add_leaf(label)
            return
        entry = above.add(label, expand=node.open)
        for inner in node.nodes:
            self._add(entry, inner)

    def action_open_entry(self) -> None:
        """Open the entry under the cursor."""
        if self.cursor_node is not None:
            self.cursor_node.expand()

    def action_close_entry(self) -> None:
        """Close the entry under the cursor, or go to the one above it."""
        node = self.cursor_node
        if node is None:
            return
        if node.is_expanded and node.children:
            node.collapse()
        elif node.parent is not None and node.parent is not self.root:
            self.move_cursor(node.parent)


def _tree(widget: models.Tree, drawing: Drawing) -> Widget:
    return CardTree(widget)


def _diagram(widget: models.Diagram, drawing: Drawing) -> Widget:
    return Static(content("\n".join(widget.lines(SIGNS))))


DRAW: dict[type[Any], Draw] = {
    models.Table: _table,
    models.Metrics: _metrics,
    models.Progress: _progress,
    models.Tasks: _tasks,
    models.Timeline: _timeline,
    models.Tree: _tree,
    models.Diagram: _diagram,
}
