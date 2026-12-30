"""The charts, which share their fields, so that one kind can take the place of another."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, ClassVar, Literal, Self

from pydantic import Field as PydanticField
from pydantic import model_validator

from ag_ui_kit.models.base import (
    Label,
    Model,
    Number,
    Style,
    as_number,
    as_text,
)


class Chart(Model):
    """What every chart shares."""

    title: str | None = PydanticField(
        default=None, description="A line above the chart"
    )
    unit: str | None = PydanticField(
        default=None, description="Unit of the numbers, such as min"
    )
    text: str | None = PydanticField(
        default=None,
        description="What the chart shows, for a screen reader and as a line below the "
        "chart in the terminal",
    )


class Series(Model):
    """One row of numbers in a chart, such as the waits of one day."""

    name: str = PydanticField(description="Name of the series, for the legend")
    values: list[Number | None] = PydanticField(
        description="One number for each label. None is a gap, never a zero"
    )


class SeriesChart(Chart):
    """What the charts share that draw one or more series over the same labels."""

    labels: list[Label] = PydanticField(
        description="Names of the points, from left to right"
    )
    series: list[Series] = PydanticField(
        min_length=1,
        description="The rows of numbers, each with one value for each label",
    )

    @model_validator(mode="after")
    def _series_match_the_labels(self) -> Self:
        """Check the length of each series, so that no value stands above a wrong label."""
        for one in self.series:
            _check_length(f"the series {one.name!r}", one.values, self.labels)
        return self

    @classmethod
    def from_records(
        cls,
        records: Iterable[Mapping[str, Any]],
        *,
        labels: str,
        series: Mapping[str, str],
        title: str | None = None,
        unit: str | None = None,
        text: str | None = None,
        **settings: Any,
    ) -> Self:
        """Build the chart from a list of dictionaries, such as a tool's result.

        Args:
            records: One dictionary for each label.
            labels: The key that holds the label.
            series: The keys that hold the numbers, in order, with the name of each series.
            title: A line above the chart.
            unit: Unit of the numbers.
            text: What the chart shows, for a screen reader and for the terminal.
            settings: The other fields of the chart, such as `stacked`.

        Returns:
            The chart. A key that a record lacks, None and NaN are a gap.

        Raises:
            ValueError: A value of a series is not a number.
        """
        rows = list(records)
        return cls(
            labels=[as_text(row.get(labels)) for row in rows],
            series=[
                Series(name=name, values=[as_number(row.get(key)) for row in rows])
                for key, name in series.items()
            ],
            title=title,
            unit=unit,
            text=text,
            **settings,
        )


class BarChart(SeriesChart):
    """Numbers as bars, to compare a few things with each other."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "bar_chart",
        "title": "Wait for a packer",
        "unit": "min",
        "labels": ["Mon", "Tue", "Wed", "Thu"],
        "series": [
            {"name": "This week", "values": [12, 18, None, 9]},
            {"name": "Last week", "values": [10, 11, 14, 12]},
        ],
    }

    type: Literal["bar_chart"] = "bar_chart"
    stacked: bool = PydanticField(
        default=False,
        description="Whether the series stand on top of each other, for the sum of them",
    )
    horizontal: bool = PydanticField(
        default=False,
        description="Whether the bars go from left to right, which leaves room for long "
        "labels. The bars of a terminal always do",
    )


class LineChart(SeriesChart):
    """Numbers as lines, to show how they change."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "line_chart",
        "title": "Orders by hour",
        "labels": ["09:00", "10:00", "11:00", "12:00", "13:00"],
        "series": [{"name": "Orders", "values": [14, 22, 31, 27, 35]}],
        "text": "The orders grow from 14 at nine to 35 at one.",
    }

    type: Literal["line_chart"] = "line_chart"
    stacked: bool = PydanticField(
        default=False,
        description="Whether the series stand on top of each other, for the sum of them",
    )
    area: bool = PydanticField(
        default=False, description="Whether the area below each line is filled"
    )


class PieChart(Chart):
    """The parts of a whole, each with its share."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "pie_chart",
        "title": "Reasons for a return",
        "unit": "orders",
        "labels": ["Damaged", "Too late", "Wrong size"],
        "values": [12, 7, 21],
    }

    type: Literal["pie_chart"] = "pie_chart"
    labels: list[Label] = PydanticField(description="Names of the parts, in order")
    values: list[Number | None] = PydanticField(
        description="One number for each label. None leaves the part out"
    )
    ring: bool = PydanticField(
        default=True,
        description="Whether the middle of the pie is empty. A terminal shows bars",
    )

    @model_validator(mode="after")
    def _values_match_the_labels(self) -> Self:
        """Check the number of values, so that none belongs to a wrong label."""
        _check_length("the pie", self.values, self.labels)
        return self


class Point(Model):
    """One point of a `ScatterChart`."""

    x: Number = PydanticField(description="Place from left to right")
    y: Number = PydanticField(description="Place from bottom to top")


class PointSeries(Model):
    """Points of one kind in a `ScatterChart`."""

    name: str = PydanticField(description="Name of the series, for the legend")
    points: list[Point] = PydanticField(description="The points, in any order")


class ScatterChart(Chart):
    """Points with two numbers each, to show whether one depends on the other."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "scatter_chart",
        "title": "Weight and price",
        "x_label": "Weight in kg",
        "y_label": "Price",
        "unit": "USD",
        "series": [
            {
                "name": "Parcels",
                "points": [{"x": 1, "y": 4}, {"x": 2.5, "y": 6}, {"x": 8, "y": 11}],
            }
        ],
    }

    type: Literal["scatter_chart"] = "scatter_chart"
    series: list[PointSeries] = PydanticField(
        min_length=1, description="The points, one list for each kind"
    )
    x_label: str | None = PydanticField(
        default=None, description="What the numbers from left to right are"
    )
    y_label: str | None = PydanticField(
        default=None,
        description="What the numbers from bottom to top are, which `unit` belongs to",
    )


class RadarChart(SeriesChart):
    """A few things compared by several numbers, each on an axis of its own."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "radar_chart",
        "title": "Two carriers",
        "labels": ["Price", "Speed", "Care", "Reach"],
        "series": [
            {"name": "North Post", "values": [4, 3, 5, 2]},
            {"name": "Quick Van", "values": [2, 5, 3, 4]},
        ],
        "max": 5,
    }

    type: Literal["radar_chart"] = "radar_chart"
    max: Number | None = PydanticField(
        default=None,
        description="Number at the end of every axis. Without it, the largest value",
    )

    @model_validator(mode="after")
    def _values_have_room(self) -> Self:
        """Check the values, because one above the end would leave the chart."""
        for one in self.series:
            for value in one.values:
                if self.max is not None and value is not None and value > self.max:
                    raise ValueError(
                        f"the series {one.name!r} has {value}, and max is {self.max}"
                    )
        return self


class Limit(Model):
    """A value of a `GaugeChart` from which on it has another meaning."""

    value: Number = PydanticField(description="Where the meaning starts")
    style: Style = PydanticField(description="Colour from there on by its meaning")


class GaugeChart(Chart):
    """One number between two ends, such as how full a warehouse is."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "gauge_chart",
        "title": "Warehouse",
        "label": "Shelves in use",
        "value": 82,
        "unit": "%",
        "limits": [
            {"value": 75, "style": "warning"},
            {"value": 90, "style": "danger"},
        ],
    }

    type: Literal["gauge_chart"] = "gauge_chart"
    value: Number | None = PydanticField(
        description="The number. None shows an empty gauge"
    )
    min: Number = PydanticField(default=0, description="Number at the start")
    max: Number = PydanticField(default=100, description="Number at the end")
    label: str | None = PydanticField(
        default=None, description="What the number is, below it"
    )
    limits: list[Limit] = PydanticField(
        default_factory=list,
        description="Values from which on the colour changes, from the lowest up",
    )

    @model_validator(mode="after")
    def _limits_are_in_order(self) -> Self:
        """Check the ends and the limits, which divide the gauge from left to right."""
        if self.min >= self.max:
            raise ValueError(f"min is {self.min}, and max has to be above it")
        values = [limit.value for limit in self.limits]
        if values != sorted(set(values)):
            raise ValueError("the limits have to rise from one to the next")
        for value in values:
            if not self.min <= value <= self.max:
                raise ValueError(
                    f"the limit {value} is not between {self.min} and {self.max}"
                )
        return self


class HeatmapChart(Chart):
    """A grid whose cells are darker the higher their number is."""

    EXAMPLE: ClassVar[dict[str, Any]] = {
        "type": "heatmap_chart",
        "title": "Orders by day and hour",
        "columns": ["09:00", "12:00", "15:00"],
        "rows": ["Mon", "Tue"],
        "values": [[4, 18, 9], [6, None, 12]],
    }

    type: Literal["heatmap_chart"] = "heatmap_chart"
    columns: list[Label] = PydanticField(
        description="Names of the columns, from left to right"
    )
    rows: list[Label] = PydanticField(
        description="Names of the rows, from top to bottom"
    )
    values: list[list[Number | None]] = PydanticField(
        description="One list for each row, with one number for each column. None is an "
        "empty cell"
    )

    @model_validator(mode="after")
    def _values_fill_the_grid(self) -> Self:
        """Check both sides of the grid, so that no number has a wrong name."""
        if len(self.values) != len(self.rows):
            raise ValueError(
                f"the grid has {len(self.values)} lists for {len(self.rows)} rows"
            )
        for name, row in zip(self.rows, self.values, strict=True):
            if len(row) != len(self.columns):
                raise ValueError(
                    f"the row {name!r} has {len(row)} values for {len(self.columns)} "
                    "columns"
                )
        return self


def _check_length(name: str, values: Sequence[Any], labels: Sequence[str]) -> None:
    """Refuse values that do not match the labels one by one."""
    if len(values) != len(labels):
        raise ValueError(f"{name} has {len(values)} values for {len(labels)} labels")
