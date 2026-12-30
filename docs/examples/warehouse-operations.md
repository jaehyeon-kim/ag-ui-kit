# Warehouse Operations

Warehouse Operations is the page of a manager who plans the staff of a warehouse. The manager asks "Would a third packer help?", and the assistant answers with a day that desflow simulates for this question. The example shows:

- [runs on a desflow server](#runs-on-the-server), started through its REST API
- [two agents](#two-agents): a coordinator, and a simulation agent whose work the chat shows
- [the progress of the runs](#progress-of-the-runs) while they are going
- [cards with charts, a diagram and a tree](#cards) from the shared state
- [a form](#numbers-from-a-form) with a slider, and ideas in a carousel
- [a page with four views](#page-of-the-warehouse), which opens the view that answers the question

=== "Web"

    ![The page of the warehouse: the manager asks for a third and a fourth packer, a bar for each simulated day shows how long an order waits, and the last question opens the busy hours](../assets/moving/warehouse-operations-web.gif)

=== "Terminal"

    ![The same chat in a terminal: a card compares today with 3 and with 4 packers](../assets/moving/warehouse-operations-terminal.gif)

---

## Requirements

Docker has to run, and [Ollama](https://ollama.com/) needs the model:

```bash
ollama pull qwen3.5:4b
```

`LLM_MODEL` names another model or provider. [Use a Language Model](index.md#use-a-language-model) lists the providers and their keys. The model needs tool calls.

---

## Runnable Example

The files are in [`examples/warehouse_operations`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/warehouse_operations). [odctl](https://jaehyeon.me/odctl/) starts the desflow server and PostgreSQL. `desflow remote` uploads the model of the warehouse to that server once:

=== "pip"

    ```bash
    # 1. Install ag-ui-kit in a virtual environment
    python -m venv .venv
    source .venv/bin/activate
    pip install ag-ui-kit

    # 2. Download the example, and install what it needs
    ag-ui-kit examples get warehouse-operations
    cd warehouse-operations
    pip install -r requirements.txt

    # 3. Start the desflow server and PostgreSQL
    odctl init
    odctl up desflow-lite

    # 4. Upload the warehouse to the server
    desflow remote sim push warehouse.yaml --name warehouse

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
    ag-ui-kit examples get warehouse-operations
    cd warehouse-operations
    uv pip install -r requirements.txt

    # 3. Start the desflow server and PostgreSQL
    odctl init
    odctl up desflow-lite

    # 4. Upload the warehouse to the server
    desflow remote sim push warehouse.yaml --name warehouse

    # 5. Start the agent
    python agent.py
    ```

On Windows, `.venv\Scripts\activate` takes the place of `source .venv/bin/activate`. The page of the desflow server at `http://127.0.0.1:8090` lists each run, with the login `user` and `password`. For services at other addresses, set `WAREHOUSE_DB` to the address of PostgreSQL, `DESFLOW_URL` to that of the server, and `DESFLOW_USER` and `DESFLOW_PASSWORD` to its login.

Then open one of the chats in a second terminal. The web page is at `http://127.0.0.1:8080`:

```bash
source .venv/bin/activate
cd warehouse-operations
python web.py       # in the browser
python terminal.py  # in the terminal
```

Send "Orders wait too long. Would a third packer help?". The figures come from the two runs, and a model chooses its own words for the last lines:

```text
┃ Orders wait too long. Would a third packer help?

✓ Ask the simulation agent

    3 packers
    Compared with today: 2 packers, 30 orders an hour

     Pickers: fine   Packers: fine   Loaders: fine

    Wait of an order                  Packers in use
    2.4 min                           64 %
    ↓ 10.2 min                        ↓ 29 points

    Orders                            Last order out
    316                               18:14

    Packers in use
    64 %  3 packers
    ██████████████████████████████████████░░░░░░░░░░░░░░░░░░░░░░
    0                                                        100
    ⚠ ≥ 75 %
    ✕ ≥ 90 %

    Wait of an order
    █ For pickers  ▓ For packers  ▒ For loaders
    Today     ██████▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ 12.63 min
              █ 1.66 + ▓ 10.84 + ▒ 0.13
    3 packers ██████▓▒▒                                      2.41 min
              █ 1.66 + ▓ 0.37 + ▒ 0.38

                             Today   3 packers
    ──────────────────────────────────────────
    Orders                   316     316
    Wait of an order (min)   12.6    2.4
    Last order out           18:32   18:14
    Pickers in use (%)       65      67
    Packers in use (%)       93      64
    Loaders in use (%)       60      62

    ▶ About this run

✓ Simulation agent: done ▸

  Compared with today, the wait is 10.2 minutes shorter (2.4 instead of
  12.6 minutes). With 3 packers and 30 orders an hour, an order waits
  2.4 minutes in all, 0.4 of them for a packer. The packers are busy 64
  % of the day.
```

`odctl down --all` stops the services and removes their containers, with the data in them.

---

## Walkthrough

Open `http://127.0.0.1:8080`. Today, 2 packers handle 30 orders in a mean hour. The page simulates this day when it opens, and compares the others with it.

These steps repeat the picture:

1. Click "Orders wait too long. Would a third packer help?" below the chat. The chat shows the progress of the run, and the view Experiments then has the day with 3 packers beside today. An order waits 2.4 minutes in place of 12.6.
2. Send "And a fourth?". A third column appears, with almost the same wait as 3 packers. The packers are no longer what holds the orders up.
3. Click "When is it busiest?". The view Busy hours opens, with the orders and the waits of each hour.

**Fewer people:** send "One packer is ill tomorrow. What happens?". The badge, the gauge and a warning say that one packer is not enough:

![The view Experiments with one packer: the packers are overloaded, the gauge is red, and the bar of the wait is far higher than today](../assets/images/warehouse-operations-overload.png)

**Time of an order:** "Where does the time go?" divides the 24 minutes of an order into its parts. Each point below is one order:

![The view Order time: a ring in which the wait for packers is the largest part, and a scatter chart of the items and the wait of each order](../assets/images/warehouse-operations-time.png)

**Model:** "How does the simulation work?" shows the way of an order. The tabs Parts and File have the numbers of the model and its YAML file:

![The view Model: a diagram of the steps pick, pack and load with their people, and the packers marked with a warning](../assets/images/warehouse-operations-model.png)

**Other numbers:** the view Experiments has a slider for the packers and a box for the orders. "Let me choose the numbers myself." puts the same form into the chat, with days to try in a carousel:

![The chat with a slider for the packers, a box for the orders an hour, and a carousel of days to try](../assets/images/warehouse-operations-form.png)

**More questions:** "Can 3 packers handle 45 orders an hour?" tries a busier day, and "Is it better with 3 or with 4 packers?" runs both. "Would 12 packers help?" starts no run, because the warehouse has 8 packing tables.

---

## Simulated Day

A [desflow](https://jaehyeon.me/desflow/) model describes one day, from 08:00 to 18:00. Each order is picked, packed and loaded, and waits where all the people of a step are busy:

```yaml title="examples/warehouse_operations/warehouse.yaml:model"
variables: {orders_per_hour: 30}  # the mean of the day

resources:
  pickers: {current_cap: 4, max_cap: 4}
  packers: {current_cap: 2, max_cap: 8}
  loaders: {current_cap: 2, max_cap: 2}

arrivals:
  # Late morning and mid-afternoon bring most orders
  orders:
    gap:
      gen: sample
      dist: exponential
      mean:
        gen: expr
        expr: >-
          3600 / (registry['Warehouse.variables.orders_per_hour']
          * [0.7, 0.8, 1.1, 1.3, 0.8, 0.8, 1.4, 1.5, 1.0, 0.6][min(9, floor(t / 3600))])
    spawn: pick
    attributes:
      items: {gen: integer, bounds: [1, 12]}
      ready: {gen: expr, expr: t}

tasks:
  # An order of 6 items takes about 5 minutes to pick, 3.5 to pack and 2.5 to load
  pick:
    resource: pickers
    vars: {work: {gen: sample, dist: gamma, shape: 9, scale: {gen: expr, expr: (90 + 35 * attr.items) / 9}}}
    service_time: work
```

Each run writes its finished steps to one PostgreSQL table. The server gives the run its id in `DESFLOW_RUN_ID`, and the column `run` holds it:

```yaml title="examples/warehouse_operations/warehouse.yaml:egress"
egress:
  - type: Postgres
    when: {expr: "record.value.run != None"}  # only finished steps have one
    config:
      connection_dsn: ${POSTGRES_DSN}
      tables:
        # All runs share the table, and the column run tells them apart
        warehouse.steps:
          columns:
            run: TEXT
            event_id: TEXT
            task: TEXT
            items: INTEGER
            ready: DOUBLE PRECISION
            waited: DOUBLE PRECISION
            worked: DOUBLE PRECISION
          primary_key: [run, event_id, task]
```

The seed is the same in each run, so two days differ only by the numbers that the question changes.

---

## Runs on the Server

`run_day` starts a run with other start values, follows its status, and reads its figures. The mean waits and the load of the people come from the server, and the hours and the single orders come from PostgreSQL:

```python title="examples/warehouse_operations/simulation.py:run"
async def run_day(
    packers: int,
    orders_per_hour: int,
    report: Callable[[str], Awaitable[None]] = _nothing,
) -> Day:
    """
    Run one day on the server, and read what it wrote.

    Args:
        packers (int): The people who pack, from 1 to 8.
        orders_per_hour (int): The orders of a mean hour.
        report (Callable[[str], Awaitable[None]]): Gets the status of the run, such as
            `running`, until it ends.

    Returns:
        Day: The figures of the day.

    Raises:
        ServerError: The server or PostgreSQL does not answer, or the run failed
            or took too long.
    """
    order = {
        "simulation": NAME,
        "params": {
            "Warehouse.resources.packers.current_cap": packers,
            "Warehouse.variables.orders_per_hour": orders_per_hour,
        },
        "reason": f"{packers_of(packers)}, {orders_per_hour} orders an hour",
    }
    async with _server() as api:
        run = await _follow(api, await _ask(api, "POST", "/runs", json=order), report)
        if run["status"] != "finished":
            print(f"The run {run['run_id']} {run['status']}: {run['error']}")
            raise ServerError("The simulated day failed on the desflow server.")
        telemetry = await _ask(api, "GET", f"/runs/{run['run_id']}/telemetry")
    try:
        # The last point of a series is the figure of the whole day
        figures = {
            name.removeprefix("Warehouse.stats."): series["points"][-1][1]
            for name, series in telemetry["series"].items()
        }
        return await asyncio.to_thread(
            _read_day, run["run_id"], packers, orders_per_hour, figures
        )
    except (KeyError, IndexError) as error:
        print(f"The run {run['run_id']} has no figure {error}")
        raise ServerError("The desflow server gave no figures for the day.") from error
    except psycopg.Error as error:
        print(f"PostgreSQL failed: {error}")
        raise ServerError(
            "PostgreSQL does not give the day. Start it: odctl up desflow-lite"
        ) from error
```

A `ServerError` says what is wrong, and for a missing server or simulation it names the command that helps. The tools return this text, so the assistant tells the user. The original error goes to the terminal of the agent. A run that has not ended after `LONGEST_RUN` seconds is stopped on the server, and so is the run of a question that the user stops in the chat.

---

## Two Agents

The coordinator talks to the user and knows nothing about the warehouse. Two of its tools ask the simulation agent, and only `try_numbers` takes numbers. `last_questions` leaves older questions out, because a small model mixes their numbers with those of the new one. The page keeps the earlier days for the comparison. `with_a_result` refuses an answer with figures before a tool has given any, and `without_inventions` keeps such words out of the chat:

```python title="examples/warehouse_operations/agent.py:coordinator"
def last_questions(messages: list[ModelMessage]) -> list[ModelMessage]:
    """
    Keep the last two questions. "And a fourth?" needs the one before, and a small
    model mixes the numbers of older ones into its answer.

    Args:
        messages (list[ModelMessage]): The conversation.

    Returns:
        list[ModelMessage]: The messages for the model.
    """
    asked = [
        number
        for number, message in enumerate(messages)
        if any(isinstance(part, UserPromptPart) for part in message.parts)
    ]
    return messages[asked[-2:][0] :]


agent = Agent(
    language_model(),
    name="warehouse_operations",
    deps_type=Shared,
    capabilities=[ProcessHistory(last_questions)],
    instructions=(
        "You help the manager of a warehouse, where orders are picked, packed and "
        "loaded. You know nothing about its days yourself, so start with a tool:\n"
        "- try_numbers: the question names a number of packers or of orders, or asks "
        "whether one more or one fewer helps, or somebody is ill\n"
        "- look_at_today: every other question, such as when it is busiest, where the "
        "time goes, or how the simulation works\n"
        "- experiment_form: the user wants to choose the numbers in a form\n"
        "Examples:\n"
        "- And a fourth? 4 packers\n"
        "- One packer is ill. 1 packer\n"
        "- Can 3 packers handle 45 orders? 3 packers, 45 orders an hour\n"
        "- Is 5 or 6 better? Call try_numbers twice, for 5 packers and for 6\n"
        f"Leave out what the question does not name. It is then as today: {PACKERS} "
        f"packers and {ORDERS} orders an hour.\n"
        "After the result, call no other tool. The interface shows the charts, so answer "
        "in one or two short sentences, with the numbers you got."
    ),
)


# One after the other, so that the second day finds today's day of the first
@agent.tool(sequential=True)
async def try_numbers(
    ctx: RunContext[Shared], packers: int = PACKERS, orders_per_hour: int = ORDERS
) -> str:
    """
    Let the simulation agent simulate a day with other numbers than today's.

    Args:
        ctx (RunContext[Shared]): The run of the coordinator.
        packers (int): All packers of the day.
        orders_per_hour (int): Only when the question names a number of orders.
    """
    question = question_of(packers, orders_per_hour)
    return await delegate(ctx, simulation_agent, question)


@agent.tool(sequential=True)
async def look_at_today(
    ctx: RunContext[Shared], topic: Literal["busy_hours", "order_time", "show_model"]
) -> str:
    """
    Let the simulation agent look at a day as it is today.

    Args:
        ctx (RunContext[Shared]): The run of the coordinator.
        topic (Literal["busy_hours", "order_time", "show_model"]): busy_hours for when it
            is busiest, order_time for where the time goes, show_model only for how the
            simulation works.
    """
    return await delegate(ctx, simulation_agent, f"{topic}: look at today")


@agent.output_validator
def with_a_result(ctx: RunContext[Shared], answer: str) -> str:
    """Refuse figures that no tool gave, because a small model invents them."""
    for message in reversed(ctx.messages):
        if any(isinstance(part, ToolReturnPart) for part in message.parts):
            return answer
        if any(isinstance(part, UserPromptPart) for part in message.parts):
            break
    if FIGURE.search(answer):
        raise ModelRetry("You have no result yet. Call a tool, and answer after it.")
    return answer


@agent.tool_plain
def experiment_form() -> str:
    """Show a form in which the user chooses the packers and the orders an hour."""
    return (
        "The form is on the screen, and the user fills it in. Call no other tool. Say in "
        "one sentence that it is ready."
    )
```

The simulation agent has one tool for each topic:

```python title="examples/warehouse_operations/agent.py:simulation"
def tool_of_the_topic(
    ctx: RunContext[Shared], tools: list[ToolDefinition]
) -> list[ToolDefinition]:
    """
    Offer the one tool with whose name the question starts, so that a small model
    cannot choose a wrong one.

    Args:
        ctx (RunContext[Shared]): The run, with its question.
        tools (list[ToolDefinition]): All tools of the simulation agent.

    Returns:
        list[ToolDefinition]: The tool of the topic.
    """
    topic = str(ctx.prompt).partition(":")[0]
    return [tool for tool in tools if tool.name == topic]


simulation_agent = Agent(
    language_model(),
    name="simulation_agent",
    deps_type=Shared,
    capabilities=[PrepareTools(tool_of_the_topic)],
    instructions=(
        "You simulate days of a warehouse. Call your tool, with the numbers of the "
        "question when it takes any."
    ),
)
```

`try_packers` refuses numbers outside the model and numbers that the question does not have. It simulates today first when the page has no such day yet, and returns the comparison as text. A language model repeats these figures and calculates nothing:

```python title="examples/warehouse_operations/agent.py:try"
@simulation_agent.tool
async def try_packers(
    ctx: RunContext[Shared], packers: int, orders_per_hour: int
) -> str:
    """Simulate a day with a number of packers in all, and compare it with today."""
    if ctx.prompt != question_of(packers, orders_per_hour):
        raise ModelRetry(f"Use both numbers of the question. {ctx.prompt}")
    if problem := problem_of(packers, orders_per_hour):
        return problem
    settings = [(packers, orders_per_hour)]
    if not any(simulation.is_today(day) for day in ctx.deps.state.days):
        settings = list(dict.fromkeys([(PACKERS, ORDERS), *settings]))
    try:
        day = (await simulate(ctx, settings, "Experiments"))[-1]
    except ServerError as error:
        return str(error)
    return compare(day, ctx.deps.state.days)


def compare(day: Day, days: list[Day]) -> str:
    """
    Put the result of a day into words that a small model can repeat.

    Args:
        day (Day): The new day.
        days (list[Day]): All days so far.

    Returns:
        str: Who has too much work, then what changed against one packer fewer, or
            else against today, then the figures.
    """
    text = ""
    for load, limit in {"overloaded": OVERLOADED, "busy": BUSY}.items():
        people = " and ".join(s.name for s in day.stations if load_of(s.used) == load)
        if people:
            text += f"Too much work for the {people}, who are {load} with more than "
            text += f"{limit} % of the day in use. "
    setting = (day.packers - 1, day.orders_per_hour)
    fewer = [d for d in days if (d.packers, d.orders_per_hour) == setting]
    today = [d for d in days if simulation.is_today(d) and d is not day]
    text += "".join(f"{change_of(day, other)} " for other in (fewer or today)[:1])
    packers = next(s for s in day.stations if s.name == "packers")
    return text + (
        f"With {name_of(day)}, an order waits {day.wait:.1f} minutes in all, "
        f"{packers.wait:.1f} of them for a packer. The packers are busy "
        f"{packers.used:.0f} % of the day."
    )


def change_of(day: Day, other: Day) -> str:
    """
    Compare the waits of two days.

    Args:
        day (Day): The new day.
        other (Day): The day before the change.

    Returns:
        str: A sentence with both waits.
    """
    name = "today" if simulation.is_today(other) else name_of(other)
    waits = f"{day.wait:.1f} instead of {other.wait:.1f} minutes"
    saved = other.wait - day.wait
    if abs(saved) < 0.5:
        return f"No real help compared with {name}: the wait hardly changes ({waits})."
    word = "shorter" if saved > 0 else "longer"
    return (
        f"Compared with {name}, the wait is {abs(saved):.1f} minutes {word} ({waits})."
    )
```

`delegate` runs the simulation agent and sends its events to the chat, each with the id of the sub-agent. The chat shows them as [the work of a sub-agent](../guides/several-agents.md#show-the-work-of-sub-agents). A small model may call its tools again and again. `until_result` therefore ends the work of the simulation agent at the first result, and `answered` holds the questions that have one. The coordinator cannot ask the same again, and gets at most two results for a message. The coordinator gets the result of the tool with its exact figures. Words without a tool call are no result, because a model may invent them. `delegate` then asks the agent a second time, and after that it says that no day was simulated:

```python title="examples/warehouse_operations/agent.py:show"
@dataclass(kw_only=True)
class Shown(CustomEvent):
    """An event of AG-UI, which the adapter sends as it is."""

    event: BaseEvent

    def to_payload(self) -> BaseEvent:
        """
        Return what the chat receives.

        Returns:
            BaseEvent: The event.
        """
        return self.event


async def until_result(
    events: AsyncIterator[Any], results: list[str]
) -> AsyncIterator[Any]:
    """
    End the work of an agent at the first result of a tool. A small model may
    otherwise call its tool again and again.

    Args:
        events (AsyncIterator[Any]): The events of the agent.
        results (list[str]): Gets the result, with its exact figures.

    Yields:
        Any: The events up to the result.
    """
    async for event in events:
        yield event
        is_result = isinstance(event, FunctionToolResultEvent)
        if is_result and event.part.outcome == "success":
            results.append(str(event.part.content))
            return


async def attempt(
    ctx: RunContext[Shared], helper: Agent[Shared, str], question: str
) -> list[str]:
    """
    Let another agent work once, and send its events to the chat.

    Args:
        ctx (RunContext[Shared]): The run of the coordinator.
        helper (Agent[Shared, str]): The other agent.
        question (str): What the coordinator asks it.

    Returns:
        list[str]: The result of its tool, or nothing. Its own words are no result,
            because a small model invents figures.
    """
    results: list[str] = []
    limits = UsageLimits(request_limit=MOST_REQUESTS)
    async with helper.run_stream_events(
        question, deps=ctx.deps, usage_limits=limits
    ) as work:
        shown = until_result(work, results)
        async for event in AGUIEventStream().transform_stream(shown):
            if isinstance(event, RunErrorEvent):
                print(f"The simulation agent failed: {event.message}")
            elif not isinstance(event, LEFT_OUT):
                owned = event.model_copy(update={"subagent_run_id": ctx.tool_call_id})
                await ctx.emit(Shown(event=owned))
    return results


async def delegate(
    ctx: RunContext[Shared], helper: Agent[Shared, str], question: str
) -> str:
    """
    Let another agent answer a question, and show its work under its name.

    Args:
        ctx (RunContext[Shared]): The run of the coordinator.
        helper (Agent[Shared, str]): The other agent.
        question (str): What the coordinator asks it.

    Returns:
        str: The result of its tool, or a sentence that there is none.
    """
    answered = ctx.deps.answered
    if question in answered or len(answered) >= MOST_RESULTS:
        return "You have the results already. Answer the user now, and call no tool."
    own_id = str(ctx.tool_call_id)
    start = SubagentStartedEvent(subagent_run_id=own_id, name="Simulation agent")
    await ctx.emit(Shown(event=start))
    before = ctx.deps.state.questions
    for _ in range(ATTEMPTS):
        if results := await attempt(ctx, helper, question):
            await ctx.emit(Shown(event=SubagentFinishedEvent(subagent_run_id=own_id)))
            # A refusal and an error change no view, and may be asked again
            if ctx.deps.state.questions > before:
                answered.add(question)
            return results[0]
    failed = SubagentErrorEvent(subagent_run_id=own_id, message=NO_RESULT)
    await ctx.emit(Shown(event=failed))
    return f"{NO_RESULT} Tell the user this, and name no figures."
```

---

## Progress of the Runs

`simulate` sends an activity snapshot each time the status of a run changes. After the last run, `open_view` sends the [shared state](../guides/shared-state.md) with the new days:

```python title="examples/warehouse_operations/agent.py:progress"
async def simulate(
    ctx: RunContext[Shared], settings: list[tuple[int, int]], view: str
) -> list[Day]:
    """
    Run a day for each setting, and tell the chat how far they have come.

    Args:
        ctx (RunContext[Shared]): The run of the simulation agent.
        settings (list[tuple[int, int]]): The packers and the orders an hour of each day.
        view (str): The part of the page that shows the answer.

    Returns:
        list[Day]: The days, in the same order.
    """
    found = ctx.deps.state
    runs: list[dict[str, Any]] = [
        {"packers": packers, "orders_per_hour": orders, "status": "waiting"}
        for packers, orders in settings
    ]

    async def show() -> None:
        event = ActivitySnapshotEvent(
            message_id=f"runs-{ctx.tool_call_id}",
            activity_type="runs",
            content={"runs": runs},
        )
        await ctx.emit(Shown(event=event))

    days = []
    for run in runs:

        async def report(status: str, run: dict[str, Any] = run) -> None:
            if run["status"] != status:
                run["status"] = status
                await show()

        await show()
        try:
            day = await simulation.run_day(
                run["packers"], run["orders_per_hour"], report
            )
        except ServerError:
            await report("failed")
            raise
        await report("finished")
        simulation.keep(found, day)
        days.append(day)
    await open_view(ctx, view)
    return days


async def open_view(ctx: RunContext[Shared], view: str) -> None:
    """
    Send the shared state to the page, which then opens a view.

    Args:
        ctx (RunContext[Shared]): The run of the simulation agent.
        view (str): The name of the view.
    """
    found = ctx.deps.state
    found.view = view
    found.questions += 1
    await ctx.emit(Shown(event=StateSnapshotEvent(snapshot=found.model_dump())))
```

The card function for the activity `runs` draws a [`Progress`](../widgets/data/progress.md) bar and one entry of [`Tasks`](../widgets/data/tasks.md) for each run:

```python title="examples/warehouse_operations/cards.py:progress"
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
```

---

## Cards

One function draws each view from the shared state:

| View | Widgets |
|---|---|
| Experiments | badges with the load of the people, metrics, an alert for people who work more than 75 % of the day, a gauge, a stacked bar chart, a table with a column for each day, and the settings of the run with a link to it on the server |
| Busy hours | a line chart of the orders, and a heatmap of the waits |
| Order time | a pie chart of an order's time, and a scatter chart of its size and wait |
| Model | tabs with a diagram, a tree and the YAML file |

`experiment` puts the newest day beside today:

```python title="examples/warehouse_operations/cards.py:experiment"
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
```

`model` draws the graph that the server returns, with a warning on the people who are overloaded:

```python title="examples/warehouse_operations/cards.py:model"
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
```

---

## Numbers from a Form

The form has a slider for the packers and a box for the orders. A [`Carousel`](../widgets/layout/carousel.md) offers four days to try. The form and the ideas stand on the page, and the tool `experiment_form` shows them in the chat:

```python title="examples/warehouse_operations/cards.py:form"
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
```

The button "Simulate the day" calls `send_try`, which writes the numbers as a message. The question then takes the same way through the two agents as a typed one.

---

## Page of the Warehouse

The page puts `web.chat` at the right, and on a phone below the views. `frame` draws the header with `web.draw_mode_button()`, which switches between light and dark. Until the first click, the page follows the system. A timer hands `session.state` to the views every half second:

```python title="examples/warehouse_operations/web.py:page"
@ui.page("/")
def page() -> None:
    """Show the simulated days. A question to the assistant adds one and opens its view."""
    content, assistant = frame("Warehouse Operations")
    with assistant:
        session = web.chat(
            AGENT,
            title="Warehouse Assistant",
            cards=cards,
            labels=labels,
            actions=actions,
            suggestions=[
                "Orders wait too long. Would a third packer help?",
                "When is it busiest?",
                "Where does the time go?",
            ],
        )

    async def ask(widget: Any, value: Any, values: dict[str, Any]) -> None:
        """Send what the user chose on the page as a message."""
        try:
            await session.send(message_of(values) if widget.id == "try" else value)
        except ChatBusyError as error:
            ui.notify(str(error))

    with content:
        views = Views(ask)
    ui.timer(0.5, lambda: views.refresh(session.state))
    ui.timer(0.1, lambda: open_today(session, views), once=True)
```

`Views` draws the state again only when an agent has changed it, and opens the view of the newest question:

```python title="examples/warehouse_operations/web.py:views"
class Views:
    """The four views of the shared state, each on a tab."""

    def __init__(self, ask: Callable[..., Awaitable[None]]) -> None:
        """
        Draw the tabs, with the choices above the experiments.

        Args:
            ask (Callable[..., Awaitable[None]]): Gets the button that the user presses.
        """
        self.shown: dict[str, Any] = {}
        self.today: dict[str, Any] = {}
        self.places: dict[str, ui.column] = {}
        self.tabs = ui.tabs().props("no-caps align=left dense").classes("w-full")
        with self.tabs:
            for name in VIEWS:
                ui.tab(name).classes("px-2 sm:px-4")
        panels = ui.tab_panels(self.tabs, value="Experiments")
        with panels.classes("w-full bg-transparent"):
            for name in VIEWS:
                with ui.tab_panel(name).classes("p-0 gap-4"):
                    if name == "Experiments":
                        draw_choices(ask)
                    self.places[name] = ui.column().classes("w-full")
                    with self.places[name]:
                        ui.label("The first day is running.").classes(_QUIET)

    def refresh(self, state: dict[str, Any] | None) -> None:
        """
        Draw the shared state when an agent has changed it, and open its view.

        Args:
            state (dict[str, Any] | None): The state of the chat.
        """
        if not state:
            return
        # A question that came before the first day has a state without its parts
        parts = {
            name: state[name] or self.today.get(name) for name in ("days", "model")
        }
        state = state | {name: part for name, part in parts.items() if part}
        if state == self.shown:
            return
        is_answer = state["questions"] != self.shown.get("questions", 0)
        self.shown = copy.deepcopy(state)
        for name, draw in VIEWS.items():
            self.fill(name, draw(self.shown))
        if is_answer:
            self.tabs.set_value(self.shown["view"])

    def fill(self, name: str, card: Card | None) -> None:
        """
        Put a card into a view, in place of the one before.

        Args:
            name (str): The view.
            card (Card | None): The card, or None for an empty view.
        """
        self.places[name].clear()
        if card is not None:
            with self.places[name]:
                web.draw_card(card)
```

`open_today` simulates today's day without an agent, so the page has figures before the first question. When the server does not answer, each view says why, unless a question has an answer by then.
