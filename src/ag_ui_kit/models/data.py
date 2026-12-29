"""The widgets that show data and the state of work."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, ClassVar, Literal, Self

from pydantic import Field as PydanticField
from pydantic import model_validator

from ag_ui_kit.models.base import (
    BadgeStyle,
    Cell,
    Model,
    Number,
    Style,
    as_cell,
)


class Table(Model):
    """Rows of values under named columns."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "table",
        "columns": ["Order", "Customer", "Days late"],
        "rows": [[1042, "Ann Lee", 2], [1051, "Bo Chen", 1]],
        "caption": "Orders past their date",
    }

    type: Literal["table"] = "table"
    columns: list[str] = PydanticField(
        min_length=1, description="Names of the columns, in order"
    )
    rows: list[list[Cell]] = PydanticField(
        description="The rows, each with one value for each column"
    )
    caption: str | None = PydanticField(
        default=None, description="A line that says what the table holds"
    )
    badges: dict[str, BadgeStyle] = PydanticField(
        default_factory=dict,
        description="Texts of cells to show as a badge, such as a status, each with the "
        "meaning of its colour: muted, info, success, warning or danger",
    )
    page_size: int | None = PydanticField(
        default=None,
        ge=1,
        description="How many rows to show at once, with buttons for the other pages. "
        "Without it, all of them",
    )

    @model_validator(mode="after")
    def _rows_match_the_columns(self) -> Self:
        """Check the length of each row, so a missing value is not shown under a wrong name."""
        for number, row in enumerate(self.rows):
            if len(row) != len(self.columns):
                raise ValueError(
                    f"row {number} has {len(row)} values for {len(self.columns)} columns"
                )
        return self

    @classmethod
    def from_records(
        cls,
        records: Iterable[Mapping[str, Any]],
        *,
        columns: Mapping[str, str] | None = None,
        caption: str | None = None,
        badges: Mapping[str, BadgeStyle] | None = None,
        page_size: int | None = None,
    ) -> Self:
        """Build the table from a list of dictionaries, such as a tool's result.

        Args:
            records: One dictionary for each row.
            columns: The keys to show, in order, with the name of each column. Without it,
                every key of the first record is shown under its own name.
            caption: A line that says what the table holds.
            badges: Texts of cells to show as a badge, each with the meaning of its colour.
            page_size: How many rows to show at once. Without it, all of them.

        Returns:
            The table. A key that a record lacks gives an empty value, and a value that is
            not text, a number or a truth value is shown as its text.

        Raises:
            ValueError: `columns` is missing and there is no record to read the names from.
        """
        rows = list(records)
        shown = columns or ({key: key for key in rows[0]} if rows else {})
        if not shown:
            raise ValueError(
                "a table from no records needs `columns`, which name its columns"
            )
        return cls(
            columns=list(shown.values()),
            rows=[[as_cell(row.get(key)) for key in shown] for row in rows],
            caption=caption,
            badges=dict(badges or {}),
            page_size=page_size,
        )

    def is_numeric(self, column: int) -> bool:
        """Tell whether a channel aligns a column at the right, so that numbers compare.

        Args:
            column: Position of the column, from 0.

        Returns:
            True when each value of the column is a number or empty, and one is a number.
            The first column names the row, so it is never one of them.
        """
        values = [row[column] for row in self.rows if row[column] is not None]
        return (
            column > 0
            and bool(values)
            and all(
                isinstance(value, int | float) and not isinstance(value, bool)
                for value in values
            )
        )


class Metric(Model):
    """One figure of a `Metrics` widget."""

    label: str = PydanticField(description="What the figure is")
    value: str | Number | None = PydanticField(
        union_mode="left_to_right",
        description="The figure, as a number or as a text. None shows a dash",
    )
    unit: str | None = PydanticField(
        default=None, description="Unit of the figure, such as min"
    )
    change: str | Number | None = PydanticField(
        default=None,
        union_mode="left_to_right",
        description="How the figure changed, such as 3 or -12 %. A minus at the start is a "
        "fall",
    )
    better: Literal["up", "down"] | None = PydanticField(
        default=None,
        description="Whether a rise or a fall is good, which gives the change and the "
        "trend their colour",
    )
    trend: list[Number | None] = PydanticField(
        default_factory=list,
        description="Earlier numbers up to now, which make a small line. None is a gap",
    )

    @property
    def way(self) -> Literal["up", "down"] | None:
        """Whether the figure rose or fell, by its change or else by its trend."""
        if self.change is not None:
            text = str(self.change).strip()
            if text.startswith(("-", "−")):
                return "down"
            # A change of nothing has no way, and "new" has none either
            digits = text.lstrip("+").strip()
            is_zero = not digits.strip("0.,% ")
            return "up" if digits[:1].isdigit() and not is_zero else None
        known = [value for value in self.trend if value is not None]
        if not known or known[0] == known[-1]:
            return None
        return "up" if known[-1] > known[0] else "down"

    @property
    def is_good(self) -> bool | None:
        """Whether the way is the better one, None when the card does not say so."""
        if self.better is None or self.way is None:
            return None
        return self.way == self.better


class Metrics(Model):
    """A few figures side by side, each with its change."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "metrics",
        "items": [
            {
                "label": "Orders",
                "value": 1284,
                "change": "+12 %",
                "better": "up",
                "trend": [980, 1010, 1130, 1284],
            },
            {
                "label": "Wait for a packer",
                "value": 9.5,
                "unit": "min",
                "change": -2.5,
                "better": "down",
            },
        ],
    }

    type: Literal["metrics"] = "metrics"
    items: list[Metric] = PydanticField(
        min_length=1, description="The figures, in order"
    )


class Progress(Model):
    """How far one piece of work has come."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "progress",
        "label": "Import of the orders",
        "value": 340,
        "max": 500,
        "text": "340 of 500 orders",
    }

    type: Literal["progress"] = "progress"
    label: str = PydanticField(description="What the work is")
    value: Number = PydanticField(ge=0, description="How much of it is done")
    max: Number = PydanticField(
        default=100, gt=0, description="How much there is to do"
    )
    text: str | None = PydanticField(
        default=None,
        description="What stands beside the label. Without it, the share in percent",
    )
    style: Style = PydanticField(
        default="normal", description="Colour of the bar by its meaning"
    )


class Task(Model):
    """One step of a `Tasks` widget."""

    title: str = PydanticField(description="What is to do")
    status: Literal["waiting", "running", "done", "failed", "skipped"] = PydanticField(
        default="waiting", description="How far the step has come"
    )
    text: str | None = PydanticField(
        default=None, description="A smaller line below, such as the reason of a fault"
    )


class Tasks(Model):
    """The steps of a piece of work, each with its status."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "tasks",
        "items": [
            {"title": "Start Kafka", "status": "done"},
            {"title": "Start Flink", "status": "running", "text": "Waits for its port"},
            {"title": "Send the orders"},
        ],
    }

    type: Literal["tasks"] = "tasks"
    items: list[Task] = PydanticField(min_length=1, description="The steps, in order")


class TimelineEvent(Model):
    """One event of a `Timeline`."""

    title: str = PydanticField(description="What happened")
    time: str | None = PydanticField(
        default=None, description="When it happened, as the user reads it"
    )
    text: str | None = PydanticField(
        default=None, description="Plain text below the title"
    )
    style: Style = PydanticField(
        default="normal", description="Colour of the event by its meaning"
    )


class Timeline(Model):
    """What happened one after the other, such as the way of an order."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "timeline",
        "events": [
            {"time": "Mon 09:12", "title": "Order received"},
            {"time": "Mon 15:40", "title": "Packed", "text": "By Ann Lee"},
            {"time": "Wed 08:05", "title": "Late", "style": "warning"},
        ],
    }

    type: Literal["timeline"] = "timeline"
    events: list[TimelineEvent] = PydanticField(
        min_length=1, description="The events, with the first one at the top"
    )


class TreeNode(Model):
    """One entry of a `Tree`, with the entries below it."""

    label: str = PydanticField(description="Name of the entry")
    value: Cell = PydanticField(
        default=None, description="What stands beside the name, such as a size"
    )
    open: bool = PydanticField(
        default=False, description="Whether the entries below it are shown at first"
    )
    nodes: list[TreeNode] = PydanticField(
        default_factory=list, description="The entries below it, in order"
    )


class Tree(Model):
    """Entries with others below them, such as folders, that open and close."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "tree",
        "nodes": [
            {
                "label": "orders",
                "open": True,
                "nodes": [
                    {"label": "2026-12-29.csv", "value": "14 rows"},
                    {"label": "2026-12-30.csv", "value": "9 rows"},
                ],
            },
            {"label": "README.md"},
        ],
    }

    type: Literal["tree"] = "tree"
    nodes: list[TreeNode] = PydanticField(
        min_length=1, description="The entries at the top, in order"
    )

    @classmethod
    def from_value(cls, value: Any, *, label: str = "value") -> Self:
        """Build the tree from JSON data, such as a nested result of a tool.

        Args:
            value: Dictionaries, lists and single values inside each other.
            label: Name of the entry at the top.

        Returns:
            The tree. Its first level is open. A key is the name of an entry, and an entry
            of a list has its number.
        """
        return cls(nodes=[_tree_node(label, value, is_open=True)])


class DiagramNode(Model):
    """One box of a `Diagram`."""

    id: str = PydanticField(
        min_length=1, description="Name that the edges use, unique in the diagram"
    )
    label: str | None = PydanticField(
        default=None, description="Text in the box. Without it, the id"
    )
    style: Style = PydanticField(
        default="normal", description="Colour of the box by its meaning"
    )


class DiagramEdge(Model):
    """One arrow of a `Diagram`."""

    source: str = PydanticField(description="The id of the box where the arrow starts")
    target: str = PydanticField(description="The id of the box where it ends")
    label: str | None = PydanticField(default=None, description="Text on the arrow")


class Diagram(Model):
    """Boxes with arrows between them, such as the steps of a process."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "diagram",
        "nodes": [
            {"id": "pick", "label": "Pick"},
            {"id": "pack", "label": "Pack", "style": "warning"},
            {"id": "ship", "label": "Ship"},
        ],
        "edges": [
            {"source": "pick", "target": "pack"},
            {"source": "pack", "target": "ship", "label": "95 %"},
        ],
    }

    type: Literal["diagram"] = "diagram"
    nodes: list[DiagramNode] = PydanticField(min_length=1, description="The boxes")
    edges: list[DiagramEdge] = PydanticField(
        default_factory=list, description="The arrows between the boxes"
    )
    direction: Literal["right", "down"] = PydanticField(
        default="right", description="Where the arrows lead"
    )

    def lines(self, signs: Mapping[str, str] | None = None) -> list[str]:
        """Write each arrow as a line, for a reader that has no picture.

        Args:
            signs: What stands before the name of a box, by its style.

        Returns:
            Lines such as "Pack → Ship: 95 %", and the name of each box without an arrow.
        """
        signs = signs or {}
        names = {
            node.id: signs.get(node.style, "") + (node.label or node.id)
            for node in self.nodes
        }
        joined = {name for edge in self.edges for name in (edge.source, edge.target)}
        return [
            f"{names[edge.source]} → {names[edge.target]}"
            + (f": {edge.label}" if edge.label else "")
            for edge in self.edges
        ] + [name for key, name in names.items() if key not in joined]

    @model_validator(mode="after")
    def _edges_join_the_nodes(self) -> Self:
        """Check the names, because an arrow to a wrong one would add an empty box."""
        names = [node.id for node in self.nodes]
        for name in names:
            if names.count(name) > 1:
                raise ValueError(f"two nodes have the id {name!r}")
        for number, edge in enumerate(self.edges):
            for name in (edge.source, edge.target):
                if name not in names:
                    raise ValueError(
                        f"edge {number} names {name!r}, which is none of the nodes "
                        f"{', '.join(names)}"
                    )
        return self


def _tree_node(label: str, value: Any, *, is_open: bool = False) -> TreeNode:
    """Build an entry with everything below it."""
    below: list[tuple[str, Any]] = []
    if isinstance(value, Mapping):
        below = [(str(key), inner) for key, inner in value.items()]
    elif isinstance(value, Sequence) and not isinstance(value, str | bytes):
        below = [(str(number), inner) for number, inner in enumerate(value)]
    else:
        return TreeNode(label=label, value=as_cell(value))
    # Brackets tell an empty list or dictionary from a missing value
    empty = "{}" if isinstance(value, Mapping) else "[]"
    return TreeNode(
        label=label,
        value=None if below else empty,
        open=is_open,
        nodes=[_tree_node(name, inner) for name, inner in below],
    )
