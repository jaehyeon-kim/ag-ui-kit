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


# --8<-- [start:show]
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


# --8<-- [end:show]


# --8<-- [start:progress]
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


# --8<-- [end:progress]


# --8<-- [start:simulation]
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
# --8<-- [end:simulation]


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


# --8<-- [start:try]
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


# --8<-- [end:try]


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


# --8<-- [start:coordinator]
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


# --8<-- [end:coordinator]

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
