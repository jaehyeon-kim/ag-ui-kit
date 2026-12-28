"""The cards and texts of the Simulation Agent, which the web page and the terminal both use."""

from typing import Any

from ag_ui_kit import Card, ComponentRegistry, Header, Labels, Section, Table

cards = ComponentRegistry()
# The names of the tools say little to a reader who does not know the server
labels = Labels(
    tools={
        "check": "Check the model",
        "explain": "Find the bottleneck",
        "run": "Run the shop",
    }
)


@cards.state("/bottleneck")
def bottleneck(value: str | None) -> Card | None:
    """
    Name the part of the shop where orders wait longest.

    Args:
        value (str | None): The bottleneck, once the agent has read it.

    Returns:
        Card | None: A section, or nothing before the agent has read it.
    """
    if value is None:
        return None
    return Card(widgets=[Section(title="Bottleneck", text=value)])


@cards.state("/hint")
def hint(value: str | None) -> Card | None:
    """
    Show what desflow suggests to change.

    Args:
        value (str | None): The hint, if desflow has one.

    Returns:
        Card | None: A section, or nothing without a hint.
    """
    if value is None:
        return None
    return Card(widgets=[Section(title="What to change", text=value)])


# --8<-- [start:runs]
@cards.state("/runs")
def runs(rows: list[dict[str, Any]]) -> Card | None:
    """
    Show one row for each run. The table grows as the runs end.

    Args:
        rows (list[dict[str, Any]]): The runs so far.

    Returns:
        Card | None: A header and the table, or nothing before the first run.
    """
    if not rows:
        return None
    return Card(widgets=[Header(text="An hour of the shop"), runs_table(rows)])


def runs_table(rows: list[dict[str, Any]]) -> Table:
    """
    Turn runs into a table, with the figures as desflow gave them.

    Args:
        rows (list[dict[str, Any]]): The runs.

    Returns:
        Table: One row for each run.
    """
    return Table(
        columns=["Packers", "Orders packed", "Mean wait (s)", "Utilisation (%)"],
        rows=[
            [
                row["packers"],
                row["packed"],
                round(row["mean_wait"], 2),
                round(row["utilisation"], 1),
            ]
            for row in rows
        ],
    )


# --8<-- [end:runs]
