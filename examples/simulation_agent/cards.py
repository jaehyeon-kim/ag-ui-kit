"""The cards and texts of the Simulation Agent, which the web page and the terminal both use."""

from typing import Any

from ag_ui_kit import (
    BarChart,
    Card,
    Collapsible,
    ComponentRegistry,
    Diagram,
    DiagramEdge,
    DiagramNode,
    Header,
    Labels,
    Metric,
    Metrics,
    Section,
    Table,
)

cards = ComponentRegistry()
# The names of the tools say little to a reader who does not know the server
labels = Labels(
    tools={
        "check": "Check the model",
        "explain": "Find the bottleneck",
        "run": "Run the shop",
    }
)


# --8<-- [start:model]
@cards.state("/model")
def model(shop: dict[str, Any] | None) -> Card | None:
    """
    Draw the parts of the shop, with a warning on the one where orders wait longest.

    Args:
        shop (dict[str, Any] | None): The model, once the agent has read it.

    Returns:
        Card | None: A diagram, or nothing before the agent has read the model.
    """
    if shop is None:
        return None
    nodes = [
        DiagramNode(
            id=part["id"],
            label=part["label"],
            style="warning" if part["label"] == shop["bottleneck"] else "normal",
        )
        for part in shop["parts"]
    ]
    edges = [
        DiagramEdge(source=step["source"], target=step["target"], label=step["kind"])
        for step in shop["steps"]
    ]
    header = Header(text="Model of the shop", subtitle="The bottleneck has a warning")
    hint = [Section(title="What to change", text=shop["hint"])] if shop["hint"] else []
    return Card(widgets=[header, Diagram(nodes=nodes, edges=edges), *hint])


# --8<-- [end:model]


# --8<-- [start:runs]
@cards.state("/runs")
def runs(rows: list[dict[str, Any]]) -> Card | None:
    """
    Show the newest run in figures. From the second run on, bars compare the waits.

    Args:
        rows (list[dict[str, Any]]): The runs so far.

    Returns:
        Card | None: The figures, the chart and a table, or nothing before the first run.
    """
    if not rows:
        return None
    waits = BarChart.from_records(
        [{**row, "mean_wait": round(row["mean_wait"], 2)} for row in rows],
        labels="packers",
        series={"mean_wait": "Mean wait"},
        title="Mean wait by number of packers",
        unit="s",
    )
    return Card(
        widgets=[
            Header(
                text="An hour of the shop",
                subtitle=f"Newest run: {rows[-1]['packers']} packers",
            ),
            runs_metrics(rows),
            *([waits] if len(rows) > 1 else []),
            Collapsible(title="All figures", widgets=[runs_table(rows)]),
        ]
    )


def runs_metrics(rows: list[dict[str, Any]]) -> Metrics:
    """
    Show the figures of the newest run, with the change since the run before it.

    Args:
        rows (list[dict[str, Any]]): The runs.

    Returns:
        Metrics: The wait, the utilisation and the packed orders.
    """
    newest = rows[-1]
    waits = [round(row["mean_wait"], 2) for row in rows]
    change = None
    if len(waits) > 1 and waits[-2]:
        change = f"{(newest['mean_wait'] / rows[-2]['mean_wait'] - 1) * 100:+.0f} %"
    return Metrics(
        items=[
            Metric(
                label="Mean wait",
                value=waits[-1],
                unit="s",
                change=change,
                better="down",
                trend=waits if len(waits) > 1 else [],
            ),
            Metric(
                label="Utilisation", value=round(newest["utilisation"], 1), unit="%"
            ),
            Metric(label="Orders packed", value=newest["packed"]),
        ]
    )


# --8<-- [end:runs]


# --8<-- [start:table]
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


# --8<-- [end:table]
