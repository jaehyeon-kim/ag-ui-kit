"""The cards of Warehouse Operations, which the web page and the terminal both use."""

import os
from collections.abc import Mapping
from typing import Any, Literal

from ag_ui_kit import (
    Actions,
    Alert,
    Badge,
    Badges,
    BarChart,
    Button,
    Card,
    Carousel,
    ChatSession,
    Code,
    Collapsible,
    Columns,
    ComponentRegistry,
    Diagram,
    DiagramEdge,
    DiagramNode,
    Fields,
    GaugeChart,
    Header,
    HeatmapChart,
    Interaction,
    Labels,
    Limit,
    LineChart,
    Link,
    Links,
    Metric,
    Metrics,
    NumberInput,
    PieChart,
    Point,
    PointSeries,
    Progress,
    ScatterChart,
    Section,
    Series,
    Slider,
    Tab,
    Table,
    Tabs,
    Task,
    Tasks,
    Tree,
    TreeNode,
)
from simulation import BUSY, ORDERS, OVERLOADED, PACKERS, URL, load_of, packers_of

AGENT = os.environ.get("AGENT_URL", "http://127.0.0.1:8000").rstrip("/")
# The browser of the gallery may not reach the desflow server at its address
IN_GALLERY = bool(os.environ.get("AG_UI_KIT_GALLERY"))
cards = ComponentRegistry()
labels = Labels(
    tools={
        "try_numbers": "Ask the simulation agent",
        "look_at_today": "Ask the simulation agent",
        "experiment_form": "Choose the numbers",
        "try_packers": "Try a day",
        "busy_hours": "Find the busy hours",
        "order_time": "Follow the orders",
        "show_model": "Read the model",
    }
)


def name_of(day: Mapping[str, Any]) -> str:
    """
    Name a day by its setting.

    Args:
        day (Mapping[str, Any]): The day, or a run with the same two numbers.

    Returns:
        str: "Today", or a name such as "3 packers".
    """
    if is_today(day):
        return "Today"
    name = packers_of(day["packers"])
    if day["orders_per_hour"] != ORDERS:
        name += f", {day['orders_per_hour']} orders"
    return name


def is_today(day: Mapping[str, Any]) -> bool:
    """
    Tell whether a day has today's setting.

    Args:
        day (Mapping[str, Any]): The day.

    Returns:
        bool: True for today's packers and orders.
    """
    return (day["packers"], day["orders_per_hour"]) == (PACKERS, ORDERS)


def _in_order(days: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort the days: today first, then by orders and by packers."""
    return sorted(
        days, key=lambda d: (not is_today(d), d["orders_per_hour"], d["packers"])
    )


# --8<-- [start:progress]
@cards.activity("runs")
def runs(content: dict[str, Any]) -> Card:
    """
    Show the runs of one question, each with its status.

    Args:
        content (dict[str, Any]): The runs, as the agent sends them.

    Returns:
        Card: A bar for all of them, and one step for each.
    """
    statuses: dict[str, Literal["waiting", "done", "failed"]] = {
        "waiting": "waiting",
        "finished": "done",
        "failed": "failed",
    }
    rows = content["runs"]
    done = sum(row["status"] == "finished" for row in rows)
    return Card(
        widgets=[
            Progress(
                label="Simulated days",
                value=done,
                max=len(rows),
                text=f"{done} of {len(rows)}",
            ),
            Tasks(
                items=[
                    Task(
                        title=name_of(row),
                        status=statuses.get(row["status"], "running"),
                        text=f"{packers_of(row['packers'])}, "
                        f"{row['orders_per_hour']} orders an hour",
                    )
                    for row in rows
                ]
            ),
        ]
    )


# --8<-- [end:progress]


# --8<-- [start:form]
def form(packers: int = PACKERS + 1, orders: int = ORDERS) -> list[Any]:
    """
    Let the user choose the numbers of a day.

    Args:
        packers (int): The packers at first.
        orders (int): The orders an hour at first.

    Returns:
        list[Any]: A slider, a box for a number and the button.
    """
    return [
        Columns(
            columns=[
                [
                    Slider(
                        id="packers",
                        label="Packers",
                        min=1,
                        max=8,
                        value=packers,
                    )
                ],
                [
                    NumberInput(
                        id="orders",
                        label="Orders an hour",
                        min=10,
                        max=60,
                        step=1,
                        value=orders,
                        required=True,
                    )
                ],
            ]
        ),
        Actions(items=[Button(id="try", label="Simulate the day", style="primary")]),
    ]


IDEAS = [
    ("A packer is ill", "1 packer, 30 orders an hour", "What if one packer is ill?"),
    ("A third packer", "3 packers, 30 orders an hour", "Would a third packer help?"),
    (
        "The week before the holidays",
        "3 packers, 45 orders an hour",
        "Can 3 packers handle 45 orders an hour?",
    ),
    (
        "A quiet week",
        "2 packers, 20 orders an hour",
        "Can 2 packers handle 20 orders an hour?",
    ),
]


def ideas() -> Carousel:
    """
    Offer days that a manager may want to try.

    Returns:
        Carousel: One small card for each. Its button sends the question.
    """
    return Carousel(
        slides=[
            [
                Section(title=title, text=text),
                Button(id=f"idea-{number}", label="Try it", value=question),
            ]
            for number, (title, text, question) in enumerate(IDEAS)
        ]
    )


@cards.tool("experiment_form")
def experiment_form(result: Any) -> Card:
    """
    Show the form and the ideas in the chat.

    Args:
        result (Any): What the tool returned.

    Returns:
        Card: The card.
    """
    return Card(widgets=[Header(text="Try a day"), *form(), ideas()])


async def send_try(interaction: Interaction, session: ChatSession) -> None:
    """
    Send the numbers of the form as a message of the user.

    Args:
        interaction (Interaction): The click, with the values of the form.
        session (ChatSession): The chat.
    """
    await session.send(message_of(interaction.values))


def message_of(values: Mapping[str, Any]) -> str:
    """
    Write the numbers of the form as a user would.

    Args:
        values (Mapping[str, Any]): The values by the ids of the boxes.

    Returns:
        str: The message.
    """
    packers, orders = int(values["packers"]), int(values["orders"])
    return f"Try {packers_of(packers)} with {orders} orders an hour."


actions = {"try": send_try}
# --8<-- [end:form]


# --8<-- [start:experiment]
def experiment(found: dict[str, Any]) -> Card | None:
    """
    Show the newest day beside today, with a warning when people are overloaded.

    Args:
        found (dict[str, Any]): The shared state.

    Returns:
        Card | None: The figures and the charts, or nothing before the first day.
    """
    if not found["days"]:
        return None
    days, day = _in_order(found["days"]), found["days"][-1]
    today = next((d for d in days if is_today(d)), None)
    packers = next(s for s in day["stations"] if s["name"] == "packers")
    gauge = GaugeChart(
        title="Packers in use",
        label=packers_of(packers["people"]),
        value=round(packers["used"]),
        unit="%",
        limits=[
            Limit(value=BUSY, style="warning"),
            Limit(value=OVERLOADED, style="danger"),
        ],
    )
    return Card(
        widgets=[
            Header(
                text=name_of(day),
                subtitle=f"Compared with today: {PACKERS} packers, {ORDERS} orders an hour"
                if today is not day
                else f"{PACKERS} packers, {ORDERS} orders an hour",
            ),
            _load(day),
            _figures(day, today),
            *_warnings(day),
            Columns(columns=[[gauge], [_waits(days)]], widths=[2, 3]),
            _comparison(days),
            Collapsible(title="About this run", widgets=_about(day)),
        ]
    )


def _waits(days: list[dict[str, Any]]) -> BarChart:
    """Compare the wait of an order over the days, divided by whom it waits for."""
    return BarChart(
        title="Wait of an order",
        unit="min",
        stacked=True,
        labels=[name_of(day) for day in days],
        series=[
            Series(
                name=f"For {station['name']}",
                values=[round(day["stations"][number]["wait"], 2) for day in days],
            )
            for number, station in enumerate(days[0]["stations"])
        ],
    )


# --8<-- [end:experiment]


def _load(day: dict[str, Any]) -> Badges:
    """Say how much each group of people has to do."""
    styles: dict[str, Literal["success", "warning", "danger"]] = {
        "fine": "success",
        "busy": "warning",
        "overloaded": "danger",
    }
    loads = [(s["name"].capitalize(), load_of(s["used"])) for s in day["stations"]]
    return Badges(
        items=[
            Badge(text=f"{name}: {load}", style=styles[load]) for name, load in loads
        ]
    )


def _figures(day: dict[str, Any], today: dict[str, Any] | None) -> Metrics:
    """Show the figures of a day, each with the change against today."""
    changes: list[str | None] = [None, None]
    if today is not None and today is not day:
        packers = [
            round(next(s["used"] for s in d["stations"] if s["name"] == "packers"))
            for d in (day, today)
        ]
        points = packers[0] - packers[1]
        changes = [
            f"{day['wait'] - today['wait']:+.1f} min",
            f"{points:+} point{'' if abs(points) == 1 else 's'}",
        ]
    used = next(s["used"] for s in day["stations"] if s["name"] == "packers")
    return Metrics(
        items=[
            Metric(
                label="Wait of an order",
                value=round(day["wait"], 1),
                unit="min",
                change=changes[0],
                better="down",
            ),
            Metric(
                label="Packers in use",
                value=round(used),
                unit="%",
                change=changes[1],
                better="down",
            ),
            Metric(label="Orders", value=day["orders"]),
            Metric(label="Last order out", value=day["last_out"]),
        ]
    )


def _warnings(day: dict[str, Any]) -> list[Alert]:
    """Warn about people who have too little time left between two orders."""
    over = [s for s in day["stations"] if load_of(s["used"]) != "fine"]
    return [
        Alert(
            title=f"The {s['name']} are in use {s['used']:.0f} % of the day",
            text=f"Above {BUSY} %, orders wait long in the busy hours.",
            style="danger" if load_of(s["used"]) == "overloaded" else "warning",
        )
        for s in over
    ]


def _comparison(days: list[dict[str, Any]]) -> Table:
    """Put the days side by side as columns, with today as the first."""
    rows: list[list[Any]] = [
        ["Orders", *(d["orders"] for d in days)],
        ["Wait of an order (min)", *(round(d["wait"], 1) for d in days)],
        ["Last order out", *(d["last_out"] for d in days)],
    ]
    for number, station in enumerate(days[0]["stations"]):
        used = (round(d["stations"][number]["used"]) for d in days)
        rows.append([f"{station['name'].capitalize()} in use (%)", *used])
    return Table(columns=["", *(name_of(d) for d in days)], rows=rows)


def _about(day: dict[str, Any]) -> list[Any]:
    """Say with which settings a day ran, and where the server shows it."""
    people = {s["name"].capitalize(): s["people"] for s in day["stations"]}
    settings = {
        **people,
        "Orders an hour": day["orders_per_hour"],
        "Run": day["run_id"],
    }
    about = Fields.from_mapping(settings)
    if IN_GALLERY:
        return [about]
    link = Link(
        title="Open the run on the desflow server",
        url=f"{URL}/runs/{day['run_id']}",
        text="Its charts, its log and its records",
    )
    return [about, Links(items=[link])]


# --8<-- [start:hours]
def busy_hours(found: dict[str, Any]) -> Card | None:
    """
    Show when orders come, and where they wait in each hour.

    Args:
        found (dict[str, Any]): The shared state.

    Returns:
        Card | None: A line and a heatmap, or nothing before the first day.
    """
    if not found["days"]:
        return None
    day = found["days"][-1]
    hours = day["hours"]
    starts = [hour["start"] for hour in hours]
    return Card(
        widgets=[
            Header(text="Busy hours", subtitle=name_of(day)),
            LineChart(
                title="Orders by hour",
                labels=starts,
                series=[Series(name="Orders", values=[h["orders"] for h in hours])],
                area=True,
            ),
            HeatmapChart(
                title="Wait by step and hour",
                unit="min",
                columns=starts,
                rows=["Pick", "Pack", "Load"],
                values=[
                    [
                        None if h["waits"][step] is None else round(h["waits"][step], 1)
                        for h in hours
                    ]
                    for step in ("pick", "pack", "load")
                ],
            ),
        ]
    )


# --8<-- [end:hours]


def order_time(found: dict[str, Any]) -> Card | None:
    """
    Show the parts of an order's time, and whether large orders wait longer.

    Args:
        found (dict[str, Any]): The shared state.

    Returns:
        Card | None: A pie and points, or nothing before the first day.
    """
    if not found["days"]:
        return None
    day = found["days"][-1]
    waits = [p for p in day["parts"] if p["name"].startswith("Wait")]
    longest = max(waits, key=lambda part: part["minutes"])
    # A pie has five colours, so the shorter waits are one part
    others = sum(p["minutes"] for p in waits if p is not longest)
    parts: list[dict[str, Any]] = [
        longest,
        {"name": "Other waits", "minutes": others},
    ]
    parts += [p for p in day["parts"] if p not in waits]
    pie = PieChart(
        title="Where the time of an order goes",
        unit="min",
        labels=[part["name"] for part in parts],
        values=[round(part["minutes"], 1) for part in parts],
    )
    points = [Point(x=size["items"], y=size["wait"]) for size in day["sizes"]]
    scatter = ScatterChart(
        title="Size and wait of each order",
        x_label="Items",
        y_label="Wait",
        unit="min",
        series=[PointSeries(name="Orders", points=points)],
    )
    return Card(
        widgets=[Header(text="Time of an order", subtitle=name_of(day)), pie, scatter]
    )


# --8<-- [start:model]
def model(found: dict[str, Any]) -> Card | None:
    """
    Show the model in three ways: its way of an order, its parts and its file.

    Args:
        found (dict[str, Any]): The shared state.

    Returns:
        Card | None: Three tabs, or nothing before the model was read.
    """
    shown = found["model"]
    if shown is None:
        return None
    used = {}
    if found["days"]:
        used = {s["name"]: s["used"] for s in found["days"][-1]["stations"]}
    diagram = Diagram(
        nodes=[
            DiagramNode(
                id=node["id"],
                label=node["label"].capitalize(),
                style="warning" if used.get(node["label"], 0) > BUSY else "normal",
            )
            for node in shown["nodes"]
        ],
        edges=[
            DiagramEdge(source=edge["source"], target=edge["target"])
            for edge in shown["edges"]
        ],
    )
    return Card(
        widgets=[
            Tabs(
                tabs=[
                    Tab(label="Way of an order", widgets=[diagram]),
                    Tab(label="Parts", widgets=[_tree(shown["nodes"])]),
                    Tab(
                        label="File",
                        widgets=[
                            Code(
                                text=shown["text"],
                                language="yaml",
                                title="warehouse.yaml",
                            )
                        ],
                    ),
                ]
            )
        ]
    )


# --8<-- [end:model]


def _tree(nodes: list[dict[str, Any]]) -> Tree:
    """List the parts of the model by their kind."""
    kinds = {"arrival": "Arrivals", "task": "Steps", "resource": "People"}
    return Tree(
        nodes=[
            TreeNode(
                label=title,
                open=True,
                nodes=[
                    TreeNode(label=node["label"].capitalize(), value=node["capacity"])
                    for node in nodes
                    if node["kind"] == kind
                ],
            )
            for kind, title in kinds.items()
        ]
    )


VIEWS = {
    "Experiments": experiment,
    "Busy hours": busy_hours,
    "Order time": order_time,
    "Model": model,
}
"""The parts of the page, each with the function that draws it from the shared state."""


def show_answers() -> None:
    """Show the view of each answer in the chat, for a chat without a page beside it."""
    newest: list[Card | None] = []
    shown: dict[str, Card | None] = {}
    counts = [0]

    @cards.state()
    def keep(found: dict[str, Any] | None) -> None:
        """Draw the view of the newest answer, for the card of the tool."""
        # The same state comes again with each run
        if found and found["questions"] != counts[-1]:
            counts.append(found["questions"])
            newest[:] = [VIEWS[found["view"]](found)]

    def draw(result: Any) -> Card | None:
        """Put the view below the call. A refused question has changed no view."""
        if newest:
            shown[str(result)] = newest.pop()
        return shown.get(str(result))

    for tool in ("try_numbers", "look_at_today"):
        cards.tool(tool)(draw)
