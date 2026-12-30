"""The cards of Delivery Dispatch, which the web page and the terminal both use."""

import os
from collections.abc import Callable
from typing import Any

import psycopg

import database
from ag_ui_kit import (
    Actions,
    Alert,
    Audio,
    Button,
    Card,
    ChatSession,
    Columns,
    ComponentRegistry,
    DateInput,
    Gallery,
    Header,
    Input,
    Interaction,
    LineChart,
    Map,
    Metric,
    Metrics,
    Option,
    Picture,
    Place,
    RadarChart,
    Section,
    Select,
    Table,
    Text,
    TimeInput,
    Timeline,
    TimelineEvent,
    Video,
)
from routes import name_of_day

AGENT = os.environ.get("AGENT_URL", "http://127.0.0.1:8000").rstrip("/")
cards = ComponentRegistry()


def _media_of_agent() -> str:
    return f"{AGENT}/media"


_media: Callable[[], str] = _media_of_agent


def use_media(address: Callable[[], str]) -> None:
    """
    Take the photos, the sounds and the films from another address than that of the agent.

    Args:
        address (Callable[[], str]): Returns the address for the chat that draws a card.
    """
    global _media
    _media = address


# --8<-- [start:late]
@cards.tool("late_deliveries")
def late(result: Any) -> Card | None:
    """
    Show the deliveries that will be late.

    Args:
        result (Any): The stops with their sums, or why there are none.

    Returns:
        Card | None: The table, or a line that says that all is well.
    """
    if not isinstance(result, dict):
        return None
    if not result["stops"]:
        return Card(widgets=[Text(text="Every delivery is on time.")])
    columns = {
        "customer": "Customer",
        "van": "Van",
        "by": "Late by",
    }
    rows = [
        stop | {"by": f"{stop['minutes_late']} min" if stop["expected"] else "no van"}
        for stop in result["stops"]
    ]
    return Card(
        widgets=[
            Header(text="Late deliveries", subtitle=result["say"].rstrip(".")),
            Table.from_records(rows, columns=columns, badges={"no van": "danger"}),
        ]
    )


# --8<-- [end:late]


# --8<-- [start:van]
@cards.tool("show_van")
def van(details: Any) -> Card | None:
    """
    Show where a van is and how its day goes.

    Args:
        details (Any): The van with its route, or why there is none.

    Returns:
        Card | None: A map of the next stops, and the day as a timeline.
    """
    if not isinstance(details, dict):
        return None
    number, broken = details["van"], details["breakdown"]
    open_stops = [stop for stop in details["route"] if not stop["delivered"]]
    parts: list[Any] = [
        Header(
            text=f"Van {number}, {details['driver']}",
            subtitle=f"Last stop: {details['last_stop']}",
        )
    ]
    if broken:
        title = f"Broken down since {broken['time']}"
        parts.append(Alert(title=title, text=broken["reason"], style="danger"))
    delivered = [stop for stop in details["route"] if stop["delivered"]]
    # The last stop is a little away from the next one, so the two names stay readable
    where = (
        (delivered[-1]["lat"], delivered[-1]["lon"]) if delivered else details["place"]
    )
    here = Place(
        label=f"Van {number}",
        latitude=where[0],
        longitude=where[1],
        text=f"Last stop: {details['last_stop']}",
    )
    parts += [
        Metrics(
            items=[
                Metric(
                    label="Delivered", value=f"{details['done']}/{details['stops']}"
                ),
                Metric(label="Will be late", value=details["late"]),
            ]
        ),
        Map(places=[here, *map(_place, open_stops)], route=not broken),
        Timeline(events=_events(details)),
    ]
    if broken and open_stops:
        value = f"Who can take the stops of van {number}?"
        parts.append(Button(id="find", label="Find other vans", value=value))
    return Card(widgets=parts)


def _place(stop: dict[str, Any]) -> Place:
    return Place(
        label=stop["due"],  # a name would cover the next one on a small map
        latitude=stop["lat"],
        longitude=stop["lon"],
        text=f"{stop['customer']}, {stop['street']}",
    )


def _events(details: dict[str, Any]) -> list[TimelineEvent]:
    """Put what happened and what will happen into one line of time."""
    events = [TimelineEvent(time="08:00", title="Left the yard")]
    broken = details["breakdown"]
    for stop in details["route"]:
        is_late = stop["minutes_late"] > 0
        text = f"{stop['minutes_late']} min late" if is_late else None
        if stop["delivered"]:
            style: Any = "warning" if is_late else "success"
            time = stop["delivered"]
        else:
            style = "warning" if is_late else "muted"
            time = f"about {stop['expected']}" if stop["expected"] else "no van"
        events.append(
            TimelineEvent(time=time, title=stop["customer"], text=text, style=style)
        )
    if broken:
        # The driver finished one more stop after the call
        before = [e for e in events if e.time < broken["time"]]
        title = "The driver reported the breakdown"
        event = TimelineEvent(time=broken["time"], title=title, style="danger")
        events.insert(len(before), event)
    return events


# --8<-- [end:van]


# --8<-- [start:delivery]
@cards.tool("show_delivery")
@cards.tool("move_delivery")
def delivery(stop: Any) -> Card | None:
    """
    Show a delivery with the photos, the voice message and the film that belong to it.

    Args:
        stop (Any): The stop, or why there is none.

    Returns:
        Card | None: The delivery.
    """
    if not isinstance(stop, dict):
        return None
    when, what = _state(stop)
    parts: list[Any] = [
        Header(text=stop["customer"], subtitle=f"Van {stop['van']}"),
        Columns(
            columns=[
                [Section(title="Address", text=stop["street"])],
                [Section(title=when, text=what)],
            ]
        ),
    ]
    if stop["note"]:
        parts.append(Section(title="Note for the driver", text=stop["note"]))
    if stop["message"]:
        url = f"{_media()}/{stop['message']}"
        parts.append(Audio(url=url, title="Voice message of the driver"))
    if stop["words"]:
        parts.append(Text(text=f"“{stop['words']}”"))
    if stop["delivered"]:
        parts.append(Gallery(images=_photos(stop)))
    if stop["video"]:
        url = f"{_media()}/{stop['video']}"
        parts.append(Video(url=url, title=f"How to unload at {stop['customer']}"))
    if not stop["delivered"]:
        value = f"{stop['customer']} needs another time."
        parts.append(Button(id="move", label="Change the time", value=value))
    return Card(widgets=parts)


def _state(stop: dict[str, Any]) -> tuple[str, str]:
    """Say when the parcel came or comes, as a title and a text."""
    if stop["delivered"]:
        return "Delivered", f"{stop['delivered']}, {stop['left_at'].lower()}"
    if stop["day"]:
        return "Moved to", f"{name_of_day(stop['day'])}, {stop['due']}"
    if stop["expected"]:
        return "Expected", f"{stop['expected']}, due {stop['due']}"
    return "No van", f"Due {stop['due']}"


def _photos(stop: dict[str, Any]) -> list[Picture]:
    """List the photos that the driver took at the door."""
    place = stop["left_at"]
    file = place.lower().replace(" ", "-")
    return [
        Picture(
            url=f"{_media()}/{file}.png",
            alt=f"The parcel at the {place.lower()}",
            caption=place,
        ),
        Picture(
            url=f"{_media()}/label.png",
            alt="The label of the parcel, scanned",
            caption="Label",
        ),
    ]


# --8<-- [end:delivery]


# --8<-- [start:stops]
@cards.tool("find_vans")
def proposal(result: Any) -> Card | None:
    """
    Show who can take the stops of a van, and let the dispatcher choose.

    Args:
        result (Any): The proposal, or why there is none.

    Returns:
        Card | None: The plan, a list of the vans and a button.
    """
    if not isinstance(result, dict):
        return None
    number = result["van"]
    parts: list[Any] = [
        Header(text=f"Stops of van {number}", subtitle="Suggested plan")
    ]
    if result["reason"]:
        title = f"Van {number} has broken down"
        parts.insert(0, Alert(title=title, text=result["reason"], style="danger"))
    options = [
        Option(label=f"Van {van['van']}, {van['driver']}", value=str(van["van"]))
        for van in result["can_take"]
    ]
    return Card(
        widgets=[
            *parts,
            _moves(result["moves"]),
            Select(
                id="to",
                label="Give them to",
                options=[
                    Option(label="Several vans, as above", value="plan"),
                    *options,
                ],
                value="plan",
            ),
            Button(
                id="move-stops", label="Move the stops", style="primary", value=number
            ),
        ]
    )


def _moves(moves: list[dict[str, Any]]) -> Table:
    columns = {
        "customer": "Customer",
        "to_van": "Van",
        "due": "Due",
        "expected": "Arrives",
    }
    return Table.from_records(moves, columns=columns)


@cards.approval("move_stops")
def approve_stops(arguments: dict[str, Any]) -> Card:
    """
    Ask before stops move to other vans, with the times that the customers get.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The question, above the two buttons that ag-ui-kit adds.
    """
    number = arguments["from_van"]
    to_van = arguments.get("to_van", "plan")
    single = None if to_van == "plan" else int(to_van)
    try:
        moves = database.propose(int(number), single)["moves"]
    except _PROBLEMS as error:
        return _unknown(f"Move the stops of van {number}?", error)
    title = f"Move {len(moves)} stops of van {number}?"
    # When the routes change before the answer, the agent asks again with a new plan
    text = "The plan for the routes as they are now. The drivers see it at once"
    return Card(widgets=[Header(text=title, subtitle=text), _moves(moves)])


_PROBLEMS = (psycopg.Error, database.NoRoutes, ValueError)


def _unknown(title: str, error: Exception) -> Card:
    """Say why nobody can see what an approval is about."""
    text = str(error)
    if isinstance(error, psycopg.Error):
        print(f"The card of an approval failed: {error}")
        text = "The routes cannot be read at the moment. Please say no, and ask again."
    return Card(widgets=[Header(text=title), Alert(title=text, style="danger")])


@cards.tool("move_stops")
def moved(result: Any) -> Card | None:
    """
    Say that the stops have moved.

    Args:
        result (Any): The plan, or why nothing has changed.

    Returns:
        Card | None: A line below the approval, which still shows the plan.
    """
    if not isinstance(result, dict):
        return None
    title = f"{len(result['moves'])} stops of van {result['van']} have a new van"
    return Card(widgets=[Alert(title=title, style="success")])


# --8<-- [end:stops]


# --8<-- [start:form]
@cards.tool("move_form")
def form(result: Any) -> Card | None:
    """
    Ask for the new day and the new time. "Book it" checks the boxes, and "Cancel" does not.

    Args:
        result (Any): The stop and what the dispatcher has asked for.

    Returns:
        Card | None: The boxes and the two buttons.
    """
    if not isinstance(result, dict):
        return None
    name = result["customer"]
    return Card(
        widgets=[
            Header(text=f"New time for {name}", subtitle=f"Now due {result['due']}"),
            DateInput(
                id="day",
                label="Day",
                value=min(max(result["day"], result["today"]), result["last_day"]),
                min=result["today"],
                max=result["last_day"],
                required=True,
            ),
            TimeInput(
                id="time",
                label="Time",
                value=_possible(result["time"]),
                min=database.OPENING,
                max=database.CLOSING,
                required=True,
            ),
            Input(
                id="note",
                label="Note for the driver",
                value=result["note"],
                placeholder="Ring twice",
            ),
            Actions(
                items=[
                    Button(id="book", label="Book it", style="primary", value=name),
                    Button(
                        id="keep",
                        label="Cancel",
                        value=f"Leave the delivery of {name} as it is.",
                        checks=False,
                    ),
                ]
            ),
        ]
    )


def _possible(time: str) -> str | None:
    """Take the time of the model only when it is one that a box can show."""
    try:
        return str(TimeInput(id="time", label="Time", value=time).value)
    except ValueError:
        return None


@cards.approval("move_delivery")
def approve_delivery(arguments: dict[str, Any]) -> Card:
    """
    Ask before a customer gets another day, when nobody has sent the form.

    Args:
        arguments (dict[str, Any]): The arguments of the call that waits.

    Returns:
        Card: The question.
    """
    try:
        stop = database.find_stop(arguments["customer"])
        text = f"To {name_of_day(arguments['day'])}, {arguments['time']}"
    except _PROBLEMS as error:
        return _unknown("Move a delivery?", error)
    parts: list[Any] = [
        Header(text=f"Move the delivery of {stop['customer']}?", subtitle=text)
    ]
    # The agent leaves the note as it is when the call has none
    if note := arguments.get("note") or stop["note"]:
        parts.append(Section(title="Note for the driver", text=note))
    return Card(widgets=parts)


# --8<-- [end:form]


# --8<-- [start:actions]
async def book(interaction: Interaction, session: ChatSession) -> None:
    """
    Send the answers of the form as a message of the dispatcher.

    Args:
        interaction (Interaction): The click, with the answers by the ids of the boxes.
        session (ChatSession): The chat.
    """
    answers = interaction.values
    text = f"Book {interaction.value} for {answers['day']} at {answers['time']}."
    note = answers["note"].strip()
    await session.send(f"{text} Note: {note}" if note else text)


async def choose_van(interaction: Interaction, session: ChatSession) -> None:
    """
    Send the choice of the list below a proposal as a message of the dispatcher.

    Args:
        interaction (Interaction): The click, with the value of the list.
        session (ChatSession): The chat.
    """
    chosen = interaction.values["to"]
    where = "by the plan" if chosen == "plan" else f"to van {chosen}"
    await session.send(f"Move the stops of van {interaction.value} {where}.")


actions = {"book": book, "move-stops": choose_van}
# --8<-- [end:actions]


# --8<-- [start:figures]
@cards.tool("compare_drivers")
def drivers(result: Any) -> Card | None:
    """
    Compare the drivers by five numbers, each from 0 to 100.

    Args:
        result (Any): The drivers, or why there are none.

    Returns:
        Card | None: The radar chart, and the numbers behind it.
    """
    if not isinstance(result, dict):
        return None
    rows = result["drivers"]
    axes = {
        "on_time": "On time",
        "stars": "Stars",
        "first_try": "First try",
        "share_of_most": "Parcels",
        "with_photo": "Photos",
    }
    shown = [row | {"stars": round(row["stars"] * 20)} for row in rows]
    records = [
        {"axis": label} | {row["driver"]: row[key] for row in shown}
        for key, label in axes.items()
    ]
    # First names, because the legend of five drivers has little room
    names = {row["driver"]: row["driver"].split()[0] for row in rows}
    columns = {
        "driver": "Driver",
        "on_time": "On time %",
        "stars": "Stars",
    }
    return Card(
        widgets=[
            Header(text="Drivers this week", subtitle="Since Monday, without today"),
            RadarChart.from_records(
                records,
                labels="axis",
                series=names,
                max=100,
                text="In percent. 100 is 5 stars, or the most parcels.",
            ),
            Table.from_records(rows, columns=columns),
        ]
    )


@cards.tool("show_delays")
def delays(day: Any) -> Card | None:
    """
    Show how the delays grow over the day.

    Args:
        day (Any): The half hours and the sums, or why there are none.

    Returns:
        Card | None: The sums, and a line for the past and one for what is expected.
    """
    if not isinstance(day, dict):
        return None
    return Card(
        widgets=[
            Header(text="Delays today"),
            Metrics(
                items=[
                    Metric(
                        label="Delivered", value=f"{day['delivered']}/{day['stops']}"
                    ),
                    Metric(label="Will be late", value=day["late"]),
                    Metric(label="Without a van", value=day["without_van"]),
                ]
            ),
            LineChart.from_records(
                day["hours"],
                labels="time",
                series={"delivered": "Delivered", "expected": "Expected"},
                title="Minutes late, on average",
                unit="min",
            ),
        ]
    )


# --8<-- [end:figures]
