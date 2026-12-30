# Delivery Dispatch

Delivery Dispatch is the page of a person who plans the day of five parcel vans in one city. A map shows the vans and their routes, and an assistant beside it answers questions, moves stops to another van and books another time for a customer. The example shows:

- [simulated days](#simulated-days) of five vans, which fill a PostgreSQL database
- [cards with a map, charts and media](#cards), from the results of the agent's tools
- [an approval](#stops-of-a-broken-van) before stops move to another van
- [a form](#another-time-for-a-customer) with a day and a time
- [a page with a map of its own](#page-of-the-dispatcher), which changes when the agent changes something

=== "Web"

    ![The page of the dispatcher with a map of five vans: the dispatcher asks who can take the stops of the broken van, confirms the plan, and the map draws the new routes](../assets/moving/delivery-dispatch-web.gif)

=== "Terminal"

    ![The same chat in a terminal: a table shows the plan for the five stops of van 3, and the dispatcher confirms it](../assets/moving/delivery-dispatch-terminal.gif)

The voice message and the photos of a driver, then a chart that compares the drivers:

![The dispatcher asks what the driver said about the bakery, and gets a voice message with two photos, then a radar chart and a table of the five drivers](../assets/moving/delivery-dispatch-media-web.gif)

---

## Requirements

Docker has to run, and [Ollama](https://ollama.com/) needs the model:

```bash
ollama pull qwen3.5:4b
```

`LLM_MODEL` names another model or provider. [Use a Language Model](index.md#use-a-language-model) lists the providers and their keys. The model needs tool calls.

---

## Runnable Example

The files are in [`examples/delivery_dispatch`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/delivery_dispatch). [odctl](https://jaehyeon.me/odctl/) starts the desflow server and PostgreSQL. `desflow remote` uploads the model of the vans to that server and runs it there:

=== "pip"

    ```bash
    # 1. Install ag-ui-kit in a virtual environment
    python -m venv .venv
    source .venv/bin/activate
    pip install ag-ui-kit

    # 2. Download the example, and install what it needs
    ag-ui-kit examples get delivery-dispatch
    cd delivery-dispatch
    pip install -r requirements.txt

    # 3. Start the desflow server and PostgreSQL
    odctl init
    odctl up desflow-lite

    # 4. Upload the vans to the server, and run their days
    desflow remote sim push dispatch.yaml --name delivery-dispatch
    desflow remote run start delivery-dispatch --wait

    # 5. Start the agent
    python agent.py
    ```

=== "uv"

    ```bash
    # 1. Install ag-ui-kit in a virtual environment
    uv venv
    source .venv/bin/activate
    uv pip install ag-ui-kit

    # 2. Download the example, and install what it needs
    ag-ui-kit examples get delivery-dispatch
    cd delivery-dispatch
    uv pip install -r requirements.txt

    # 3. Start the desflow server and PostgreSQL
    odctl init
    odctl up desflow-lite

    # 4. Upload the vans to the server, and run their days
    desflow remote sim push dispatch.yaml --name delivery-dispatch
    desflow remote run start delivery-dispatch --wait

    # 5. Start the agent
    python agent.py
    ```

On Windows, `.venv\Scripts\activate` takes the place of `source .venv/bin/activate`. The page of the desflow server at `http://127.0.0.1:8090` shows the run, with the login `user` and `password`.

Then open one of the chats in a second terminal. The web page is at `http://127.0.0.1:8080`:

```bash
source .venv/bin/activate
cd delivery-dispatch
python web.py       # in the browser
python terminal.py  # in the terminal
```

Send "Which deliveries are late?". The table and the sums come from the database:

```text
┃ Which deliveries are late?

✓ Look for late deliveries

    Late deliveries
    5 stuck on van 3, 4 late on van 4, 3 late on van 2

    Customer             Van   Late by
    ──────────────────────────────────
    Blue Kettle Diner      3   no van
    Emil Novotny           3   no van
    Wild Oak Framing       3   no van
    Grace Tillman          3   no van
    Silver Lane Hotel      3   no van
    Paula Greer            4   31 min
    Victor Hale            2   23 min
    Little Owl Nursery     4   22 min
    Evergreen Pharmacy     4   20 min
    Paper Moon Toys        2   17 min
    Oscar Bloom            4   12 min
    Rosa Miller            2   7 min

  5 stuck on van 3, 4 late on van 4, 3 late on van 2.
```

`DISPATCH_DB` names another PostgreSQL, such as `postgresql://user:password@127.0.0.1:5432/odctl`. `python database.py` takes back every change of the dispatcher. `odctl down --all` stops the services and removes their containers, with the data in them.

---

## Walkthrough

Open `http://127.0.0.1:8080`. It is Thursday, 10:52. The traffic is slow, and van 3 has broken down with five open stops.

These steps repeat the first picture:

1. Send "Van 3 broke down. Who can take its stops?". A table shows a van and a new time for each of the five stops. The list below it can give all of them to one van instead.
2. Click "Move the stops". The chat asks before a route changes.
3. Click "Yes, please". The map draws the new routes, and nobody is without a van any more.

`python database.py` takes back every change, so the steps can be tried again.

**Drivers:** "What did the driver say about the bakery stop?" brings a voice message with its words and photos, and "How are the drivers doing this week?" compares the five drivers. Both are in the second picture above.

**Late deliveries:** "Which deliveries are late?" lists them with their vans. A click on a row of the page's table asks about that delivery:

![The page of the dispatcher with the map of the five vans, and beside it a table of twelve late deliveries, five of them without a van](../assets/images/delivery-dispatch-late.png)

**One van:** "Where is van 3?" shows its breakdown, a map of the open stops and the events of its day. "Find other vans" leads to the plan of step 1:

![The chat shows the day of van 3: the breakdown at 10:12, the last delivery, and five stops without a van above the button Find other vans](../assets/images/delivery-dispatch-van.png)

**Another time:** "Move the Miller delivery to tomorrow afternoon." opens a form with the day and the time filled in. "Book it" changes the route:

![The form with a new day and a new time for Rosa Miller, and the note for the driver](../assets/images/delivery-dispatch-booking.png)

**Loading dock:** "How do I unload at the clinic?" shows the note for the driver, the photos of the delivery and a film of the way:

![The chat with the delivery to the clinic: the note for the driver, two photos, and a film of the way to the loading dock](../assets/images/delivery-dispatch-film.png)

**Delays:** "Are we falling behind?" draws the delays of the day, and what is expected next:

![The chat with a line chart of the delays by hour, and the expected delays of the next hours](../assets/images/delivery-dispatch-delays.png)

---

## Simulated Days

A [desflow](https://jaehyeon.me/desflow/) model simulates the deliveries since Monday and the routes of Thursday. Two things go wrong on Thursday: a drive takes longer from 09:15, and van 3 breaks down at 10:12.

```yaml title="examples/delivery_dispatch/dispatch.yaml:model"
resources:
  # Each van has one driver, who does one stop after the other
  vans: {family: true, queue: priority}

variables:
  traffic: 1.0

services:
  # A stop takes 15 minutes on average: park, find the door, hand over, scan
  handing_over: {dist: gamma, shape: 9, scale: 100}

scenario:
  # From 09:15 on Thursday, a drive takes longer
  - {at: 73.25 hours, path: Dispatch.variables.traffic, value: 1.8}

tasks:
  plan:
    payload: {}
    attributes: [van, customer, street, lat, lon, due, note, video]
    next: deliver
  deliver:
    resource: {of: vans, key: attr.van}
    priority: 1
    vars:
      at_the_door: {gen: sample, service: handing_over}
    service_time: attr.drive * 60 * registry["Dispatch.variables.traffic"] + at_the_door
    payload: null
    next: delivered
  delivered:
    payload: {}
    attributes: [left_at, message, words]
  # The driver calls, finishes the stop, and then the van waits for the workshop
  report_breakdown:
    payload: {}
    attributes: [van, reason]
    next: wait_for_workshop
  wait_for_workshop:
    resource: {of: vans, key: attr.van}
    priority: 0
    service_time: 8 hours
    payload: null
```

The model writes four tables in the schema `dispatch`: `stops`, `deliveries`, `breakdowns` and `past_deliveries`. The newest delivery is the present, so the example shows the same Thursday whenever it runs. All people and streets are invented.

The dispatcher's changes go into a table of their own. A new run of the simulation leaves it as it is:

```python title="examples/delivery_dispatch/database.py:prepare"
_CHANGES = """
CREATE TABLE IF NOT EXISTS dispatch.changes (
    stop TEXT PRIMARY KEY, van INTEGER, day TEXT, due TEXT, note TEXT
)
"""


def prepare() -> None:
    """
    Make the table of the dispatcher, if the other program has not made it yet.

    Raises:
        SystemExit: PostgreSQL does not answer.
    """
    try:
        with _opened() as db:
            # The agent and the page can start at the same moment, and one waits here
            _lock(db)
            db.execute("CREATE SCHEMA IF NOT EXISTS dispatch")
            db.execute(_CHANGES)
    except psycopg.OperationalError as error:
        raise SystemExit(
            f"PostgreSQL does not answer. Start it: odctl up desflow-lite\n{error}"
        ) from error


def _lock(db: Any) -> None:
    """Let one program at a time change the routes, until its work is written."""
    db.execute("SELECT pg_advisory_xact_lock(1002)")
```

`routes.py` puts the open stops of each van in order, and expects a time for each of them, in the slow traffic of this day. A delivery is late when that time is after the time that the customer was promised.

---

## Agent

The instructions name the tool for each kind of question, which a small model needs. A second part tells the model the time, the dates and the drivers, so it can work out "tomorrow afternoon" or "Chloe's van":

```python title="examples/delivery_dispatch/agent.py:agent"
agent = Agent(
    language_model(),
    name="delivery_dispatch",
    # DeferredToolRequests lets a run end with a question for the dispatcher
    output_type=[str, DeferredToolRequests],
    capabilities=[PrepareTools(offer), Hooks(before_model_request=ready_answer)],
    instructions=(
        "You help the dispatcher of parcel vans. Answer in one or two short sentences, "
        "without a list. The interface shows the result of each tool as a card, so say "
        "only what matters most, and never write the name of a tool. "
        "Call one tool for each question:\n"
        "- who is late, or which deliveries are: late_deliveries\n"
        "- where a van is, or how its day goes: show_van\n"
        "- who can take the stops of a van: find_vans, which changes nothing\n"
        "- move all stops of one van to other vans: move_stops\n"
        "- one customer, their parcel, its photos, or what the driver said about it: "
        "show_delivery\n"
        "- how to unload at a place, such as the clinic: show_delivery, which has the "
        "film of the way\n"
        "- another day or time for a customer: move_form\n"
        "- a message that starts with Book: move_delivery\n"
        "- how the drivers do this week: compare_drivers\n"
        "- whether we fall behind, as a chart: show_delays\n"
        "A place such as the school or the clinic is a customer, and one word finds it, so "
        "never ask which customer is meant. The interface asks for the approval, so never "
        "ask for it yourself. For thanks or a greeting, call no tool."
    ),
)


@agent.output_validator
def call_the_tool(ctx: RunContext[object], answer: Any) -> Any:
    """Ask again when the model writes the call of a tool as text, and does not make it."""
    # What a tool has written can hold a note of a customer with any word in it
    if isinstance(answer, str) and answer != _ready_text(ctx.messages):
        for tools in agent.toolsets:
            names = tools.tools if isinstance(tools, FunctionToolset) else ()
            if set(names) & set(re.findall(r"\w+", answer)):
                raise ModelRetry("You wrote the name of a tool. Call that tool now.")
    return answer


@agent.instructions
def what_day_it_is() -> str:
    """Tell the model the present, so that it can work out what tomorrow afternoon means."""
    try:
        day = database.read_day()
    except database.NoRoutes as error:
        return f"Call no tool, and tell the user this: {error}"
    today = date.fromisoformat(day["date"])
    vans = [
        f"{van['van']} {van['driver']}{' (broken down)' * bool(van['breakdown'])}"
        for van in day["vans"]
    ]
    tomorrow = today + timedelta(days=1)
    return (
        f"It is {day['now']} on {today:%A}, {today}. Tomorrow is "
        f"{tomorrow:%A}, {tomorrow}. Morning means 10:00, and afternoon 14:00. "
        f"The vans and their drivers: {', '.join(vans)}."
    )
```

A small model often gets a figure wrong when it writes about a result, or says that something is booked when it is not. The tools therefore write the answer themselves, under `say`:

```python title="examples/delivery_dispatch/agent.py:read"
@agent.tool_plain
def late_deliveries() -> dict[str, Any]:
    """Show who is late: the deliveries that will be late, and those that have no van."""
    stops = _or_retry(database.read_day)["stops"]
    shown = ("customer", "van", "due", "expected", "minutes_late", "status")
    late = [stop for stop in stops if stop["status"] in ("late", "no van")]
    late.sort(key=lambda stop: (stop["status"] == "late", -stop["minutes_late"]))
    counts = Counter((stop["van"], stop["status"]) for stop in late)
    words = {"late": "late", "no van": "stuck"}
    # A small model counts badly, so the tool writes the answer
    parts = [
        f"{count} {words[status]} on van {van}"
        for (van, status), count in counts.items()
    ]
    return {
        "stops": [{key: stop[key] for key in shown} for stop in late],
        "say": f"{', '.join(parts) or 'Every delivery is on time'}.",
    }


@agent.tool_plain
def show_van(van: int) -> dict[str, Any]:
    """Show where a van is, its next stops, and its day so far."""
    details = _or_retry(database.read_van, van)
    last, left = details["last_stop"], details["stops"] - details["done"]
    if details["breakdown"]:
        time = details["breakdown"]["time"]
        say = f"Van {van} broke down at {time}. Its last stop was {last}."
    elif left:
        say = f"Van {van} is on the way from {last} to {details['next']}."
    else:
        say = f"Van {van} has finished. Its last stop was {last}."
    return details | {"say": f"{say} {left} stops are open."}


@agent.tool_plain
def show_delivery(customer: str) -> dict[str, Any]:
    """Show the delivery of one customer, such as "bakery", with all that the driver sent."""
    stop = _or_retry(database.find_stop, customer)
    say = _when(stop)
    if stop["words"]:
        say += f" The driver said: {stop['words']}"
    if stop["note"]:
        say += f" Note: {stop['note']}."
    return stop | {"say": say}


def _when(stop: dict[str, Any]) -> str:
    """Say when a customer got the parcel, or when it comes."""
    name, due = stop["customer"], stop["due"]
    if stop["delivered"]:
        late = stop["minutes_late"]
        how = f"{late} minutes late" if late else "on time"
        return f"{name} got the parcel today at {stop['delivered']}, {how}."
    if stop["day"]:
        return f"{name} gets the parcel on {name_of_day(stop['day'])} at {due}."
    if stop["expected"]:
        van, expected = stop["van"], stop["expected"]
        text = f"Van {van} brings the parcel of {name} at about {expected}."
        return f"{text} It is due at {due}."
    return f"The parcel of {name} still has no van. It is due at {due}."
```

`ready_answer` sends that sentence, and the model is not asked a second time. After a "no" it does the same. The model chooses the tool and its arguments, and writes only what no tool has written, such as a greeting or why something is not possible:

```python title="examples/delivery_dispatch/agent.py:ready"
async def ready_answer(
    ctx: RunContext[object], request: ModelRequestContext
) -> ModelRequestContext:
    """Answer in place of the model when the tools have written the answer already."""
    if text := _ready_text(ctx.messages):
        raise SkipModelRequest(ModelResponse(parts=[TextPart(content=text)]))
    return request


def _ready_text(messages: Sequence[ModelMessage]) -> str:
    """Join the answers of the last tools, or return nothing when one of them has none."""
    last = [message for message in messages if isinstance(message, ModelRequest)][-1]
    results = [part for part in last.parts if isinstance(part, ToolReturnPart)]
    answers = [_answer_of(result) for result in results]
    return " ".join(answers) if all(answers) else ""


def _answer_of(result: ToolReturnPart) -> str:
    if result.outcome == "denied":
        return "All right, nothing has changed."
    return result.content.get("say", "") if isinstance(result.content, dict) else ""
```

`offer` chooses the tools that the model sees in each step. It holds one of them back until the dispatcher has sent the [form](#another-time-for-a-customer):

```python title="examples/delivery_dispatch/agent.py:offer"
async def offer(
    ctx: RunContext[object], tools: list[ToolDefinition]
) -> list[ToolDefinition]:
    """Hide `move_delivery` until the dispatcher has sent a form, so that a form comes first."""
    # It then stays, because pydantic-ai tells the model about each tool that goes away
    if any(text.startswith("Book ") for text in _written(ctx.messages)):
        return tools
    return [tool for tool in tools if tool.name != "move_delivery"]


def _written(messages: Sequence[ModelMessage]) -> list[str]:
    """List what the dispatcher has written."""
    return [
        str(part.content)
        for message in messages
        for part in message.parts
        if isinstance(part, UserPromptPart)
    ]
```

The endpoint also serves the photos, the voice message and the film, because a card shows them by their address. `once` ends an answer at a mark that Ollama sometimes leaves in it, because the model then writes the same answer a second time. It also cuts a tool call that the model writes as text, and `call_the_tool` makes the model try again. `MOST_REQUESTS` stops a model that calls tools without an end, and `plainly` keeps the text of an error out of the chat:

```python title="examples/delivery_dispatch/agent.py:endpoint"
MEDIA = Path(__file__).parent / "media"
# Keeps the messages of each thread on this side. An approval then continues from the
# call that the agent really made, and not from what a client sends back.
conversations = InMemoryConversationStore()
# A run is stopped after this many requests to the model, which could call tools forever
MOST_REQUESTS = 10
THOUGHT_END = "</think>"


async def once(events: AsyncIterator[BaseEvent]) -> AsyncIterator[BaseEvent]:
    """End an answer where a small model writes it again, or writes a tool call as text."""
    written: set[str] = set()
    ended: set[str] = set()
    async for event in events:
        if isinstance(event, TextMessageContentEvent):
            words, mark, rest = event.delta.partition(THOUGHT_END)
            # Before the mark there can also be nothing, and the answer comes after it
            if event.message_id not in written and not words.strip():
                words = rest if mark else words
                mark = ""
            words, code, _ = words.partition("```")
            if event.message_id in ended:
                continue
            if mark or code:
                ended.add(event.message_id)
            if words.strip():
                written.add(event.message_id)
            if not words:
                continue
            event = event.model_copy(update={"delta": words})
        yield event


async def plainly(events: AsyncIterator[BaseEvent]) -> AsyncIterator[BaseEvent]:
    """Show a sentence in place of the text of an error, which goes to the log."""
    async for event in events:
        if isinstance(event, RunErrorEvent):
            print(f"The run failed: {event.message}")
            text = "The assistant could not finish this. Please try again."
            event = event.model_copy(update={"message": text})
        yield event


async def run(request: Request) -> Response:
    """Answer one AG-UI run."""
    adapter = await AGUIAdapter.from_request(
        request, agent=agent, conversation_store=conversations
    )
    # The store counts the requests of the whole conversation
    thread = await conversations.load(adapter.run_input.thread_id)
    before = thread.usage.requests if thread else 0
    limits = UsageLimits(request_limit=before + MOST_REQUESTS)
    events = adapter.run_stream(usage_limits=limits)
    return adapter.streaming_response(plainly(once(events)))


app = Starlette(
    routes=[
        Route("/", run, methods=["POST"]),
        # The photos, the voice messages and the films that the cards show
        Mount("/media", StaticFiles(directory=MEDIA)),
    ]
)

if __name__ == "__main__":
    database.prepare()
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

---

## Cards

Each tool has a [card function](../guides/cards-and-widgets.md) in `cards.py`, and the web page and the terminal use the same ones. The card of a van has figures, a map and a timeline. A van that is broken gets a warning and a button, and its map has no line, because nobody drives the route:

```python title="examples/delivery_dispatch/cards.py:van"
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
```

The value of the button is the next message of the dispatcher. The card of a delivery shows what the driver sent, with a gallery, a player for the voice message and a film:

```python title="examples/delivery_dispatch/cards.py:delivery"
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
        url = f"{AGENT}/media/{stop['message']}"
        parts.append(Audio(url=url, title="Voice message of the driver"))
    if stop["words"]:
        parts.append(Text(text=f"“{stop['words']}”"))
    if stop["delivered"]:
        parts.append(Gallery(images=_photos(stop)))
    if stop["video"]:
        url = f"{AGENT}/media/{stop['video']}"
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
            url=f"{AGENT}/media/{file}.png",
            alt=f"The parcel at the {place.lower()}",
            caption=place,
        ),
        Picture(
            url=f"{AGENT}/media/label.png",
            alt="The label of the parcel, scanned",
            caption="Label",
        ),
    ]
```

The map needs a server for its tiles, which the option `media` names. The example uses the one of OpenStreetMap, whose [rules](https://operations.osmfoundation.org/policies/tiles/) forbid heavy use. A page with many visitors names another server:

```python title="examples/delivery_dispatch/chat.py:media"
media = Media(
    # The agent serves the photos, which a terminal then draws too
    picture_hosts=["127.0.0.1"],
    map_tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    map_credit="© OpenStreetMap contributors",
    map_credit_url="https://www.openstreetmap.org/copyright",
)
```

---

## Stops of a Broken Van

`find_vans` only reads. For each stop it chooses the van whose customers then wait least:

```python title="examples/delivery_dispatch/routes.py:plan"
def plan(
    vans: list[dict[str, Any]], stops: list[dict[str, Any]], now: int
) -> dict[str, int]:
    """
    Find the van for each stop that makes the customers wait least.

    Args:
        vans (list[dict[str, Any]]): The vans that drive, each with its open `stops`.
        stops (list[dict[str, Any]]): The stops that need another van.
        now (int): The present, in minutes after midnight.

    Returns:
        dict[str, int]: The number of the van for the id of each stop.
    """
    routes = {van["van"]: list(van["stops"]) for van in vans}
    chosen = {}
    for stop in stops:
        costs = {}
        for van in vans:
            before = _cost(van, routes[van["van"]], now)
            after = _cost(van, [*routes[van["van"]], stop], now)
            costs[van["van"]] = after - before
        best = min(costs, key=lambda number: costs[number])
        chosen[stop["id"]] = best
        routes[best].append(stop)
    return chosen


def _cost(van: dict[str, Any], stops: list[dict[str, Any]], now: int) -> float:
    """Add up the minutes that the customers wait, and a little for a longer route."""
    times = route(van, stops, now)
    waits = sum(max(0, time - stop["due"]) for stop, time in times)
    return waits + (0.2 * times[-1][1] if times else 0)
```

`move_stops` changes the routes. It checks the vans first, and raises `ApprovalRequired` when they are right, so the run ends with an [approval](../guides/approvals.md). The dispatcher then answers with one of two buttons. After a "no", `ready_answer` ends the run, so the model cannot ask a second time:

```python title="examples/delivery_dispatch/agent.py:stops"
@agent.tool_plain
def find_vans(broken_van: int) -> dict[str, Any]:
    """Work out which vans can take the open stops of a van. Nothing changes."""
    proposal = _or_retry(database.propose, broken_van)
    vans = ", ".join(str(van["van"]) for van in proposal["can_take"])
    say = f"These vans can help: {vans}. Choose one, or take the plan. Nothing has moved yet."
    return proposal | {"say": say}


# The plan that each waiting call has shown to the dispatcher, by the id of the call
plans: dict[str | None, dict[str, int]] = {}


@agent.tool
def move_stops(
    ctx: RunContext[object], from_van: int, to_van: int | Literal["plan"] = "plan"
) -> dict[str, Any]:
    """Move all open stops of a van, by the plan of find_vans or to one van that the user names."""
    single = None if to_van == "plan" else to_van
    approved = plans.pop(ctx.tool_call_id, {})
    if ctx.tool_call_approved:
        moved = _or_retry(database.move_stops, from_van, single, approved)
        if moved is not None:
            say = f"Done. The {len(approved)} stops of van {from_van} have a new van."
            return dict(moved) | {"say": say}
    # Refuses a wrong van before the dispatcher is asked. After an approval, the routes
    # have changed, and the dispatcher is asked again with the new plan
    proposal = _or_retry(database.propose, from_van, single)
    plans[ctx.tool_call_id] = database.van_of_each(proposal)
    raise ApprovalRequired
```

The routes can change while the approval is open, for example from a second tab. `plans` therefore keeps the plan that the dispatcher sees. The database takes a lock, works out the plan again and compares the two. When they differ, nothing moves, and the dispatcher is asked again with the new plan:

```python title="examples/delivery_dispatch/database.py:move_stops"
def propose(number: int, to_van: int | None = None) -> dict[str, Any]:
    """
    Work out who takes the open stops of a van. Nothing changes.

    Args:
        number (int): The van that gives its stops away.
        to_van (int | None): The van that takes all of them, or None for a plan.

    Returns:
        dict[str, Any]: The `moves`, each with the van and the time that is expected.

    Raises:
        ValueError: A van does not exist or does not drive, or no stop is open.
    """
    return _proposal(_today(), number, to_van)


def move_stops(
    number: int, to_van: int | None, approved: dict[str, int]
) -> dict[str, Any] | None:
    """
    Give the open stops of a van to the vans that the dispatcher has approved.

    Args:
        number (int): The van that gives its stops away.
        to_van (int | None): The van that takes all of them, or None for a plan.
        approved (dict[str, int]): The van for the id of each stop.

    Returns:
        dict[str, Any] | None: The proposal, which is now the plan. None when the routes
            have changed since the approval, and then nothing moves.

    Raises:
        ValueError: A van does not exist or does not drive, or no stop is open.
    """
    with _opened() as db:
        _lock(db)
        proposal = _proposal(_day(db), number, to_van)
        if van_of_each(proposal) != approved:
            return None
        for move in proposal["moves"]:
            db.execute(
                "INSERT INTO dispatch.changes (stop, van) VALUES (%s, %s) "
                "ON CONFLICT (stop) DO UPDATE SET van = excluded.van",
                [move["id"], move["to_van"]],
            )
    return proposal


def van_of_each(proposal: dict[str, Any]) -> dict[str, int]:
    """
    Say which van takes which stop.

    Args:
        proposal (dict[str, Any]): What `propose` returns.

    Returns:
        dict[str, int]: The van for the id of each stop.
    """
    return {move["id"]: move["to_van"] for move in proposal["moves"]}
```

---

## Another Time for a Customer

`move_form` returns what the form shows, and changes nothing. `move_delivery` books the time. The model sees that tool only after a message that starts with "Book", which the form writes:

```python title="examples/delivery_dispatch/agent.py:delivery"
@agent.tool_plain
def move_form(customer: str, day: date, time: str) -> dict[str, Any]:
    """Show a form with a new day and a new time such as 14:00. The next message has the answers."""
    stop = _or_retry(database.find_stop, customer)
    if stop["delivered"]:
        raise ModelRetry(f"{stop['customer']} got the parcel at {stop['delivered']}.")
    today = date.fromisoformat(_or_retry(database.read_day)["date"])
    return {
        "customer": stop["customer"],
        "due": stop["due"],
        "note": stop["note"] or "",
        "today": str(today),
        "last_day": str(today + timedelta(days=database.DAYS_AHEAD)),
        "day": day.isoformat(),
        "time": time,
        "say": "Please check the day and the time. Nothing is booked yet.",
    }


# The message that the form writes: customer, day, time and note
FORM = re.compile(r"Book (.+?) for (\S+) at (\S+)\.(?: Note: (.*))?", re.DOTALL)


@agent.tool
def move_delivery(
    ctx: RunContext[object], customer: str, day: date, time: str, note: str = ""
) -> dict[str, Any]:
    """Book the day, the time and the note that the user has sent with the form."""
    name = _or_retry(database.find_stop, customer)["customer"]
    form = FORM.fullmatch(_written(ctx.messages)[-1])
    # The dispatcher has just written these four values, so there is no second question
    is_written = form is not None and form.groups("") == (name, str(day), time, note)
    if not is_written and not ctx.tool_call_approved:
        raise ApprovalRequired
    # An empty box of the form takes the note away. Elsewhere, no note leaves it as it is
    kept = note if is_written else note or None
    moved = _or_retry(database.move_delivery, name, str(day), time, kept)
    return moved | {"say": f"Done. {_when(moved)}"}
```

The dispatcher has chosen the day, the time and the note in the form, so there is no second question. An approval appears whenever the message is not the one of the form, or when the model has changed one of its four values. It shows the full name of the customer and the note.

The buttons of the two cards run functions of the interface. They turn the answers into a message that a person could have written:

```python title="examples/delivery_dispatch/cards.py:actions"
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
```

`database.move_delivery` checks the time again: the vans drive from 08:00 to 18:00, within the next 14 days, and a delivered parcel does not move.

---

## Page of the Dispatcher

`web.chat` is one column of a NiceGUI page. The rest of the page reads the same database, and asks it every two seconds whether something has changed. On a phone the parts stand below each other:

```python title="examples/delivery_dispatch/web.py:page"
@ui.page("/")
def page() -> None:
    """Show the vans, the map and the stops, with the assistant at the right."""
    ui.colors(primary="#2563eb")
    ui.query("body").classes("bg-slate-50 dark:bg-zinc-950")
    ui.query(".nicegui-content").classes("p-0")
    ui.add_css(_CSS)
    # On a phone (max-lg) the parts stand below each other, with the assistant at the end
    with ui.row().classes(
        "w-full h-screen no-wrap gap-0 max-lg:flex-col max-lg:h-auto"
    ):
        content = ui.column().classes(
            "grow min-w-0 h-full gap-0 no-wrap max-lg:w-full max-lg:h-auto"
        )
        assistant = ui.column().classes(
            f"w-[380px] xl:w-[420px] shrink-0 h-full border-l {_PANEL} "
            "max-lg:w-full max-lg:h-dvh max-lg:border-l-0 max-lg:border-t"
        )
        with assistant:
            session = web.chat(AGENT, **options)

    async def ask(text: str) -> None:
        # Moves only a page on which the assistant is out of sight
        ui.run_javascript(
            f"getHtmlElement({assistant.id}).scrollIntoView("
            '{behavior: "smooth", block: "nearest"})'
        )
        try:
            await session.send(text)
        except ChatBusyError as error:  # the assistant works, or waits for an answer
            ui.notify(str(error))

    with content:
        board = Board(ask)
    ui.timer(2.0, board.refresh)
```

`Board` draws again only when the day differs from the one on the page. The map and the table then stay as they are while nothing happens. A line above the map says when the database does not answer. The page follows the light or dark mode of the system until somebody presses the button of `web.draw_mode_button`:

```python title="examples/delivery_dispatch/web.py:board"
class Board:
    """The part of the page that shows the day, and draws it again when it changes."""

    def __init__(self, ask: Callable[[str], Any]) -> None:
        """
        Draw the empty page. `refresh` reads the routes, also for the first time.

        Args:
            ask (Callable[[str], Any]): Sends a message to the assistant.
        """
        self.ask = ask
        self.day: dict[str, Any] | None = None
        self.van: int | None = None
        """The van that the dispatcher has chosen in the list, or None for all."""
        with ui.row().classes(
            f"w-full items-center no-wrap gap-4 px-5 py-3 border-b {_PANEL}"
        ):
            self.top = ui.row().classes("grow items-center gap-x-6 gap-y-1")
            web.draw_mode_button()
        with ui.row().classes("w-full grow min-h-0 no-wrap gap-0 max-lg:flex-col"):
            self.vans = ui.column().classes(
                f"w-56 xl:w-60 shrink-0 h-full overflow-auto p-3 gap-2 border-r {_EDGE} "
                "no-wrap max-lg:flex-row max-lg:w-full max-lg:h-auto max-lg:border-r-0"
            )
            with ui.column().classes(
                "grow min-w-0 h-full gap-0 no-wrap max-lg:w-full max-lg:h-auto"
            ):
                self.problem = ui.label().classes(
                    "w-full px-4 py-2 text-sm font-medium bg-amber-50 text-amber-900 "
                    "dark:bg-amber-950 dark:text-amber-100"
                )
                self.problem.set_visibility(False)
                self.alert = ui.column().classes("w-full gap-0")
                self.map = RouteMap()
                self.filter = ui.toggle(
                    ["All", "Late", "Open", "Delivered"], value="All"
                )
                self.filter.props(
                    "no-caps unelevated dense toggle-color=primary padding='2px 12px'"
                )
                self.filter.classes("mx-4 mt-3 shrink-0")
                self.table = _stops_table()
        self.filter.on_value_change(self.draw_stops)
        self.table.on(
            "row-click",
            lambda event: self.ask(f"Show me the delivery of {event.args}."),
            js_handler="(event, row) => emit(row.customer)",
        )

    async def refresh(self) -> None:
        """Read the day, which the assistant may have changed, and draw what is new."""
        day, problem = self.day, ""
        try:
            # In a thread, so that a slow database does not stop the other pages
            day = await run.io_bound(database.read_day)
        except database.NoRoutes as error:
            # The routes that come next are drawn, also when they are the same
            self.day = day = None
            problem = str(error)
        except psycopg.Error:
            problem = "The database does not answer. The page tries again."
            if self.day:
                problem += f" It shows the routes as they were at {self.day['now']}."
        self.problem.set_text(problem)
        self.problem.set_visibility(bool(problem))
        if day != self.day:
            self.day = day
            self.draw()

    def choose(self, van: int) -> None:
        """
        Show one van alone, or all of them after a second click.

        Args:
            van (int): The number of the van.
        """
        self.van = None if self.van == van else van
        self.draw()

    def draw(self) -> None:
        """Draw every part of the page."""
        if self.day is None:
            return
        self.top.clear()
        with self.top:
            draw_top(self.day)
        self.vans.clear()
        with self.vans:
            for van in self.day["vans"]:
                draw_van(van, van["van"] == self.van, self.choose)
        self.alert.clear()
        with self.alert:
            self.draw_alert()
        self.map.draw(self.day, self.van)
        self.draw_stops()
```

The map of the page is `ui.leaflet` of NiceGUI. It has a line in the colour of each van, and a point for each stop: green when it is delivered in time, orange when it is late, and red when it has no van. An open stop that is on time is white. A click on a van in the list shows its route alone.
