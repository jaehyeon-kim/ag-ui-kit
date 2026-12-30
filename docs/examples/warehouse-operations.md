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

The files are in [`examples/warehouse_operations`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples/warehouse_operations). [odctl](https://jaehyeon.me/odctl/) starts the desflow server and PostgreSQL. `load.py` uploads the model of the warehouse to that server, and removes the days that were simulated before:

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
    odctl up desflow-lite

    # 4. Upload the warehouse to the server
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
    ag-ui-kit examples get warehouse-operations
    cd warehouse-operations
    pip install -r requirements.txt

    # 3. Start the desflow server and PostgreSQL
    odctl up desflow-lite

    # 4. Upload the warehouse to the server
    python load.py

    # 5. Choose the language model, and start the agent
    export LLM_MODEL=ollama:qwen3.5:4b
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
    opening = datetime.combine(datetime.now(), time(database.OPENS_AT))
    order = {
        "simulation": NAME,
        "logical_start_time": opening.isoformat(),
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

`delegate` runs the simulation agent and sends its events to the chat, each with the id of the sub-agent. The chat shows them as [the work of a sub-agent](../guides/agents/several-agents.md#show-the-work-of-sub-agents). A small model may call its tools again and again. `until_result` therefore ends the work of the simulation agent at the first result, and `answered` holds the questions that have one. The coordinator cannot ask the same again, and gets at most two results for a message. The coordinator gets the result of the tool with its exact figures. Words without a tool call are no result, because a model may invent them. `delegate` then asks the agent a second time, and after that it says that no day was simulated:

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

`simulate` sends an activity snapshot each time the status of a run changes. After the last run, `open_view` sends the [shared state](../guides/agents/shared-state.md) with the new days:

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

The card function for the activity `runs` draws a [`Progress`](../components/widgets/data/progress.md) bar and one entry of [`Tasks`](../components/widgets/data/tasks.md) for each run:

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

### Numbers from a Form

The form has a slider for the packers and a box for the orders. A [`Carousel`](../components/widgets/layout/carousel.md) offers four days to try. The form and the ideas stand on the page, and the tool `experiment_form` shows them in the chat:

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

---

## Full Files

`ag-ui-kit examples get warehouse-operations` downloads these files:

??? example "warehouse.yaml"

    ```yaml title="examples/warehouse_operations/warehouse.yaml"
    # One day of a warehouse, from 08:00 to 18:00.
    # Each order is picked, packed and loaded.
    # A run can start with other values for the packers and for
    # the variable orders_per_hour.
    simulation:
      sim_id: Warehouse
      factor: 0  # as fast as the computer allows
      random_seed: 7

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
        payload: &row
          run: "${DESFLOW_RUN_ID:-local}"  # the server sets the id of the run
          items: {gen: attr, name: items}
          ready: {gen: attr, name: ready}
          waited: {gen: expr, expr: "max(0, t - work - attr.ready)"}
          worked: {gen: var, name: work}
        set: &done {ready: {gen: expr, expr: t}}
        next: pack
      pack:
        resource: packers
        vars: {work: {gen: sample, dist: gamma, shape: 9, scale: {gen: expr, expr: (90 + 20 * attr.items) / 9}}}
        service_time: work
        payload: *row
        set: *done
        next: load
      load:
        resource: loaders
        vars: {work: {gen: sample, dist: gamma, shape: 9, scale: 16.7}}
        service_time: work
        payload: *row

    # The gates close at 18:00, and the staff finish the orders that are left
    run: {until: 10 hours, drain: true}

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

??? example "simulation.py"

    ```python title="examples/warehouse_operations/simulation.py"
    """The simulated days of the warehouse, which the desflow server runs.

    The agent and the page both use it, and both get the same `Found`.
    """

    import asyncio
    import os
    from collections.abc import Awaitable, Callable
    from contextlib import suppress
    from datetime import datetime, time
    from pathlib import Path
    from typing import Any, Literal

    import anyio
    import httpx
    import psycopg
    from pydantic import BaseModel

    import database

    # The desflow server that `odctl up desflow-lite` starts
    URL = os.environ.get("DESFLOW_URL", "http://127.0.0.1:8090").rstrip("/")
    LOGIN = (
        os.environ.get("DESFLOW_USER", "user"),
        os.environ.get("DESFLOW_PASSWORD", "password"),
    )
    MODEL = Path(__file__).with_name("warehouse.yaml")
    NAME = "warehouse"
    """The name of the simulation on the server."""
    PACKERS = 2
    """The packers of today."""
    ORDERS = 30
    """The orders of a mean hour of today."""
    BUSY, OVERLOADED = 75, 90
    """The percent of the day from which on people are busy, and overloaded."""
    LONGEST_RUN = 60
    """The seconds after which a run is stopped. One day takes about two."""
    _ENDED = ("finished", "failed", "stopped", "cancelled", "lost")


    class ServerError(Exception):
        """The desflow server or PostgreSQL gives no result. Its text is for the user."""


    def load_of(used: float) -> Literal["fine", "busy", "overloaded"]:
        """
        Say how much people have to do.

        Args:
            used (float): The percent of the day in which they work.

        Returns:
            Literal["fine", "busy", "overloaded"]: The word for it.
        """
        if used > OVERLOADED:
            return "overloaded"
        return "busy" if used > BUSY else "fine"


    def packers_of(count: int) -> str:
        """
        Write a number of packers.

        Args:
            count (int): The number.

        Returns:
            str: The words, such as "1 packer" or "3 packers".
        """
        return f"{count} packer{'' if count == 1 else 's'}"


    class Station(BaseModel):
        """The people of one step, such as the packers."""

        name: str
        people: int
        used: float  # percent of the day
        wait: float  # mean minutes that an order waits for them


    class Day(BaseModel):
        """One simulated day of the warehouse."""

        run_id: str
        packers: int
        orders_per_hour: int
        orders: int
        wait: float  # mean minutes that an order waits, over all steps
        last_out: str
        stations: list[Station]
        hours: list[database.Hour]
        parts: list[database.Part]
        sizes: list[database.Size]


    class Model(BaseModel):
        """The model as the server runs it."""

        nodes: list[dict[str, Any]]
        edges: list[dict[str, Any]]
        text: str


    class Found(BaseModel):
        """What the agents and the page share. The newest day is the last one."""

        days: list[Day] = []
        model: Model | None = None
        view: str = "Experiments"
        """The part of the page that answers the last question."""
        questions: int = 0


    async def _ask(api: httpx.AsyncClient, method: str, path: str, **body: Any) -> Any:
        """Send one request. The user gets a sentence, and the terminal the reason."""
        try:
            answer = await api.request(method, path, **body)
        except httpx.HTTPError as error:
            print(f"The desflow server does not answer: {error!r}")
            raise ServerError(
                f"The desflow server does not answer at {URL}. "
                "Start it: odctl up desflow-lite"
            ) from error
        if answer.status_code == 401:
            raise ServerError("The desflow server refuses the login.")
        if answer.status_code == 404:
            raise ServerError(
                "The desflow server has no such simulation. Upload it: python load.py"
            )
        if answer.is_error:
            print(f"The desflow server refuses {method} {path}: {answer.text}")
            raise ServerError("The desflow server could not do this. Please try again.")
        if "json" in answer.headers.get("content-type", ""):
            return answer.json()
        return answer.text


    def _server() -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=f"{URL}/api/v1", auth=LOGIN, timeout=30)


    async def _nothing(status: str) -> None:
        """Take the status of a run that nobody follows."""


    async def _follow(
        api: httpx.AsyncClient,
        run: dict[str, Any],
        report: Callable[[str], Awaitable[None]],
    ) -> dict[str, Any]:
        """Wait for the end of a run, and stop one for which nobody waits any more."""
        path = f"/runs/{run['run_id']}"
        try:
            async with asyncio.timeout(LONGEST_RUN):
                while run["status"] not in _ENDED:
                    await report(run["status"])
                    await asyncio.sleep(0.2)
                    run = await _ask(api, "GET", path)
        except TimeoutError as error:
            raise ServerError(
                f"The day did not end within {LONGEST_RUN} seconds, so it was stopped. "
                "Please try again."
            ) from error
        finally:
            if run["status"] not in _ENDED:
                # The shield lets this request go out after Stop in the chat
                with anyio.move_on_after(5, shield=True), suppress(ServerError):
                    await _ask(api, "POST", f"{path}/stop")
        return run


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
        opening = datetime.combine(datetime.now(), time(database.OPENS_AT))
        order = {
            "simulation": NAME,
            "logical_start_time": opening.isoformat(),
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


    def _read_day(
        run_id: str, packers: int, orders_per_hour: int, figures: dict[str, float]
    ) -> Day:
        """Join the figures of the server with the rows that the run wrote to PostgreSQL."""
        stations = [
            Station(
                name=people,
                people=int(figures[f"resources.{people}.capacity"]),
                used=figures[f"resources.{people}.utilization_avg"],
                wait=figures[f"tasks.{step}.wait_mean"] / 60,
            )
            for step, people in database.STEPS.items()
        ]
        return Day(
            run_id=run_id,
            packers=packers,
            orders_per_hour=orders_per_hour,
            orders=int(figures["flows.orders.finished"]),
            wait=sum(station.wait for station in stations),
            last_out=database.last_out(run_id),
            stations=stations,
            hours=database.hours(run_id),
            parts=database.parts(run_id),
            sizes=database.sizes(run_id),
        )


    async def upload() -> None:
        """
        Give the model to the server, in place of an earlier one.

        Raises:
            ServerError: The server does not answer, or it cannot read the model.
        """
        path = f"/sims/{NAME}"
        files = [("files", (MODEL.name, MODEL.read_bytes()))]
        try:
            async with _server() as api, asyncio.timeout(LONGEST_RUN):
                await _ask(api, "PUT", path, files=files)
                while (sim := await _ask(api, "GET", path))["parse_status"] == "pending":
                    await asyncio.sleep(0.2)
        except TimeoutError as error:
            raise ServerError(
                f"The desflow server did not read {MODEL.name} within {LONGEST_RUN} seconds."
            ) from error
        if sim["parse_status"] != "ok":
            print(f"The desflow server cannot read {MODEL.name}: {sim}")
            raise ServerError(f"The desflow server cannot read {MODEL.name}.")


    async def read_model() -> Model:
        """
        Read the model that the server runs, as a graph and as its file.

        Returns:
            Model: The boxes, the arrows and the text.

        Raises:
            ServerError: The server does not answer, or it has no such simulation.
        """
        async with _server() as api:
            found = await _ask(api, "GET", f"/sims/{NAME}")
            graph = (await _ask(api, "GET", f"/sims/{NAME}/graph"))["graph"]
            text = await _ask(api, "GET", f"/sims/{NAME}/files/{found['entry_file']}")
        # The documentation marks its excerpts in the file
        lines = [line for line in text.splitlines() if "--8<--" not in line]
        return Model(nodes=graph["nodes"], edges=graph["edges"], text="\n".join(lines))


    def is_today(day: Day) -> bool:
        """
        Tell whether a day has the setting of today, which the others are compared with.

        Args:
            day (Day): The day.

        Returns:
            bool: True for today's packers and orders.
        """
        return (day.packers, day.orders_per_hour) == (PACKERS, ORDERS)


    def keep(found: Found, day: Day) -> None:
        """
        Add a day to what was found, in place of an earlier one with the same setting.

        Args:
            found (Found): What the agents and the page share.
            day (Day): The new day.
        """
        setting = (day.packers, day.orders_per_hour)
        found.days = [
            d for d in found.days if (d.packers, d.orders_per_hour) != setting
        ] + [day]


    async def open_today() -> Found:
        """
        Run today's setting and read the model, for a page that has just opened.

        Returns:
            Found: The day and the model.

        Raises:
            ServerError: The server or PostgreSQL gives no result.
        """
        model, day = await asyncio.gather(read_model(), run_day(PACKERS, ORDERS))
        return Found(days=[day], model=model)
    ```

??? example "database.py"

    ```python title="examples/warehouse_operations/database.py"
    """The PostgreSQL database to which each simulated day writes its steps.

    All runs share the table `warehouse.steps`, and its column `run` holds the id of the run.
    """

    import os
    from collections.abc import Iterator
    from contextlib import contextmanager
    from typing import Any

    import psycopg
    from psycopg.rows import dict_row
    from pydantic import BaseModel

    # The PostgreSQL that `odctl up desflow-lite` starts
    ADDRESS = os.environ.get(
        "WAREHOUSE_DB", "postgresql://user:password@127.0.0.1:5432/odctl"
    )
    STEPS = {"pick": "pickers", "pack": "packers", "load": "loaders"}
    """The steps of an order, each with the people who do it."""
    OPENS_AT = 8
    """The hour at which the simulated day starts."""


    class Hour(BaseModel):
        """One hour of the day."""

        start: str
        orders: int
        waits: dict[str, float | None]  # mean minutes by step, None when nothing came


    class Part(BaseModel):
        """One part of the time that an order takes."""

        name: str
        minutes: float


    class Size(BaseModel):
        """One order, by its items and how long it waited in all."""

        items: int
        wait: float


    @contextmanager
    def _opened() -> Iterator[psycopg.Connection[dict[str, Any]]]:
        """Open the database for one piece of work."""
        with psycopg.connect(
            ADDRESS, row_factory=dict_row, connect_timeout=3
        ) as connection:
            yield connection


    def prepare() -> None:
        """
        Check that PostgreSQL answers, before the agent or the page starts.

        Raises:
            SystemExit: It does not.
        """
        try:
            with _opened() as db:
                db.execute("SELECT 1")
        except psycopg.OperationalError as error:
            raise SystemExit(
                f"PostgreSQL does not answer. Start it: odctl up desflow-lite\n{error}"
            ) from error


    def forget_days() -> None:
        """
        Remove every simulated day.

        Raises:
            SystemExit: PostgreSQL does not answer.
        """
        prepare()
        with _opened() as db:
            query = "SELECT to_regclass('warehouse.steps') AS steps"
            row = db.execute(query).fetchone()
            if row and row["steps"]:
                db.execute("DELETE FROM warehouse.steps")


    def clock(seconds: float) -> str:
        """
        Name a time of the simulated day, which can end after midnight.

        Args:
            seconds (float): The time since the warehouse opened.

        Returns:
            str: The time, such as "18:14" or "03:44, next day".
        """
        hours, minutes = divmod(OPENS_AT * 60 + int(seconds // 60), 60)
        days, hour = divmod(hours, 24)
        later = {0: "", 1: ", next day"}.get(days, f", day {days + 1}")
        return f"{hour:02}:{minutes:02}{later}"


    def hours(run_id: str) -> list[Hour]:
        """
        Count the orders of each hour, and how long they waited at each step.

        Args:
            run_id (str): The run.

        Returns:
            list[Hour]: The hours, from the first to the last one with an order.
        """
        query = """
    SELECT CAST(FLOOR(ready / 3600) AS INTEGER) AS hour, task, COUNT(*) AS orders,
        AVG(waited) / 60 AS wait
    FROM warehouse.steps WHERE run = %s GROUP BY 1, 2
    """
        with _opened() as db:
            rows = db.execute(query, [run_id]).fetchall()
        found = {(row["hour"], row["task"]): row for row in rows}
        last = max((hour for hour, _ in found), default=-1)
        return [
            Hour(
                start=clock(hour * 3600),
                orders=found.get((hour, "pick"), {}).get("orders", 0),
                waits={step: found.get((hour, step), {}).get("wait") for step in STEPS},
            )
            for hour in range(last + 1)
        ]


    def parts(run_id: str) -> list[Part]:
        """
        Divide the mean time of an order into waits and work.

        Args:
            run_id (str): The run.

        Returns:
            list[Part]: The wait and the work of each step, in minutes.
        """
        query = """
    SELECT task, AVG(waited) / 60 AS wait, AVG(worked) / 60 AS work
    FROM warehouse.steps WHERE run = %s GROUP BY task
    """
        names = {"pick": "Picking", "pack": "Packing", "load": "Loading"}
        with _opened() as db:
            rows = {row["task"]: row for row in db.execute(query, [run_id]).fetchall()}
        return [
            part
            for step, people in STEPS.items()
            if step in rows
            for part in (
                Part(name=f"Wait for {people}", minutes=rows[step]["wait"]),
                Part(name=names[step], minutes=rows[step]["work"]),
            )
        ]


    def sizes(run_id: str) -> list[Size]:
        """
        List the orders by their size and their wait.

        Args:
            run_id (str): The run.

        Returns:
            list[Size]: One entry for each order.
        """
        query = """
    SELECT MAX(items) AS items, SUM(waited) / 60 AS wait
    FROM warehouse.steps WHERE run = %s GROUP BY event_id
    """
        with _opened() as db:
            rows = db.execute(query, [run_id]).fetchall()
        return [Size(items=row["items"], wait=round(row["wait"], 1)) for row in rows]


    def last_out(run_id: str) -> str:
        """
        Find when the last order left the warehouse.

        Args:
            run_id (str): The run.

        Returns:
            str: The time, or an empty text for a day without orders.
        """
        query = """
    SELECT MAX(ready + waited + worked) AS ended FROM warehouse.steps WHERE run = %s
    """
        with _opened() as db:
            row = db.execute(query, [run_id]).fetchone()
        if row is None or row["ended"] is None:
            return ""
        return clock(row["ended"])
    ```

??? example "agent.py"

    ```python title="examples/warehouse_operations/agent.py"
    """Warehouse Operations: a coordinator that delegates to a simulation agent.

    It needs the desflow server and PostgreSQL: odctl up desflow-lite
    Upload the simulation once: python load.py
    Run it with: python agent.py
    """

    import os
    import re
    from collections.abc import AsyncIterator
    from dataclasses import dataclass, field
    from typing import Any, Literal

    import uvicorn
    from ag_ui.core import (
        ActivitySnapshotEvent,
        BaseEvent,
        RunErrorEvent,
        RunFinishedEvent,
        RunStartedEvent,
        StateSnapshotEvent,
        SubagentErrorEvent,
        SubagentFinishedEvent,
        SubagentStartedEvent,
        TextMessageContentEvent,
        TextMessageEndEvent,
        TextMessageStartEvent,
        ToolCallResultEvent,
    )
    from pydantic_ai import Agent, CustomEvent, ModelRetry, RunContext
    from pydantic_ai.capabilities import PrepareTools, ProcessHistory
    from pydantic_ai.conversation_store import InMemoryConversationStore
    from pydantic_ai.messages import (
        FunctionToolResultEvent,
        ModelMessage,
        ToolReturnPart,
        UserPromptPart,
    )
    from pydantic_ai.tools import ToolDefinition
    from pydantic_ai.ui import StateDeps
    from pydantic_ai.ui.ag_ui import AGUIAdapter, AGUIEventStream
    from pydantic_ai.usage import UsageLimits
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import Response
    from starlette.routing import Route

    import database
    import simulation
    from model import language_model
    from simulation import (
        BUSY,
        ORDERS,
        OVERLOADED,
        PACKERS,
        Day,
        Found,
        ServerError,
        load_of,
        packers_of,
    )

    MOST_PACKERS = 8
    """The packing tables of the warehouse."""
    FEWEST_ORDERS, MOST_ORDERS = 10, 60

    FIGURE = re.compile(r"\d")
    THOUGHT_END = "</think>"
    """Ollama sometimes leaves this mark of the model in an answer."""

    ATTEMPTS = 2
    """Ollama refuses an answer when a small model writes a tool call wrongly."""
    MOST_REQUESTS = 8
    """A run of an agent is stopped after so many requests to the model."""
    MOST_RESULTS = 2
    """The results that one message can ask for, which are enough for a comparison."""

    NO_RESULT = "No day was simulated. Please try again."
    WORDS = (TextMessageStartEvent, TextMessageContentEvent, TextMessageEndEvent)
    """The events of what an agent says."""
    LEFT_OUT = (RunStartedEvent, RunFinishedEvent, *WORDS)
    """The events of the simulation agent that the chat does not get. The run is that of
    the coordinator, and only the result of a tool counts."""


    @dataclass
    class Shared(StateDeps[Found]):
        """What the two agents share while they answer one message."""

        answered: set[str] = field(default_factory=set)
        """The questions to the simulation agent that have a result."""


    Today = Literal["today"]
    """A small model often writes the call of a tool without parameters wrongly."""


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


    def problem_of(packers: int, orders_per_hour: int) -> str:
        """
        Say why a day cannot be simulated.

        Args:
            packers (int): The people who pack.
            orders_per_hour (int): The orders of a mean hour.

        Returns:
            str: The reason, or an empty text when it can.
        """
        if packers < 1:
            return (
                "Not simulated: without a packer, no order leaves the warehouse. Tell the "
                "user that a day needs at least 1 packer, and try no other number."
            )
        if packers > MOST_PACKERS:
            return (
                f"Not simulated: the warehouse has {MOST_PACKERS} packing tables, so there "
                f"is no room for {packers} packers. Tell the user this, and try no other "
                "number."
            )
        if not FEWEST_ORDERS <= orders_per_hour <= MOST_ORDERS:
            return (
                f"Not simulated: the model holds for {FEWEST_ORDERS} to {MOST_ORDERS} "
                f"orders an hour, and not for {orders_per_hour}. Tell the user this, and "
                "try no other number."
            )
        return ""


    def name_of(day: Day) -> str:
        """
        Name a day by its setting.

        Args:
            day (Day): The day.

        Returns:
            str: The name, such as "3 packers and 30 orders an hour".
        """
        return f"{packers_of(day.packers)} and {day.orders_per_hour} orders an hour"


    def question_of(packers: int, orders_per_hour: int) -> str:
        """
        Write the question to the simulation agent about a day.

        Args:
            packers (int): The people who pack.
            orders_per_hour (int): The orders of a mean hour.

        Returns:
            str: The question, which starts with the name of the tool.
        """
        return f"try_packers: {packers_of(packers)}, {orders_per_hour} orders an hour"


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


    @simulation_agent.tool
    async def busy_hours(ctx: RunContext[Shared], day_name: Today) -> str:
        """Simulate today, and find the hours with the most orders and the longest waits."""
        try:
            (day,) = await simulate(ctx, [(PACKERS, ORDERS)], "Busy hours")
        except ServerError as error:
            return str(error)
        busiest = max(day.hours, key=lambda hour: hour.orders)
        wait, step, start = max(
            (wait, step, hour.start)
            for hour in day.hours
            for step, wait in hour.waits.items()
            if wait is not None
        )
        return (
            f"With {name_of(day)}, most orders come in the hour from {busiest.start}: "
            f"{busiest.orders}. The longest wait is in the hour from {start}: "
            f"{wait:.0f} minutes for the {database.STEPS[step]}."
        )


    @simulation_agent.tool
    async def order_time(ctx: RunContext[Shared], day_name: Today) -> str:
        """Simulate today, and divide the time of an order into waits and work."""
        try:
            (day,) = await simulate(ctx, [(PACKERS, ORDERS)], "Order time")
        except ServerError as error:
            return str(error)
        parts = sorted(day.parts, key=lambda part: -part.minutes)
        total = sum(part.minutes for part in parts)
        listed = ", ".join(f"{p.name.lower()} {p.minutes:.1f}" for p in parts)
        return (
            f"With {name_of(day)}, an order takes {total:.0f} minutes. The largest part is: "
            f"{parts[0].name.lower()}. All parts in minutes: {listed}."
        )


    @simulation_agent.tool
    async def show_model(ctx: RunContext[Shared], day_name: Today) -> str:
        """Show how the simulated warehouse works: its steps, its people and its file."""
        try:
            model = await simulation.read_model()
        except ServerError as error:
            return str(error)
        ctx.deps.state.model = model
        await open_view(ctx, "Model")
        people = ", ".join(
            f"{node['capacity']} {node['label']}"
            for node in model.nodes
            if node["kind"] == "resource"
        )
        steps = ", ".join(node["label"] for node in model.nodes if node["kind"] == "task")
        return (
            f"The page shows the model. An order goes through these steps: {steps}. Today "
            f"there are {people}. An order waits where all of them are busy."
        )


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


    conversations = InMemoryConversationStore()


    async def without_marks(events: AsyncIterator[BaseEvent]) -> AsyncIterator[BaseEvent]:
        """End an answer at the mark, after which a small model writes it again."""
        begun: set[str] = set()
        ended: set[str] = set()
        async for event in events:
            if isinstance(event, TextMessageContentEvent):
                if event.message_id in ended:
                    continue
                words, mark, rest = event.delta.partition(THOUGHT_END)
                if words.strip():
                    begun.add(event.message_id)
                if mark and event.message_id in begun:
                    ended.add(event.message_id)
                elif mark:  # nothing was said yet, so the answer comes after the mark
                    words = rest
                if not words:
                    continue
                event = event.model_copy(update={"delta": words})
            yield event


    async def without_inventions(
        events: AsyncIterator[BaseEvent],
    ) -> AsyncIterator[BaseEvent]:
        """Leave out words with a figure that come before the first result of a tool."""
        has_result = False
        held: list[BaseEvent] = []
        async for event in events:
            has_result = has_result or isinstance(event, ToolCallResultEvent)
            if has_result or not isinstance(event, WORDS):
                yield event
                continue
            held.append(event)
            if isinstance(event, TextMessageEndEvent):
                if not FIGURE.search("".join(getattr(e, "delta", "") for e in held)):
                    for one in held:
                        yield one
                held = []


    async def for_users(events: AsyncIterator[BaseEvent]) -> AsyncIterator[BaseEvent]:
        """Show a sentence in place of the text of an error, which goes to the terminal."""
        async for event in events:
            if isinstance(event, RunErrorEvent):
                print(f"The run failed: {event.message}")
                text = "Something went wrong on our side. Please try again."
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
        events = adapter.run_stream(deps=Shared(Found()), usage_limits=limits)
        answer = without_inventions(without_marks(events))
        return adapter.streaming_response(for_users(answer))


    app = Starlette(routes=[Route("/", run, methods=["POST"])])

    if __name__ == "__main__":
        database.prepare()
        port = int(os.environ.get("AGENT_PORT", "8000"))
        uvicorn.run(app, host="127.0.0.1", port=port)
    ```

??? example "model.py"

    ```python title="examples/warehouse_operations/model.py"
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

    ```python title="examples/warehouse_operations/cards.py"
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
    ```

??? example "web.py"

    ```python title="examples/warehouse_operations/web.py"
    """Opens the days of the warehouse in the browser, with the assistant beside them.

    Start the agent first, then: python web.py
    """

    import copy
    import os
    from collections.abc import Awaitable, Callable
    from typing import Any

    from nicegui import ui

    import database
    import simulation
    from ag_ui_kit import Alert, Card, ChatBusyError, ChatSession, Header, web
    from cards import AGENT, VIEWS, actions, cards, form, ideas, labels, message_of

    _QUIET = "text-slate-500 dark:text-zinc-400"


    def frame(title: str) -> tuple[ui.column, ui.column]:
        """
        Draw the page: its title, the place for its content, and the assistant.

        The assistant is at the right, and on a phone in the lower half of the screen.

        Args:
            title (str): The name of the application.

        Returns:
            tuple[ui.column, ui.column]: The places for the content and for the assistant.
        """
        ui.colors(primary="#2563eb")
        ui.query("body").classes("bg-slate-50 dark:bg-zinc-950")
        ui.query(".nicegui-content").classes("p-0")
        edge = "border-slate-200 bg-[white] dark:bg-zinc-900 dark:border-zinc-700"
        with ui.element("div").classes("flex no-wrap flex-col lg:flex-row w-full h-dvh"):
            with ui.column().classes(
                "w-full lg:w-auto grow min-w-0 min-h-0 h-1/2 lg:h-full gap-0 no-wrap"
            ):
                with ui.row().classes(
                    f"w-full items-center gap-3 px-6 py-3 border-b {edge}"
                ):
                    web.draw_logo()
                    ui.label(title).classes("text-base font-semibold grow")
                    web.draw_mode_button()
                content = ui.column().classes(
                    "w-full grow min-h-0 overflow-auto px-4 lg:px-6 py-4 gap-4 no-wrap"
                )
            assistant = ui.column().classes(
                "w-full lg:w-[420px] shrink-0 h-1/2 lg:h-full border-t lg:border-t-0 "
                f"lg:border-l {edge}"
            )
        return content, assistant


    def draw_choices(ask: Callable[..., Awaitable[None]]) -> None:
        """
        Draw the form and the ideas side by side.

        Args:
            ask (Callable[..., Awaitable[None]]): Gets the button that the user presses.
        """
        with ui.element("div").classes("grid sm:grid-cols-2 w-full gap-4"):
            for title, widgets in {"Try a day": form(), "Ideas": [ideas()]}.items():
                with ui.column().classes("min-w-0"):
                    web.draw_card(Card(widgets=[Header(text=title), *widgets]), ask)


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


    async def open_today(session: ChatSession, views: Views) -> None:
        """
        Fill the page with today's setting, before anybody asks.

        Args:
            session (ChatSession): The chat, whose state the page shows.
            views (Views): The views, which say why when there is no day.
        """
        try:
            found = await simulation.open_today()
        except simulation.ServerError as error:
            if session.state:  # a question has been answered meanwhile
                return
            alert = Alert(title="No day was simulated", text=str(error), style="danger")
            for name in VIEWS:
                views.fill(name, Card(widgets=[alert]))
            return
        views.today = found.model_dump()
        if not session.state:
            await session.set_state(views.today)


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


    if __name__ in {"__main__", "__mp_main__"}:
        database.prepare()
        ui.run(
            host="127.0.0.1",
            port=int(os.environ.get("WEB_PORT", "8080")),
            title="Warehouse Operations",
            favicon=web.favicon(),
            reload=False,
            show=False,
        )
    ```

??? example "app.yaml"

    ```yaml title="examples/warehouse_operations/app.yaml"
    title: Warehouse Operations
    description: Simulated days that show how many people a warehouse needs
    icon: icon.svg
    model: ollama:qwen3.5:4b
    agent: agent.py
    web: web.py
    data: load.py
    variables:
      - WAREHOUSE_DB
      - DESFLOW_URL
      - DESFLOW_USER
      - DESFLOW_PASSWORD
    ```

??? example "icon.svg"

    ```xml title="examples/warehouse_operations/icon.svg"
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
      <rect width="64" height="64" rx="14" fill="#2563eb"/>
      <path d="M32 11 54 24v28H10V24z" fill="#fff"/>
      <path d="M18 29h28v23H18z" fill="#2563eb"/>
      <path d="M27 32h10v8H27zM21 43h10v9H21zM33 43h10v9H33z" fill="#fff"/>
    </svg>
    ```

??? example "load.py"

    ```python title="examples/warehouse_operations/load.py"
    """Uploads the model of the warehouse, and removes the days that were simulated before.

    desflow and PostgreSQL have to run: python load.py
    """

    import asyncio

    import database
    import simulation


    def main() -> None:
        """
        Prepare the services for the first question.

        Raises:
            SystemExit: PostgreSQL or the desflow server does not answer, or the server cannot
                read the model.
        """
        database.forget_days()
        try:
            asyncio.run(simulation.upload())
        except simulation.ServerError as error:
            raise SystemExit(str(error)) from error
        print("The warehouse is ready.")


    if __name__ == "__main__":
        main()
    ```

??? example "requirements.txt"

    ```text title="examples/warehouse_operations/requirements.txt"
    ag-ui-kit[web,terminal]>=0.6.0
    # With the clients of the cloud models
    pydantic-ai-slim[ag-ui,openai,anthropic,google]>=2.84.0
    uvicorn>=0.38.0
    # Uploads the simulation to the desflow server, and starts its runs
    httpx>=0.27
    psycopg[binary]>=3.2
    # Starts the desflow server and PostgreSQL
    odctl>=1.16.0,<2
    ```

??? example "terminal.py"

    ```python title="examples/warehouse_operations/terminal.py"
    """Opens Warehouse Operations in the terminal.

    Start the agent first, then: python terminal.py
    """

    from ag_ui_kit import terminal
    from cards import AGENT, actions, cards, labels, show_answers

    # The web page shows the days beside the chat, and the terminal inside it
    show_answers()

    if __name__ == "__main__":
        terminal.run(
            AGENT,
            title="Warehouse Operations",
            cards=cards,
            actions=actions,
            labels=labels,
            suggestions=["Orders wait too long. Would a third packer help?"],
        )
    ```
