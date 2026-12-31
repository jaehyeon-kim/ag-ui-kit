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


# --8<-- [start:offer]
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


# --8<-- [end:offer]


# --8<-- [start:ready]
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


# --8<-- [end:ready]


# --8<-- [start:agent]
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
        "- how the drivers do: compare_drivers\n"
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


# --8<-- [end:agent]


def _or_retry(work: Any, *arguments: Any) -> Any:
    """Tell the model why the database refused something, so that it can answer or correct it."""
    try:
        return work(*arguments)
    except (ValueError, database.NoRoutes) as error:
        raise ModelRetry(str(error)) from error


# --8<-- [start:read]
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
        how = f"{late} minute{'s' * (late != 1)} late" if late else "on time"
        return f"{name} got the parcel today at {stop['delivered']}, {how}."
    if stop["day"]:
        return f"{name} gets the parcel on {name_of_day(stop['day'])} at {due}."
    if stop["expected"]:
        van, expected = stop["van"], stop["expected"]
        text = f"Van {van} brings the parcel of {name} at about {expected}."
        return f"{text} It is due at {due}."
    return f"The parcel of {name} still has no van. It is due at {due}."


# --8<-- [end:read]


# --8<-- [start:stops]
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


# --8<-- [end:stops]


# --8<-- [start:delivery]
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


# --8<-- [end:delivery]


# --8<-- [start:figures]
@agent.tool_plain
def compare_drivers() -> dict[str, Any]:
    """Compare the drivers in the last three days. Stars go up to 5, shares are in percent."""
    rows = _or_retry(database.drivers_of_three_days)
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


# --8<-- [end:figures]


# --8<-- [start:endpoint]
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
# --8<-- [end:endpoint]
