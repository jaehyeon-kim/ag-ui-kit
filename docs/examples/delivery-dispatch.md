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

- **Docker** runs the desflow server and PostgreSQL.
- **A language model** that can call tools runs on this computer or in the cloud. `LLM_MODEL` names its provider and the model:

| Provider | `LLM_MODEL` | What it needs |
|---|---|---|
| [Ollama](https://ollama.com/), on this computer | `ollama:qwen3.5:4b`, the default | `ollama pull qwen3.5:4b`, and no key |
| Anthropic | `anthropic:claude-sonnet-5-6` | the key in `ANTHROPIC_API_KEY` |
| OpenAI | `openai:gpt-5.6-sol` | the key in `OPENAI_API_KEY` |
| Google | `google:gemini-3.8-flash` | the key in `GOOGLE_API_KEY` |

[Use a Language Model](index.md#use-a-language-model) shows how to set the key, and names more providers.

---

## Runnable Example

The files are in [`examples/delivery_dispatch`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/delivery_dispatch). [odctl](https://jaehyeon.me/odctl/) starts the desflow server and PostgreSQL. `load.py` uploads the model of the vans to that server, runs it there, and waits until the routes are in PostgreSQL:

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
    odctl up desflow-lite

    # 4. Load the routes
    python load.py

    # 5. Choose the language model, and start the agent
    export LLM_MODEL=ollama:qwen3.5:4b
    python agent.py
    ```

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
    odctl up desflow-lite

    # 4. Load the routes
    python load.py

    # 5. Choose the language model, and start the agent
    export LLM_MODEL=ollama:qwen3.5:4b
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

`DISPATCH_DB` names another PostgreSQL, such as `postgresql://user:password@127.0.0.1:5432/odctl`. `DESFLOW_URL`, `DESFLOW_USER` and `DESFLOW_PASSWORD` name another desflow server and its login, for `load.py`. `odctl down --all` stops the services and removes their containers, with the data in them.

---

## Walkthrough

Open `http://127.0.0.1:8080`. On the page it is Thursday, 10:52. The traffic is slow, and van 3 has broken down with five open stops.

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

The model writes four tables in the schema `dispatch`: `stops`, `deliveries`, `breakdowns` and `past_deliveries`. All people and streets are invented.

The newest delivery is the present, so the clock of the page stands at 10:52 on a Thursday. The model names no date. `load.py` chooses the start, so this is the newest Thursday that has reached 10:52, which can be today. `python load.py` moves the routes to a newer one, and takes back every change:

```python title="examples/delivery_dispatch/load.py:start_of"
def start_of(now: datetime) -> datetime:
    """
    Choose the start of the simulation, a Monday whose Thursday is the day on the page.

    Args:
        now (datetime): The present.

    Returns:
        datetime: 08:00 on the Monday before the newest Thursday.
    """
    # The routes stand still at 10:52, and that is never in the future
    day = now.date() - timedelta(days=now.time() < clock_time(10, 52))
    thursday = day - timedelta(days=(day.weekday() - 3) % 7)
    return datetime.combine(thursday - timedelta(days=3), clock_time(8))
```

The dispatcher's changes go into a table of their own, which `load.py` and `python database.py` empty:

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

The endpoint also serves the photos, the voice message and the film, which the [cards](#cards) in the terminal take from it. `once` ends an answer at a mark that Ollama sometimes leaves in it, because the model then writes the same answer a second time. It also cuts a tool call that the model writes as text, and `call_the_tool` makes the model try again. `MOST_REQUESTS` stops a model that calls tools without an end, and `plainly` keeps the text of an error out of the chat:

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
        # The photos, the voice messages and the films, for the terminal
        Mount("/media", StaticFiles(directory=MEDIA)),
    ]
)

if __name__ == "__main__":
    database.prepare()
    port = int(os.environ.get("AGENT_PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port)
```

---

## Cards

Each tool has a [card function](../guides/results-and-interfaces/cards-and-widgets.md) in `cards.py`, and the web page and the terminal use the same ones. The card of a van has figures, a map and a timeline. A van that is broken gets a warning and a button, and its map has no line, because nobody drives the route:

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
```

A card names a file by its address, which has to work where the card is shown. The terminal takes the files from the agent. A browser may reach the page and not the agent, so the page serves the same files itself, and `use_media` gives its address to the cards:

```python title="examples/delivery_dispatch/web.py:media"
# A browser may reach this page and not the agent, so the page serves the files too
app.add_static_files("/media", Path(__file__).parent / "media")


def media_of_page() -> str:
    """Write the address of the files as the browser of this page sees it."""
    request = ui.context.client.request
    # A proxy that gives the page a path names it in this header
    path = request.headers.get("X-Forwarded-Prefix", "")
    return f"{request.url.scheme}://{request.url.netloc}{path}/media"


use_media(media_of_page)
```

The map needs a server for its tiles, which the option `media` names. The example uses the one of OpenStreetMap, whose [rules](https://operations.osmfoundation.org/policies/tiles/) forbid heavy use. A page with many visitors names another server:

```python title="examples/delivery_dispatch/chat.py:media"
media = Media(
    # The agent serves the photos, which a terminal then draws too
    picture_hosts=[urlsplit(AGENT).hostname or ""],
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

`move_stops` changes the routes. It checks the vans first, and raises `ApprovalRequired` when they are right, so the run ends with an [approval](../guides/agents/approvals.md). The dispatcher then answers with one of two buttons. After a "no", `ready_answer` ends the run, so the model cannot ask a second time:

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

---

## Full Files

`ag-ui-kit examples get delivery-dispatch` downloads these files, and the pictures, the sound and the film in the folder `media`:

??? example "dispatch.yaml"

    ```yaml title="examples/delivery_dispatch/dispatch.yaml"
    # Four days of a parcel service in Denver, which desflow writes to PostgreSQL: the deliveries since
    # Monday, and the routes of today, a Thursday, until late in the morning. The traffic gets slow, and
    # van 3 breaks down. All people and streets are invented. load.py runs it, and gives it the
    # Monday on which it starts.
    simulation:
      sim_id: Dispatch
      factor: 0  # as fast as the computer allows
      random_seed: 7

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
      # The deliveries from Monday to Wednesday, between 08:00 and 17:00
      on_duty:
        payload: null
        next: {when: [{condition: t < 259200 and t % 86400 < 32400, task: past_delivery}]}
      past_delivery:
        vars:
          late: {gen: normal, mean: {gen: attr, name: late}, std: 9}
          chance: {gen: repeat, times: 3, value: {gen: uniform, low: 0, high: 100}}
        payload:
          number: {gen: sequence, start: 1}
          minutes_late: {gen: expr, expr: "int(max(0, late))"}
          first_try: {gen: expr, expr: "int(chance[0] < attr.first_try)"}
          photo: {gen: expr, expr: "int(chance[1] < attr.photo)"}
          stars: {gen: switch, on: {gen: expr, expr: "chance[2] - attr.five_stars"},
                  cases: [{max: 0, value: 5}, {max: 12, value: 4}], default: 3}
        attributes: [van, driver]

    arrivals:
      since_monday:
        # Each driver delivers a parcel every 22 minutes on average
        gap: {gen: sample, dist: exponential, mean: 22 min}
        spawn: on_duty
        # late is in minutes, and below 0 in good time. The last three are chances in percent
        keys:
          van-1: {van: 1, driver: Maya Torres, late: -8, first_try: 94, photo: 97, five_stars: 85}
          van-2: {van: 2, driver: Ben Carver, late: -2, first_try: 88, photo: 70, five_stars: 70}
          van-3: {van: 3, driver: Leo Novak, late: -6, first_try: 97, photo: 88, five_stars: 90}
          van-4: {van: 4, driver: Chloe Bennett, late: -10, first_try: 91, photo: 99, five_stars: 80}
          van-5: {van: 5, driver: Sam Okafor, late: 5, first_try: 76, photo: 82, five_stars: 55}
      breakdown:
        first_at: 74.2 hours  # Thursday at 10:12
        gap: 0
        max_events: 1
        spawn: report_breakdown
        attributes: {van: 3, reason: The engine warning light is on and the van does not start.}
      stops:
        first_at: 72 hours  # Thursday at 08:00
        gap: 0
        max_events: 1
        spawn: plan
        attributes:
          note: null
          video: null
          message: null
          words: null
          left_at: {gen: weighted, options: {Front door: 5, Reception: 2, Parcel locker: 2}}
        # drive is the way from the stop before, in minutes
        keys:
          # Van 1
          101: {van: 1, customer: Ada Whitlow, street: 61 Larkwing Court,
            lat: 39.7615, lon: -104.9713, drive: 7, due: "08:45"}
          102: {van: 1, customer: Union Print Shop, street: 25 Cinder Path,
            lat: 39.7666, lon: -104.9903, drive: 5, due: "09:00"}
          103: {van: 1, customer: Marta Quill, street: 25 Quillfeather Street,
            lat: 39.7622, lon: -105.0095, drive: 5, due: "09:30"}
          104: {van: 1, customer: Seven Seas Books, street: 70 Cinder Path,
            lat: 39.748, lon: -105.0132, drive: 5, due: "09:45"}
          105: {van: 1, customer: Jonah Pell, street: 78 Old Kiln Road,
            lat: 39.7313, lon: -105.0197, drive: 6, due: "10:00"}
          106: {van: 1, customer: Old Mill Cafe, street: 80 Foxtail Lane,
            lat: 39.7194, lon: -105.0054, drive: 5, due: "10:30"}
          107: {van: 1, customer: City Clinic, street: 69 Quillfeather Street,
            lat: 39.7249, lon: -104.9922, drive: 4, due: "10:45",
            note: Use the loading dock behind the building, video: loading-dock.mp4}
          108: {van: 1, customer: Nina Farrow, street: 32 Bramblegate,
            lat: 39.7249, lon: -104.9778, drive: 4, due: "11:00"}
          109: {van: 1, customer: Harbor Tea House, street: 58 Bramblegate,
            lat: 39.732, lon: -104.9631, drive: 4, due: "11:15"}
          110: {van: 1, customer: Carl Dunmore, street: 83 Hazelmoor Avenue,
            lat: 39.7517, lon: -104.9619, drive: 7, due: "11:45"}
          # Van 2
          201: {van: 2, customer: Peter Vance, street: 60 Foxtail Lane,
            lat: 39.7333, lon: -104.947, drive: 15, due: "08:45"}
          202: {van: 2, customer: Green Door Yoga, street: 12 Millwheel Street,
            lat: 39.7307, lon: -104.9675, drive: 5, due: "09:15"}
          203: {van: 2, customer: Olga Brandt, street: 67 Hazelmoor Avenue,
            lat: 39.7143, lon: -104.9759, drive: 6, due: "09:30"}
          204: {van: 2, customer: Hilltop School, street: 15 Old Kiln Road,
            lat: 39.7002, lon: -104.9719, drive: 5, due: "10:00",
            note: Ring at the side gate}
          205: {van: 2, customer: Tom Ashby, street: 10 Tinker Lane,
            lat: 39.6908, lon: -104.9571, drive: 5, due: "10:15"}
          206: {van: 2, customer: Lena Marsh, street: 28 Thistledown Avenue,
            lat: 39.6915, lon: -104.9364, drive: 5, due: "10:30"}
          207: {van: 2, customer: Bright Smile Dental, street: 92 Old Kiln Road,
            lat: 39.6937, lon: -104.9184, drive: 5, due: "11:00"}
          208: {van: 2, customer: Rosa Miller, street: 27 Cinder Path,
            lat: 39.7035, lon: -104.9109, drive: 4, due: "11:15",
            note: Third floor and no lift}
          209: {van: 2, customer: Paper Moon Toys, street: 41 Juniper Steps,
            lat: 39.7186, lon: -104.9179, drive: 5, due: "11:30"}
          210: {van: 2, customer: Victor Hale, street: 17 Marlow Bend,
            lat: 39.7261, lon: -104.9251, drive: 3, due: "11:45"}
          # Van 3
          301: {van: 3, customer: Irene Castell, street: 9 Larkwing Court,
            lat: 39.771, lon: -105.0163, drive: 16, due: "08:45"}
          302: {van: 3, customer: Fern and Pot, street: 73 Copperfield Row,
            lat: 39.7845, lon: -105.0234, drive: 5, due: "09:15"}
          303: {van: 3, customer: Hugo Lindqvist, street: 95 Cinder Path,
            lat: 39.7891, lon: -105.035, drive: 3, due: "09:30"}
          304: {van: 3, customer: North Gate Garage, street: 16 Old Kiln Road,
            lat: 39.794, lon: -105.0508, drive: 4, due: "09:45"}
          305: {van: 3, customer: Sara Oduya, street: 36 Amberley Row,
            lat: 39.7798, lon: -105.0623, drive: 6, due: "10:15"}
          306: {van: 3, customer: Blue Kettle Diner, street: 40 Thistledown Avenue,
            lat: 39.7626, lon: -105.0743, drive: 7, due: "10:30"}
          307: {van: 3, customer: Emil Novotny, street: 79 Foxtail Lane,
            lat: 39.7588, lon: -105.0606, drive: 4, due: "10:45"}
          308: {van: 3, customer: Wild Oak Framing, street: 20 Copperfield Row,
            lat: 39.7527, lon: -105.0436, drive: 5, due: "11:15"}
          309: {van: 3, customer: Grace Tillman, street: 80 Juniper Steps,
            lat: 39.7544, lon: -105.0308, drive: 3, due: "11:30"}
          310: {van: 3, customer: Silver Lane Hotel, street: 11 Quillfeather Street,
            lat: 39.7615, lon: -105.0136, drive: 5, due: "11:45"}
          # Van 4
          401: {van: 4, customer: Dora Finch, street: 3 Bramblegate,
            lat: 39.7628, lon: -104.9166, drive: 11, due: "08:45"}
          402: {van: 4, customer: Second Spin Records, street: 18 Bramblegate,
            lat: 39.7468, lon: -104.9225, drive: 6, due: "09:15"}
          403: {van: 4, customer: Corner Bakery, street: 51 Marlow Bend,
            lat: 39.732, lon: -104.9141, drive: 5, due: "09:30",
            left_at: Neighbour, message: bakery.mp3,
            words: "The bakery was closed, so I left the parcel at the hair salon next door. They are open until six."}
          404: {van: 4, customer: Amir Haddad, street: 31 Amberley Row,
            lat: 39.7273, lon: -104.8951, drive: 5, due: "09:45"}
          405: {van: 4, customer: Eastside Vet, street: 22 Millwheel Street,
            lat: 39.724, lon: -104.8755, drive: 5, due: "10:15"}
          406: {van: 4, customer: Julia Renner, street: 89 Old Kiln Road,
            lat: 39.7364, lon: -104.8624, drive: 5, due: "10:30"}
          407: {van: 4, customer: Evergreen Pharmacy, street: 55 Tinker Lane,
            lat: 39.753, lon: -104.8584, drive: 6, due: "10:45"}
          408: {van: 4, customer: Oscar Bloom, street: 34 Copperfield Row,
            lat: 39.7578, lon: -104.8712, drive: 4, due: "11:15"}
          409: {van: 4, customer: Little Owl Nursery, street: 55 Amberley Row,
            lat: 39.7698, lon: -104.8856, drive: 5, due: "11:30"}
          410: {van: 4, customer: Paula Greer, street: 68 Marlow Bend,
            lat: 39.7683, lon: -104.9052, drive: 5, due: "11:45"}
          # Van 5
          501: {van: 5, customer: Milo Santos, street: 18 Copperfield Row,
            lat: 39.7247, lon: -105.0081, drive: 22, due: "09:00"}
          502: {van: 5, customer: Copper Pan Kitchen, street: 80 Bramblegate,
            lat: 39.7235, lon: -105.0263, drive: 5, due: "09:15"}
          503: {van: 5, customer: Ruth Ellery, street: 28 Millwheel Street,
            lat: 39.7149, lon: -105.0383, drive: 4, due: "09:45"}
          504: {van: 5, customer: South Park Library, street: 59 Copperfield Row,
            lat: 39.7063, lon: -105.0494, drive: 4, due: "10:00"}
          505: {van: 5, customer: Ben Okoro, street: 49 Saddler Street,
            lat: 39.6937, lon: -105.0494, drive: 4, due: "10:15"}
          506: {van: 5, customer: Lucky Clover Florist, street: 48 Marlow Bend,
            lat: 39.6822, lon: -105.0379, drive: 5, due: "10:30"}
          507: {van: 5, customer: Ella Voss, street: 86 Millwheel Street,
            lat: 39.6686, lon: -105.0188, drive: 7, due: "11:00"}
          508: {van: 5, customer: Anvil Bike Works, street: 19 Bramblegate,
            lat: 39.6797, lon: -105.0037, drive: 5, due: "11:15"}
          509: {van: 5, customer: Theo Marchetti, street: 47 Millwheel Street,
            lat: 39.6912, lon: -105.0045, drive: 4, due: "11:30"}
          510: {van: 5, customer: Rosewood Hotel, street: 78 Foxtail Lane,
            lat: 39.7032, lon: -105.0034, drive: 4, due: "12:00"}

    run: {until: 75 hours}

    egress:
      - type: Postgres
        when: {expr: "record.task == 'plan'"}
        config:
          # odctl sets POSTGRES_DSN for every simulation of its desflow server
          connection_dsn: ${POSTGRES_DSN}
          table_policy: drop_and_create
          tables:
            dispatch.stops:
              # event_id is the number of the stop
              columns:
                event_id: TEXT
                van: INTEGER
                customer: TEXT
                street: TEXT
                lat: DOUBLE PRECISION
                lon: DOUBLE PRECISION
                due: TEXT
                note: TEXT
                video: TEXT
              primary_key: event_id
      - type: Postgres
        when: {expr: "record.task == 'delivered'"}
        config:
          connection_dsn: ${POSTGRES_DSN}
          table_policy: drop_and_create
          tables:
            dispatch.deliveries:
              columns:
                event_id: TEXT
                timestamp: TEXT
                left_at: TEXT
                message: TEXT
                words: TEXT
              primary_key: event_id
      - type: Postgres
        when: {expr: "record.task == 'report_breakdown'"}
        config:
          connection_dsn: ${POSTGRES_DSN}
          table_policy: drop_and_create
          tables:
            dispatch.breakdowns:
              columns: {van: INTEGER, timestamp: TEXT, reason: TEXT}
              primary_key: van
      - type: Postgres
        when: {expr: "record.task == 'past_delivery'"}
        config:
          connection_dsn: ${POSTGRES_DSN}
          table_policy: drop_and_create
          tables:
            dispatch.past_deliveries:
              columns:
                number: INTEGER
                van: INTEGER
                driver: TEXT
                minutes_late: INTEGER
                stars: INTEGER
                first_try: INTEGER
                photo: INTEGER
              primary_key: number
    ```

??? example "load.py"

    ```python title="examples/delivery_dispatch/load.py"
    """Loads the routes of the vans, as if today were a Thursday, or the days after it.

    It takes back every change of the dispatcher, so a second start gives the first routes again.
    desflow and PostgreSQL have to run: python load.py
    """

    import os
    import time
    from datetime import datetime, timedelta
    from datetime import time as clock_time
    from pathlib import Path
    from typing import Any

    import httpx

    import database

    # The desflow server that `odctl up desflow-lite` starts
    URL = os.environ.get("DESFLOW_URL", "http://127.0.0.1:8090").rstrip("/")
    LOGIN = (
        os.environ.get("DESFLOW_USER", "user"),
        os.environ.get("DESFLOW_PASSWORD", "password"),
    )
    MODEL = Path(__file__).with_name("dispatch.yaml")
    NAME = "delivery-dispatch"
    """The name of the simulation on the server."""
    LONGEST = 60
    """The seconds after which the server has failed. The run takes about two."""

    _ACTIVE = {"queued", "starting", "running", "stopping"}


    def start_of(now: datetime) -> datetime:
        """
        Choose the start of the simulation, a Monday whose Thursday is the day on the page.

        Args:
            now (datetime): The present.

        Returns:
            datetime: 08:00 on the Monday before the newest Thursday.
        """
        # The routes stand still at 10:52, and that is never in the future
        day = now.date() - timedelta(days=now.time() < clock_time(10, 52))
        thursday = day - timedelta(days=(day.weekday() - 3) % 7)
        return datetime.combine(thursday - timedelta(days=3), clock_time(8))


    def _ask(api: httpx.Client, method: str, path: str, **body: Any) -> Any:
        answer = api.request(method, path, **body)
        if answer.is_error:
            raise SystemExit(f"The desflow server refuses {method} {path}: {answer.text}")
        return answer.json()


    def _wait(api: httpx.Client, path: str, field: str, going_on: set[str]) -> Any:
        """Ask again until the field has another value than those of work that goes on."""
        end = time.monotonic() + LONGEST
        while (found := _ask(api, "GET", path))[field] in going_on:
            if time.monotonic() > end:
                raise SystemExit(
                    f"The desflow server did not end within {LONGEST} seconds."
                )
            time.sleep(0.2)
        return found


    def load(now: datetime) -> None:
        """
        Upload the model to the desflow server, run it, and wait until the routes are written.

        Args:
            now (datetime): The present.

        Raises:
            SystemExit: PostgreSQL or the server does not answer, or the run failed.
        """
        database.forget_changes()
        with httpx.Client(base_url=f"{URL}/api/v1", auth=LOGIN, timeout=30) as api:
            files = [("files", (MODEL.name, MODEL.read_bytes()))]
            _ask(api, "PUT", f"/sims/{NAME}", files=files)
            sim = _wait(api, f"/sims/{NAME}", "parse_status", {"pending"})
            if sim["parse_status"] != "ok":
                raise SystemExit(f"The server cannot read {MODEL.name}: {sim}")
            order = {"simulation": NAME, "logical_start_time": start_of(now).isoformat()}
            run = _ask(api, "POST", "/runs", json=order)
            path = f"/runs/{run['run_id']}"
            try:
                run = _wait(api, path, "status", _ACTIVE)
            except SystemExit:
                # It would write its rows between those of the next run
                api.post(f"{path}/stop")
                raise
            if run["status"] != "finished":
                raise SystemExit(f"The run {run['status']}: {run['error']}")


    if __name__ == "__main__":
        try:
            load(datetime.now())
        except httpx.HTTPError as error:
            raise SystemExit(
                f"The desflow server does not answer at {URL}. "
                f"Start it: odctl up desflow-lite\n{error}"
            ) from error
        print("The routes are loaded.")
    ```

??? example "database.py"

    ```python title="examples/delivery_dispatch/database.py"
    """The PostgreSQL database of the vans, which the agent and the page of the dispatcher both open.

    desflow writes the tables `stops`, `deliveries`, `breakdowns` and `past_deliveries`. The table
    `changes` belongs to the dispatcher. To take back every change: python database.py
    """

    import os
    import re
    from collections.abc import Iterator
    from contextlib import contextmanager
    from datetime import date, datetime, timedelta
    from typing import Any

    import psycopg
    from psycopg.rows import dict_row

    from routes import START, YARD, clock, minutes_of, plan, position, route

    # The PostgreSQL that `odctl up desflow-lite` starts
    ADDRESS = os.environ.get(
        "DISPATCH_DB", "postgresql://user:password@127.0.0.1:5432/odctl"
    )
    OPENING, CLOSING = "08:00", "18:00"
    """Between these times a customer can get a parcel."""
    DAYS_AHEAD = 14
    """So many days after today a customer can still choose."""
    _NO_NAMES = {
        "the",
        "delivery",
        "deliveries",
        "stop",
        "parcel",
        "for",
        "and",
        "customer",
    }


    class NoRoutes(Exception):
        """The simulation has not written the routes yet."""


    @contextmanager
    def _opened() -> Iterator[psycopg.Connection[dict[str, Any]]]:
        """Open the database for one piece of work, which is written whole or not at all."""
        with psycopg.connect(ADDRESS, row_factory=dict_row, connect_timeout=3) as opened:
            yield opened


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


    def forget_changes() -> None:
        """
        Take back every change of the dispatcher.

        Raises:
            SystemExit: PostgreSQL does not answer.
        """
        prepare()
        with _opened() as db:
            db.execute("DELETE FROM dispatch.changes")


    _STOPS = """
    SELECT s.event_id AS id, s.customer, s.street, s.lat, s.lon, s.video,
        COALESCE(c.van, s.van) AS van, COALESCE(c.due, s.due) AS due, c.day AS day,
        COALESCE(c.note, s.note) AS note, d.timestamp AS delivered, d.left_at, d.message, d.words
    FROM dispatch.stops s
    LEFT JOIN dispatch.deliveries d ON d.event_id = s.event_id
    LEFT JOIN dispatch.changes c ON c.stop = s.event_id
    ORDER BY s.event_id
    """
    _DRIVERS = """
    SELECT van, driver, COUNT(*) AS parcels,
        SUM(CASE WHEN minutes_late = 0 THEN 1 ELSE 0 END) AS on_time,
        SUM(first_try) AS first_try, SUM(photo) AS photos, SUM(stars) AS stars
    FROM dispatch.past_deliveries GROUP BY van, driver ORDER BY van
    """


    def _day(db: Any) -> dict[str, Any]:
        """Read the routes as they are now, with every time in minutes after midnight."""
        stops = _rows(db, _STOPS)
        drivers = _rows(db, _DRIVERS)
        broken = _rows(db, "SELECT * FROM dispatch.breakdowns")
        times = [stop["delivered"] for stop in stops if stop["delivered"]]
        if not times:
            raise NoRoutes("There are no routes. Wait for the end of the simulation.")
        # The newest delivery of the simulation is the present
        present = _minutes(max(times)) or 0
        for stop in stops:
            stop["due"] = minutes_of(stop["due"])
            stop["delivered"] = _minutes(stop["delivered"])
            stop["expected"] = None
            # A delivery of another day waits in the depot
            stop["is_open"] = stop["delivered"] is None and stop["day"] is None
        vans = [_van(driver, stops, broken, present) for driver in drivers]
        today = datetime.fromisoformat(max(times)).date()
        return {"now": present, "date": today, "vans": vans, "stops": stops}


    def _rows(db: Any, query: str) -> list[dict[str, Any]]:
        try:
            rows: list[dict[str, Any]] = db.execute(query).fetchall()
        except psycopg.errors.UndefinedTable as error:
            if "dispatch.changes" in str(error):
                text = "The table of the changes is missing. Start the agent again."
                raise NoRoutes(text) from error
            raise NoRoutes("There are no routes. Load them: python load.py") from error
        return rows


    def _van(
        driver: dict[str, Any],
        stops: list[dict[str, Any]],
        broken: list[dict[str, Any]],
        now: int,
    ) -> dict[str, Any]:
        """Put a van together with its stops, and expect a time for each one that is open."""
        number = driver["van"]
        done = [s for s in stops if s["van"] == number and s["delivered"] is not None]
        last = max(done, key=lambda stop: stop["delivered"], default=None)
        van = {
            "van": number,
            "driver": driver["driver"],
            "lat": last["lat"] if last else YARD[0],
            "lon": last["lon"] if last else YARD[1],
            "last_stop": f"{last['customer']}, {last['street']}" if last else "the yard",
            "since": last["delivered"] if last else START,
            "breakdown": next((b for b in broken if b["van"] == number), None),
            "stops": [s for s in stops if s["van"] == number and s["is_open"]],
            "done": len(done),
        }
        if van["breakdown"] is None:
            ordered = route(van, van["stops"], now)
            van["stops"] = [stop for stop, _ in ordered]
            for stop, time in ordered:
                stop["expected"] = time
        return van


    def _today() -> dict[str, Any]:
        with _opened() as db:
            return _day(db)


    def _minutes(timestamp: str | None) -> int | None:
        if timestamp is None:
            return None
        time = datetime.fromisoformat(timestamp)
        return time.hour * 60 + time.minute


    def _written(stop: dict[str, Any]) -> dict[str, Any]:
        """Turn a stop into what the agent, the cards and the page read."""
        delivered, expected = stop["delivered"], stop["expected"]
        end = expected if delivered is None else delivered
        late = 0 if end is None else max(0, end - stop["due"])
        if delivered is not None:
            status = "delivered late" if late else "delivered"
        elif stop["day"] is not None:
            status = "another day"
        elif expected is None:
            status = "no van"
        else:
            status = "late" if late else "on time"
        kept = ("id", "customer", "street", "van", "lat", "lon", "day", "left_at")
        return {key: stop[key] for key in (*kept, "message", "words", "note", "video")} | {
            "due": clock(stop["due"]),
            "delivered": None if delivered is None else clock(delivered),
            "expected": None if expected is None else clock(expected),
            "minutes_late": late,
            "status": status,
        }


    def read_day() -> dict[str, Any]:
        """
        Read what the page of the dispatcher shows.

        Returns:
            dict[str, Any]: The present as `now` and `date`, the `vans` and the `stops`.

        Raises:
            NoRoutes: The simulation has not run.
        """
        today = _today()
        stops = [_written(stop) for stop in today["stops"]]
        vans = []
        for van in today["vans"]:
            mine = [s for s in stops if s["van"] == van["van"] and s["day"] is None]
            broken = van["breakdown"]
            vans.append(
                {
                    "van": van["van"],
                    "driver": van["driver"],
                    "last_stop": van["last_stop"],
                    "place": position(van, van["stops"], today["now"]),
                    "done": van["done"],
                    "stops": len(mine),
                    "late": sum(stop["status"] == "late" for stop in mine),
                    "next": van["stops"][0]["customer"]
                    if van["stops"] and not broken
                    else None,
                    "breakdown": None
                    if broken is None
                    else {
                        "time": clock(_minutes(broken["timestamp"]) or 0),
                        "reason": broken["reason"],
                    },
                }
            )
        return {
            "now": clock(today["now"]),
            "date": today["date"].isoformat(),
            "vans": vans,
            "stops": stops,
        }


    def read_van(number: int) -> dict[str, Any]:
        """
        Read one van with the stops of its day.

        Args:
            number (int): The number of the van.

        Returns:
            dict[str, Any]: The van, with `route`, its stops in the order of the day.

        Raises:
            ValueError: There is no such van.
        """
        day = read_day()
        for van in day["vans"]:
            if van["van"] == number:
                stops = [s for s in day["stops"] if s["van"] == number and not s["day"]]
                stops.sort(
                    key=lambda s: (s["delivered"] or "99", s["expected"] or s["due"])
                )
                return van | {"now": day["now"], "route": stops}
        raise ValueError(f"There is no van {number}. The vans are 1 to {len(day['vans'])}.")


    def find_stop(name: str) -> dict[str, Any]:
        """
        Find a stop by what the dispatcher calls its customer, such as `bakery`.

        Args:
            name (str): A part of the customer's name.

        Returns:
            dict[str, Any]: The stop.

        Raises:
            ValueError: No customer has this name, or more than one.
        """
        return _written(_found(_today()["stops"], name))


    def _found(stops: list[dict[str, Any]], name: str) -> dict[str, Any]:
        words = _words(name) - _NO_NAMES
        # Every word has to fit, because Nora Miller is not Rosa Miller
        found = [stop for stop in stops if words and words <= _words(stop["customer"])]
        if not found:
            raise ValueError(f"No customer of today is called {name}.")
        if len(found) > 1:
            names = ", ".join(stop["customer"] for stop in found)
            raise ValueError(f"More than one customer fits {name}: {names}.")
        return found[0]


    def _words(text: str) -> set[str]:
        # Without the s of "the bakery's"
        return set(re.findall(r"\w{2,}", text.lower()))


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


    def _proposal(today: dict[str, Any], number: int, to_van: int | None) -> dict[str, Any]:
        vans = {van["van"]: van for van in today["vans"]}
        for asked in (number, to_van):
            if asked is not None and asked not in vans:
                raise ValueError(f"There is no van {asked}. The vans are 1 to {len(vans)}.")
        stops = vans[number]["stops"]
        if not stops:
            raise ValueError(f"Van {number} has no open stops.")
        driving = [v for v in vans.values() if v["van"] != number and not v["breakdown"]]
        if to_van is None:
            chosen = plan(driving, stops, today["now"])
        elif any(van["van"] == to_van for van in driving):
            chosen = {stop["id"]: to_van for stop in stops}
        else:
            raise ValueError(f"Van {to_van} cannot take the stops of van {number}.")

        times: dict[str, int] = {}
        for van in driving:
            taken = [stop for stop in stops if chosen[stop["id"]] == van["van"]]
            ordered = route(van, [*van["stops"], *taken], today["now"])
            times |= {stop["id"]: time for stop, time in ordered}
        broken = vans[number]["breakdown"]
        return {
            "van": number,
            "driver": vans[number]["driver"],
            "reason": broken["reason"] if broken else None,
            "can_take": [{"van": v["van"], "driver": v["driver"]} for v in driving],
            "moves": [
                {
                    "id": stop["id"],
                    "customer": stop["customer"],
                    "to_van": chosen[stop["id"]],
                    "driver": vans[chosen[stop["id"]]]["driver"],
                    "due": clock(stop["due"]),
                    "expected": clock(times[stop["id"]]),
                }
                for stop in stops
            ],
        }


    def move_delivery(
        name: str, day: str, time: str, note: str | None = None
    ) -> dict[str, Any]:
        """
        Promise a customer another day or another time.

        Args:
            name (str): A part of the customer's name.
            day (str): The new day, such as 2026-12-04.
            time (str): The new time, such as 14:30.
            note (str | None): What the driver has to know, or None for the note as it is.

        Returns:
            dict[str, Any]: The stop as it is now.

        Raises:
            ValueError: There is no such stop, it is delivered, or the time is not possible.
        """
        with _opened() as db:
            _lock(db)
            today = _day(db)
            stop = _found(today["stops"], name)
            if problem := _move_problem(stop, today, day, time):
                raise ValueError(problem)
            other_day = None if day == today["date"].isoformat() else day
            db.execute(
                "INSERT INTO dispatch.changes (stop, day, due, note) VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (stop) DO UPDATE SET day = excluded.day, due = excluded.due, "
                "note = COALESCE(excluded.note, changes.note)",
                [stop["id"], other_day, clock(minutes_of(time)), note],
            )
            return _written(_found(_day(db)["stops"], name))


    def _move_problem(
        stop: dict[str, Any], today: dict[str, Any], day: str, time: str
    ) -> str:
        """Say why a delivery cannot be moved, or nothing when it can."""
        if stop["delivered"] is not None:
            return f"{stop['customer']} got the parcel at {clock(stop['delivered'])}."
        try:
            chosen, minutes = date.fromisoformat(day), minutes_of(time)
        except ValueError:
            return "Write the day as 2026-12-04 and the time as 14:30."
        if not minutes_of(OPENING) <= minutes <= minutes_of(CLOSING):
            return f"The vans drive from {OPENING} to {CLOSING}."
        if not today["date"] <= chosen <= today["date"] + timedelta(days=DAYS_AHEAD):
            return f"The day has to be one of the next {DAYS_AHEAD} days."
        if chosen == today["date"] and minutes <= today["now"]:
            return f"It is {clock(today['now'])} already."
        return ""


    def drivers_of_the_week() -> list[dict[str, Any]]:
        """
        Compare the drivers since Monday, without today.

        Returns:
            list[dict[str, Any]]: One record for each driver, with shares in percent.
        """
        with _opened() as db:
            rows = _rows(db, _DRIVERS)
        most = max((row["parcels"] for row in rows), default=0)
        return [
            {
                "driver": row["driver"],
                "van": row["van"],
                "parcels": row["parcels"],
                "on_time": round(100 * row["on_time"] / row["parcels"]),
                "first_try": round(100 * row["first_try"] / row["parcels"]),
                "with_photo": round(100 * row["photos"] / row["parcels"]),
                "stars": round(row["stars"] / row["parcels"], 1),
                "share_of_most": round(100 * row["parcels"] / most),
            }
            for row in rows
        ]


    def delays_of_the_day() -> dict[str, Any]:
        """
        Work out how late the parcels were in each half hour, and how late the next ones will be.

        Returns:
            dict[str, Any]: The `hours`, each with the mean minutes, and the sums of the day.
        """
        stops = [stop for stop in read_day()["stops"] if not stop["day"]]
        hours: dict[str, dict[str, list[int]]] = {}
        for stop in stops:
            if (time := stop["delivered"] or stop["expected"]) is None:
                continue
            half_hour = clock(minutes_of(time) // 30 * 30)
            kind = "delivered" if stop["delivered"] else "expected"
            hours.setdefault(half_hour, {}).setdefault(kind, []).append(
                stop["minutes_late"]
            )
        means = [
            {"time": time}
            | {kind: round(sum(late) / len(late), 1) for kind, late in kinds.items()}
            for time, kinds in sorted(hours.items())
        ]
        return {
            "hours": means,
            "delivered": sum(stop["delivered"] is not None for stop in stops),
            "stops": len(stops),
            "late": sum(stop["status"] == "late" for stop in stops),
            "without_van": sum(stop["status"] == "no van" for stop in stops),
        }


    if __name__ == "__main__":
        forget_changes()
        print("Every change is taken back.")
    ```

??? example "routes.py"

    ```python title="examples/delivery_dispatch/routes.py"
    """When a van reaches its next stops, and which vans can take the stops of a broken one."""

    import math
    from datetime import date, time
    from typing import Any

    # The yard of the vans, where each route starts at 08:00
    YARD = (39.7785, -104.9560)
    START = 8 * 60
    # The drives in dispatch.yaml take 3.0 minutes for each straight kilometre between two
    # stops, and 1.8 times as long since 09:15
    MINUTES_PER_KM = 3.0 * 1.8
    AT_THE_DOOR = 15
    """Minutes from the parking space to the signature."""


    def clock(minutes: float) -> str:
        """
        Write minutes after midnight as a time.

        Args:
            minutes (float): The minutes.

        Returns:
            str: The time, such as 10:45.
        """
        return f"{int(minutes) // 60:02d}:{int(minutes) % 60:02d}"


    def minutes_of(text: str) -> int:
        """
        Read a time as minutes after midnight.

        Args:
            text (str): The time, such as 10:45.

        Returns:
            int: The minutes.

        Raises:
            ValueError: There is no such time.
        """
        given = time.fromisoformat(text)
        return given.hour * 60 + given.minute


    def name_of_day(text: str) -> str:
        """
        Write a day as people say it.

        Args:
            text (str): The day, such as 2026-12-04.

        Returns:
            str: The day, such as Friday 4 December.
        """
        day = date.fromisoformat(text)
        return f"{day:%A} {day.day} {day:%B}"


    def route(
        van: dict[str, Any], stops: list[dict[str, Any]], now: int
    ) -> list[tuple[dict[str, Any], int]]:
        """
        Put the open stops of a van in order, and work out when it finishes each of them.

        Args:
            van (dict[str, Any]): The van, with the place and the time of its last stop.
            stops (list[dict[str, Any]]): The open stops.
            now (int): The present, in minutes after midnight.

        Returns:
            list[tuple[dict[str, Any], int]]: Each stop with its time.
        """
        place, time, left = (van["lat"], van["lon"]), van["since"], list(stops)
        ordered = []
        while left:
            # A stop that is near or due soon comes first
            stop = min(left, key=lambda s: _drive(place, s) + s["due"] / 3)
            left.remove(stop)
            # A van that should be there by now is at the door, and none comes hours too early
            arrival = max(time + _drive(place, stop), now - 10, stop["due"] - 60)
            place, time = (stop["lat"], stop["lon"]), round(arrival + AT_THE_DOOR)
            ordered.append((stop, time))
        return ordered


    def _drive(place: tuple[float, float], stop: dict[str, Any]) -> float:
        """Estimate the minutes to a stop from the straight line."""
        north = (stop["lat"] - place[0]) * 111.2
        east = (stop["lon"] - place[1]) * 111.2 * math.cos(math.radians(place[0]))
        return math.hypot(north, east) * MINUTES_PER_KM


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


    def position(van: dict[str, Any], stops: list[dict[str, Any]], now: int) -> list[float]:
        """
        Estimate where a van is, between its last stop and its next one.

        Args:
            van (dict[str, Any]): The van, with the place and the time of its last stop.
            stops (list[dict[str, Any]]): The open stops, the next one first.
            now (int): The present, in minutes after midnight.

        Returns:
            list[float]: The latitude and the longitude.
        """
        if not stops or van["breakdown"]:
            return [van["lat"], van["lon"]]
        north, east = stops[0]["lat"] - van["lat"], stops[0]["lon"] - van["lon"]
        drive = _drive((van["lat"], van["lon"]), stops[0])
        share = min(0.8, (now - van["since"]) / max(1.0, drive))
        return [van["lat"] + north * share, van["lon"] + east * share]
    ```

??? example "agent.py"

    ```python title="examples/delivery_dispatch/agent.py"
    """The Delivery Dispatch agent: helps the dispatcher of parcel vans through the day.

    Run it with: python agent.py
    """

    import os
    import re
    from collections import Counter
    from collections.abc import AsyncIterator, Sequence
    from datetime import date, timedelta
    from pathlib import Path
    from typing import Any, Literal

    import uvicorn
    from ag_ui.core import BaseEvent, RunErrorEvent, TextMessageContentEvent
    from pydantic_ai import Agent, ApprovalRequired, DeferredToolRequests, RunContext
    from pydantic_ai.capabilities import Hooks, PrepareTools
    from pydantic_ai.conversation_store import InMemoryConversationStore
    from pydantic_ai.exceptions import ModelRetry, SkipModelRequest
    from pydantic_ai.messages import (
        ModelMessage,
        ModelRequest,
        ModelResponse,
        TextPart,
        ToolReturnPart,
        UserPromptPart,
    )
    from pydantic_ai.models import ModelRequestContext
    from pydantic_ai.tools import ToolDefinition
    from pydantic_ai.toolsets import FunctionToolset
    from pydantic_ai.ui.ag_ui import AGUIAdapter
    from pydantic_ai.usage import UsageLimits
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import Response
    from starlette.routing import Mount, Route
    from starlette.staticfiles import StaticFiles

    import database
    from model import language_model
    from routes import name_of_day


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


    def _or_retry(work: Any, *arguments: Any) -> Any:
        """Tell the model why the database refused something, so that it can answer or correct it."""
        try:
            return work(*arguments)
        except (ValueError, database.NoRoutes) as error:
            raise ModelRetry(str(error)) from error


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


    @agent.tool_plain
    def compare_drivers() -> dict[str, Any]:
        """Compare the drivers since Monday. Stars go up to 5, and the shares are in percent."""
        rows = _or_retry(database.drivers_of_the_week)
        best, worst = (pick(rows, key=lambda row: row["on_time"]) for pick in (max, min))
        say = (
            f"{best['driver']} is on time most often, with {best['on_time']}%. "
            f"{worst['driver']} is late most often, with {worst['on_time']}% on time."
        )
        return {"drivers": rows, "say": say}


    @agent.tool_plain
    def show_delays() -> dict[str, Any]:
        """Show whether we fall behind: a chart of the mean delay in each half hour."""
        day = _or_retry(database.delays_of_the_day)
        late, without = day["late"], day["without_van"]
        say = f"{late} more deliveries will be late, and {without} have no van."
        if late + without == 0:
            say = "No. Every open delivery is on time."
        return day | {"say": say}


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
            # The photos, the voice messages and the films, for the terminal
            Mount("/media", StaticFiles(directory=MEDIA)),
        ]
    )

    if __name__ == "__main__":
        database.prepare()
        port = int(os.environ.get("AGENT_PORT", "8000"))
        uvicorn.run(app, host="127.0.0.1", port=port)
    ```

??? example "model.py"

    ```python title="examples/delivery_dispatch/model.py"
    """The language model of this example."""

    import os

    from pydantic_ai.models import Model, infer_model

    DEFAULT = "ollama:qwen3.5:4b"


    def language_model() -> Model:
        """
        Build the model that the variable `LLM_MODEL` names.

        Returns:
            Model: The model of a provider, such as `ollama:qwen3.5:4b`, `openai:gpt-5` or
                `anthropic:claude-sonnet-5-6`.
        """
        os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1")
        return infer_model(os.environ.get("LLM_MODEL") or DEFAULT)
    ```

??? example "cards.py"

    ```python title="examples/delivery_dispatch/cards.py"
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
    ```

??? example "web.py"

    ```python title="examples/delivery_dispatch/web.py"
    """Opens the page of the dispatcher: the vans, their routes on a map, and the assistant.

    Start the agent first, then: python web.py
    """

    import os
    from collections.abc import Callable
    from html import escape
    from pathlib import Path
    from typing import Any

    import psycopg
    from nicegui import app, run, ui

    import database
    from ag_ui_kit import ChatBusyError, web
    from cards import AGENT, use_media
    from chat import media, options
    from routes import name_of_day

    NAME = "Larkwing Parcels"
    _EDGE = "border-slate-200 dark:border-zinc-700"
    _PANEL = f"bg-[white] dark:bg-zinc-900 {_EDGE}"
    _QUIET = "text-slate-500 dark:text-zinc-400"
    # One colour for each van. Green, amber and red are kept for the state of a stop
    _VANS = ["#2563eb", "#7c3aed", "#0e7490", "#be185d", "#78350f"]
    _STOPS = {
        "delivered": "#16a34a",
        "delivered late": "#d97706",
        "late": "#d97706",
        "no van": "#dc2626",
    }
    _CSS = """
    .leaflet-container { z-index: 0; font: inherit }
    .body--dark .leaflet-tile-pane { filter: invert(1) hue-rotate(180deg) brightness(.9) contrast(.85) }
    .van { display: flex; align-items: center; justify-content: center; color: white;
      font-weight: 700; font-size: 14px; border: 2px solid white; border-radius: 8px;
      box-shadow: 0 1px 4px rgb(0 0 0 / .5) }
    """


    def colour_of(van: int) -> str:
        """
        Choose the colour of a van, which is the same in the list and on the map.

        Args:
            van (int): The number of the van.

        Returns:
            str: The colour.
        """
        return _VANS[(van - 1) % len(_VANS)]


    # A browser may reach this page and not the agent, so the page serves the files too
    app.add_static_files("/media", Path(__file__).parent / "media")


    def media_of_page() -> str:
        """Write the address of the files as the browser of this page sees it."""
        request = ui.context.client.request
        # A proxy that gives the page a path names it in this header
        path = request.headers.get("X-Forwarded-Prefix", "")
        return f"{request.url.scheme}://{request.url.netloc}{path}/media"


    use_media(media_of_page)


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

        def draw_alert(self) -> None:
            """Say which van is broken as long as it has open stops."""
            for van in self.day["vans"] if self.day else []:
                left = van["stops"] - van["done"]
                if not van["breakdown"] or not left:
                    continue
                with ui.row().classes(
                    "w-full items-center no-wrap gap-3 px-4 py-2 bg-red-50 text-red-900 "
                    "dark:bg-red-950 dark:text-red-100"
                ):
                    ui.icon("sym_r_car_crash").classes("text-xl")
                    text = f"Van {van['van']} has broken down with {left} open stops."
                    ui.label(text).classes("grow text-sm font-medium")
                    question = f"Van {van['van']} broke down. Who can take its stops?"
                    ui.button(
                        "Find other vans", on_click=lambda q=question: self.ask(q)
                    ).props("flat dense no-caps color=inherit").classes("shrink-0")

        def draw_stops(self) -> None:
            """Fill the table with the stops of the chosen van and the chosen state."""
            if self.day is None:
                return
            wanted = {
                "All": lambda stop: True,
                "Late": lambda stop: stop["status"] in ("late", "no van"),
                "Open": lambda stop: not stop["delivered"],
                "Delivered": lambda stop: bool(stop["delivered"]),
            }[self.filter.value]
            # What needs the dispatcher comes first
            first = ["no van", "late", "on time", "another day", "delivered late"]
            stops = sorted(
                self.day["stops"],
                key=lambda stop: (
                    first.index(stop["status"]) if stop["status"] in first else 9,
                    stop["day"] or "",
                    stop["due"],
                ),
            )
            self.table.rows = [
                {
                    "id": stop["id"],
                    "customer": stop["customer"],
                    "van": stop["van"],
                    "due": f"{name_of_day(stop['day'])}, {stop['due']}"
                    if stop["day"]
                    else stop["due"],
                    "time": stop["delivered"] or stop["expected"] or "",
                    "status": stop["status"],
                }
                for stop in stops
                if self.van in (None, stop["van"]) and wanted(stop)
            ]


    def draw_top(day: dict[str, Any]) -> None:
        """
        Draw the name of the company, the time and the figures of the day.

        Args:
            day (dict[str, Any]): What `database.read_day` returns.
        """
        web.draw_logo()
        with ui.column().classes("gap-0 grow"):
            ui.label(NAME).classes("text-base font-semibold leading-tight")
            ui.label(f"{name_of_day(day['date'])}, {day['now']}").classes(
                f"text-sm {_QUIET}"
            )
        stops = [stop for stop in day["stops"] if not stop["day"]]
        delivered = sum(bool(stop["delivered"]) for stop in stops)
        figures = {
            "Delivered": f"{delivered} of {len(stops)}",
            "Will be late": sum(stop["status"] == "late" for stop in stops),
            "Without a van": sum(stop["status"] == "no van" for stop in stops),
        }
        for label, value in figures.items():
            with ui.column().classes("gap-0"):
                ui.label(str(value)).classes("text-lg font-semibold leading-tight")
                ui.label(label).classes(f"text-xs {_QUIET}")


    def draw_van(
        van: dict[str, Any], is_chosen: bool, choose: Callable[[int], Any]
    ) -> None:
        """
        Draw a van of the list: its driver, how far it is, and what is wrong.

        Args:
            van (dict[str, Any]): The van.
            is_chosen (bool): Whether the map shows this van alone.
            choose (Callable[[int], Any]): Takes the number of the van that is clicked.
        """
        edge = "border-blue-600 dark:border-blue-400" if is_chosen else _EDGE
        look = f"w-full p-3 gap-2 rounded-xl border bg-[white] dark:bg-zinc-900 {edge} "
        look += "shrink-0 max-lg:w-56"
        colour = colour_of(van["van"])
        with ui.element("button").classes(f"text-left flex flex-col {look}") as button:
            button.props["type"] = "button"
            button.props["aria-pressed"] = str(is_chosen).lower()
            button.on("click", lambda: choose(van["van"]))
            with ui.row().classes("w-full items-center no-wrap gap-2"):
                ui.label(str(van["van"])).classes("van w-7 h-7 shrink-0").style(
                    f"background: {colour}"
                )
                ui.label(van["driver"]).classes("grow text-sm font-medium")
                ui.label(f"{van['done']}/{van['stops']}").classes(f"text-sm {_QUIET}")
            with ui.element("div").classes(
                "w-full h-1.5 rounded-full bg-slate-200 dark:bg-zinc-700"
            ):
                share = 100 * van["done"] / max(1, van["stops"])
                ui.element("div").classes("h-full rounded-full").style(
                    f"width: {share}%; background: {colour}"
                )
            text, tone = f"Next: {van['next']}", _QUIET
            if van["breakdown"]:
                text = f"Broken down at {van['breakdown']['time']}"
                tone = "text-red-700 dark:text-red-300"
            elif van["next"] is None:
                text = "All stops done"
            ui.label(text).classes(f"text-xs {tone}")
            if van["late"]:
                late = f"{van['late']} will be late"
                ui.label(late).classes("text-xs text-amber-700 dark:text-amber-300")


    class RouteMap:
        """The map with a line for each route, a point for each stop, and the vans."""

        def __init__(self) -> None:
            """Draw the city from the same server that the cards of the chat use."""
            self.map = ui.leaflet(center=(39.73, -104.96), zoom=11)
            self.map.classes("w-full h-1/2 shrink-0 max-lg:h-80")
            self.map.clear_layers()  # NiceGUI adds a server of its own
            credit = f'<a href="{media.map_credit_url}">{media.map_credit}</a>'
            # The server of OpenStreetMap asks which page shows its map
            self.map.tile_layer(
                url_template=media.map_tiles or "",
                options={"attribution": credit, "maxZoom": 19, "referrerPolicy": "origin"},
            )
            self.layers: list[Any] = []
            self.shown: tuple[dict[str, Any], int | None] | None = None
            self.map.on("init", self._draw_again)

        def draw(self, day: dict[str, Any], chosen: int | None) -> None:
            """
            Draw the routes.

            Args:
                day (dict[str, Any]): What `database.read_day` returns.
                chosen (int | None): The van to show alone, or None for all.
            """
            self.shown = day, chosen
            for layer in self.layers:
                self.map.remove_layer(layer)
            self.layers.clear()
            vans = [van for van in day["vans"] if chosen in (None, van["van"])]
            points: list[list[float]] = []
            for van in vans:
                stops = [s for s in day["stops"] if s["van"] == van["van"] and not s["day"]]
                stops.sort(key=lambda s: s["delivered"] or s["expected"] or f"9{s['due']}")
                done = [[s["lat"], s["lon"]] for s in stops if s["delivered"]]
                left = [[s["lat"], s["lon"]] for s in stops if not s["delivered"]]
                self._line([*done, van["place"]], van["van"], opacity=0.35)
                # Nobody drives the rest of a route whose van is broken
                dashes = "4 8" if van["breakdown"] else None
                self._line([van["place"], *left], van["van"], opacity=0.9, dashArray=dashes)
                for stop in stops:
                    self._stop(stop)
                points += [*done, van["place"], *left]
            for van in vans:
                self._van(van)
            self.map.run_map_method("fitBounds", points, {"padding": [24, 24]})

        def _draw_again(self) -> None:
            # Names and icons need the map in the browser, which is there only now
            if self.shown is not None:
                self.draw(*self.shown)

        def _line(self, points: list[Any], van: int, **look: Any) -> None:
            look |= {"color": colour_of(van), "weight": 4}
            self.layers.append(self.map.generic_layer(name="polyline", args=[points, look]))

        def _stop(self, stop: dict[str, Any]) -> None:
            colour = _STOPS.get(stop["status"], "#ffffff")
            edge = "#ffffff" if stop["status"] in _STOPS else colour_of(stop["van"])
            look = {"radius": 6, "color": edge, "weight": 2, "fillColor": colour}
            layer = self.map.generic_layer(
                name="circleMarker",
                args=[[stop["lat"], stop["lon"]], look | {"fillOpacity": 1}],
            )
            time = f"{stop['status']}, due {stop['due']}"
            # Leaflet reads the text as HTML
            layer.run_method("bindTooltip", escape(f"{stop['customer']}: {time}"))
            self.layers.append(layer)

        def _van(self, van: dict[str, Any]) -> None:
            layer = self.map.marker(
                latlng=tuple(van["place"]), options={"zIndexOffset": 999}
            )
            number = int(van["van"])
            layer.run_method(
                ":setIcon",
                f"L.divIcon({{className: '', iconSize: [28, 28], html: '<div class=\"van\" "
                f'style="width: 28px; height: 28px; background: {colour_of(number)}">'
                f"{number}</div>'}})",
            )
            layer.run_method("bindTooltip", escape(f"Van {number}, {van['driver']}"))
            self.layers.append(layer)


    def _stops_table() -> ui.table:
        """Draw the empty table of the stops. A click on a row asks the assistant about it."""
        titles = {
            "customer": "Customer",
            "van": "Van",
            "due": "Due",
            "time": "Arrival",
            "status": "Status",
        }
        columns = [
            {"name": key, "label": title, "field": key, "align": "left"}
            for key, title in titles.items()
        ]
        table = ui.table(columns=columns, rows=[], row_key="id")
        table.props("dense flat virtual-scroll hide-bottom")
        table.classes(
            "w-full grow min-h-0 px-2 pt-1 cursor-pointer bg-transparent max-lg:h-96"
        )
        table.add_slot("body-cell-status", _BADGE)
        return table


    # Vue draws the status of each row as a badge
    _BADGE = """
    <q-td :props="props">
      <span class="px-2 py-0.5 rounded-full text-xs font-medium" :class="{
        late: 'bg-amber-100 text-amber-900 dark:bg-amber-900/50 dark:text-amber-100',
        'delivered late': 'bg-amber-100 text-amber-900 dark:bg-amber-900/50 dark:text-amber-100',
        'no van': 'bg-red-100 text-red-900 dark:bg-red-900/50 dark:text-red-100',
        delivered: 'bg-green-100 text-green-900 dark:bg-green-900/50 dark:text-green-100',
      }[props.value] || 'bg-slate-200 text-slate-800 dark:bg-zinc-700 dark:text-zinc-100'"
      >{{ props.value }}</span>
    </q-td>
    """

    if __name__ in {"__main__", "__mp_main__"}:
        database.prepare()
        ui.run(
            host="127.0.0.1",
            port=int(os.environ.get("WEB_PORT", "8080")),
            title=NAME,
            favicon=web.favicon(),
            reload=False,
            show=False,
        )
    ```

??? example "chat.py"

    ```python title="examples/delivery_dispatch/chat.py"
    """What the web page and the terminal of Delivery Dispatch have in common."""

    from typing import Any
    from urllib.parse import urlsplit

    from ag_ui_kit import ChatSession, Labels, Media
    from cards import AGENT, actions, cards

    media = Media(
        # The agent serves the photos, which a terminal then draws too
        picture_hosts=[urlsplit(AGENT).hostname or ""],
        map_tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        map_credit="© OpenStreetMap contributors",
        map_credit_url="https://www.openstreetmap.org/copyright",
    )


    def suggest(session: ChatSession) -> list[str]:
        """
        Offer the most frequent questions until the dispatcher has written.

        Args:
            session (ChatSession): The chat.

        Returns:
            list[str]: The messages to offer.
        """
        if session.messages:
            return []
        return ["Which deliveries are late?", "Where is van 3?", "Are we falling behind?"]


    options: dict[str, Any] = {
        "title": "Assistant",
        "cards": cards,
        "actions": actions,
        "media": media,
        "suggestions": suggest,
        "labels": Labels(
            welcome="What do you need?",
            approve="Yes, please",
            deny="No, leave it",
            approved="You confirmed this",
            tools={
                "late_deliveries": "Look for late deliveries",
                "show_van": "Look up the van",
                "show_delivery": "Look up the delivery",
                "find_vans": "Compare the routes",
                "move_stops": "Move the stops",
                "move_form": "Open the form",
                "move_delivery": "Book the new time",
                "compare_drivers": "Add up the week",
                "show_delays": "Add up the delays",
            },
        ),
    }
    ```

??? example "app.yaml"

    ```yaml title="examples/delivery_dispatch/app.yaml"
    title: Delivery Dispatch
    description: The routes of five parcel vans on a map, with an assistant
    icon: icon.svg
    model: ollama:qwen3.5:4b
    agent: agent.py
    web: web.py
    data: load.py
    variables:
      - DISPATCH_DB
      - DESFLOW_URL
      - DESFLOW_USER
      - DESFLOW_PASSWORD
    ```

??? example "icon.svg"

    ```xml title="examples/delivery_dispatch/icon.svg"
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
      <rect width="64" height="64" rx="14" fill="#2563eb"/>
      <path d="M11 18h26a2 2 0 0 1 2 2v25H9V20a2 2 0 0 1 2-2z" fill="#fff"/>
      <path d="M41 26h7a2 2 0 0 1 1.7.9L55 35v10H41z" fill="#fff"/>
      <path d="M44.5 29.5h3L51 35h-6.5z" fill="#2563eb"/>
      <circle cx="20" cy="45" r="6" fill="#fff" stroke="#2563eb" stroke-width="3"/>
      <circle cx="46" cy="45" r="6" fill="#fff" stroke="#2563eb" stroke-width="3"/>
    </svg>
    ```

??? example "requirements.txt"

    ```text title="examples/delivery_dispatch/requirements.txt"
    ag-ui-kit[web,terminal]>=0.6.0
    # With the clients of the cloud models
    pydantic-ai-slim[ag-ui,openai,anthropic,google]>=2.84.0
    uvicorn>=0.38.0
    psycopg[binary]>=3.2
    # Loads the routes through the desflow server
    httpx>=0.27
    # Starts the desflow server and PostgreSQL
    odctl>=1.16.0,<2
    ```

??? example "terminal.py"

    ```python title="examples/delivery_dispatch/terminal.py"
    """Opens Delivery Dispatch in the terminal.

    Start the agent first, then: python terminal.py
    """

    from ag_ui_kit import terminal
    from cards import AGENT
    from chat import options

    if __name__ == "__main__":
        terminal.run(AGENT, **options)
    ```
