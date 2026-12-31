# Web Channel

`ag_ui_kit.web` shows a chat with an AG-UI agent in a [NiceGUI](https://nicegui.io/) page. `web.run` serves a page that holds only the chat, and `web.chat` draws the chat inside an existing page. It needs the extra `web`, as [Installation](https://jaehyeon.me/ag-ui-kit/latest/get-started/installation/#install) shows.

______________________________________________________________________

## Open a Chat

`web.run(agent)` serves the page at `http://127.0.0.1:8080`, opens it in the browser and returns when the program is stopped. `agent` is the address of an AG-UI endpoint, an agent object, or [a mapping of names and agents](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/index.md). [First Chat](https://jaehyeon.me/ag-ui-kit/latest/get-started/first-chat/#open-it-in-the-browser) has a complete file.

[Options](https://jaehyeon.me/ag-ui-kit/latest/configuration/options/index.md) lists every argument.

The page has no login, and other computers cannot open it by default. [`ag-ui-kit serve`](https://jaehyeon.me/ag-ui-kit/latest/server/index.md) starts the same chat from a command and has a login.

### Notices

A notice says that the agent has finished or asks something while the user looks at another window or tab:

- **Title:** the title of the browser tab gets a dot in front. It goes when the user comes back.
- **Notice of the browser:** the button with the bell asks the browser for permission. The button goes once the user has answered. A click on a notice opens its conversation.

The notice holds the title of the chat and "The answer is ready" or "The agent asks". It holds nothing of the conversation, because a locked screen can show it. `Labels` sets the words.

Browsers allow notices only for a page over https, or on `localhost`. Chrome on Android shows none for a page, so only the title changes there. `notices=False` switches off the dot, the bell and the notice.

______________________________________________________________________

## Draw a Component

A component is a function that draws NiceGUI elements in place of a card. It suits what no [widget](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md) shows, such as a Sankey diagram. Register the function in a `ComponentRegistry`, and pass the registry as `components`:

```python
components = ComponentRegistry()


@components.tool("follow_orders")
def follow_orders(result):
    """Draw the ways of the orders as a Sankey diagram, where width is an amount."""
    names = dict.fromkeys(way[end] for way in result for end in ("from", "to"))
    ui.echart(
        {
            "title": {"text": "Orders of this week"},
            "tooltip": {},
            "series": [
                {
                    "type": "sankey",
                    "top": 40,
                    "right": 90,
                    "data": [{"name": name} for name in names],
                    "links": [
                        {
                            "source": way["from"],
                            "target": way["to"],
                            "value": way["orders"],
                        }
                        for way in result
                    ],
                    # From few orders to many
                    "color": ["#93c5fd", "#1d4ed8"],
                    "lineStyle": {"color": "source"},
                }
            ],
        }
    )
```

The function draws at the place of the card and returns nothing. When it raises an error, the card or the line of the tool call is shown in its place, and the log of the program holds the error. The options of `ui.echart` are those of [ECharts](https://echarts.apache.org/en/option.html#series-sankey). A chart takes the colours of the chat, unless `theme` of `ui.echart` sets others.

______________________________________________________________________

## Embed the Chat in a Page

`web.chat` draws the chat at the current place of a NiceGUI page and returns its `ChatSession`:

```python
@ui.page("/")
def page():
    """Put the chat below a heading of the application."""
    ui.label("Main Street Shop").classes("text-2xl")
    frame = "border border-gray-300 rounded-xl overflow-hidden"
    with ui.column().classes(f"w-full h-[680px] {frame}"):
        web.chat(
            agent,
            title="Shop Assistant",
            components=components,
            suggestions=["What happened to the orders of this week?"],
        )


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(host="127.0.0.1", port=8080, title="Main Street Shop")
```

It takes almost the same [options](https://jaehyeon.me/ag-ui-kit/latest/configuration/options/#chat-in-a-page) as `web.run`:

- **Height:** the chat fills the element around it, which needs a height.
- **Session:** `session.send("...")` sends a message from another part of the page.
- **Reload:** with `user`, the conversation stays when the page is loaded again, and the agent works on meanwhile. Without it, the conversation ends with the page. `web.run` keeps the conversation of a browser tab in both cases.

### As a Panel

`layout` sets where the chat opens:

| `layout`    | Where the chat opens                                               |
| ----------- | ------------------------------------------------------------------ |
| `"inline"`  | in its place on the page                                           |
| `"sidebar"` | at the right side of the window, over its full height              |
| `"popup"`   | above a button in the corner, and over the whole window on a phone |

For `"sidebar"` and `"popup"`, a button in the corner opens the chat, and Escape or the cross closes it. The panel covers the page and does not move it. Any other value raises a `ValueError`.

### Serve Several Users

`web.run` gives each browser tab a separate conversation and every user the same options. For a token per user, pass [a function as `headers`](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/connect-an-agent/index.md), or call `web.chat` in a page that knows the user:

```python
@ui.page("/")
def page():
    """Open a chat for the user of this browser."""
    token = app.storage.user.get("token")
    if token is None:
        return RedirectResponse("/login")
    with ui.column().classes("w-full h-screen"):
        web.chat(
            "http://127.0.0.1:8000",
            title="Shop Assistant",
            headers={"Authorization": f"Bearer {token}"},
        )
```

NiceGUI signs the cookie that names the browser with `storage_secret` of `ui.run`. Whoever knows this secret can write the cookie of another user. Set a secret that stays the same after a restart. `users.py` reads it from the variable `STORAGE_SECRET`, and its default is only for a first try.

All users share one Python process:

- **Waiting:** a function that needs time, such as a front-end tool that calls another service, has to be `async`. Otherwise every chat stops until it returns.
- **Memory:** `web.run` keeps the conversation of a closed tab in memory for 30 days, and `web.chat` with `user` for an hour. `app.storage.max_tab_storage_age` of NiceGUI, set before `web.run`, changes the 30 days, in seconds.

______________________________________________________________________

## Agent Settings

`settings` is a `Card` whose boxes the user fills in for the agent, such as a list of models. `forwarded_props` holds values that the user does not see. The agent gets both with each run, in the field `forwarded_props` of AG-UI:

```python
settings = Card(
    widgets=[
        Select(
            id="model",
            label="Model",
            options=[
                Option(label="Fast", value="small-model"),
                Option(label="Thorough", value="large-model"),
            ],
            value="small-model",
            look="list",
        ),
        Checkbox(id="short", label="Short answers", value=False),
    ]
)
options = {
    "title": "Shop Assistant",
    "settings": settings,
    "forwarded_props": {"shop": "Main Street"},
    "suggestions": ["Which orders are late?"],
}
```

A button beside the message box shows the present choice and opens the card. The chat adds the button Save, which checks the boxes first. In the terminal, F5 opens the card.

| Rule                                            | What happens otherwise                                  |
| ----------------------------------------------- | ------------------------------------------------------- |
| each box has a `value` that it takes            | `ValueError` at the start                               |
| the card has at least one box                   | `ValueError` at the start                               |
| the card has no `Button` and no `PasswordInput` | `ValueError` at the start. Send a secret with `headers` |
| the id of a box is not in `forwarded_props`     | `ValueError` at the start                               |

A new conversation starts with the settings of the one before it. A kept conversation keeps its settings. When a box does not take a kept value any more, such as a model that is gone, the box gets its first value.

The agent reads the values by the id of the box. This endpoint of Pydantic AI chooses its model:

```python
# Scripted models for the example. Use the models of a provider in their place
MODELS = {
    "small-model": TestModel(custom_output_text="Orders 1041 and 1042."),
    "large-model": TestModel(custom_output_text="Orders 1041 and 1042 are late."),
}


async def run(request):
    """Answer one run with the model that the user chose."""
    adapter = await AGUIAdapter.from_request(request, agent=agent, include_usage=True)
    model = MODELS[adapter.run_input.forwarded_props["model"]]
    return adapter.streaming_response(adapter.run_stream(model=model))
```

A client can send any value, so the agent looks the name up in a list and does not pass it on.

______________________________________________________________________

## Answers and Texts

Under each answer stand the buttons Copy and Answer again. Answer again takes the old answer away and starts a new run. With [`conversations`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/#continue-in-a-new-conversation), a third button goes on from the answer in a new conversation. These options change the texts and add functions, and `terminal.run` takes them too:

```python
labels = Labels(
    language="de",
    welcome="Womit kann ich helfen?",
    placeholder="Nachricht schreiben",
    good_answer="Gute Antwort",
    bad_answer="Schlechte Antwort",
    rating_comment="Was war falsch? (freiwillig)",
    thought_briefly="Kurz nachgedacht",
    tools_used="{count} Werkzeuge benutzt",
    tools={"list_orders": "Bestellungen lesen"},
)


def forward(message, session):
    """Send an answer on. Here it only appears as a note on the page."""
    ui.notify("An das Team gesendet")


def rated(message, session):
    """Keep what the user thinks of an answer: up, down or None, and why."""
    print(message.run_id, message.rating, message.comment)


def report(error):
    """Tell the operators of the page about an error."""
    print(f"error: {error}")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop",
        labels=labels,
        message_actions={"Weiterleiten": forward},
        on_rating=rated,
        on_error=report,
        suggestions=["Welche Bestellungen sind verspätet?"],
    )
```

| Option            | What it takes                                                                                                                                                                                                                                                                                                                                                                                      |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `labels`          | a `Labels` with the texts of the chat. A text that is left out stays English. `language` is the code of their language, with which a screen reader chooses its voice. `tools` names each tool. [`Labels`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Labels) lists all texts. An unknown name in braces raises a `ValueError`, and a value that is no text a `TypeError` |
| `message_actions` | a function for each button, by its label. The function gets the answer and the session                                                                                                                                                                                                                                                                                                             |
| `on_rating`       | a function of the answer and the session, as [Ratings](#ratings) shows                                                                                                                                                                                                                                                                                                                             |
| `on_error`        | a function of each error of a run, a front-end tool or a card. The chat shows the error too, and after a failed run the button Try again                                                                                                                                                                                                                                                           |

What the agent thinks before it answers is one line, "Thought for 4 seconds". Two or more tool calls in a row, with no card between them, are one line, "Used 2 tools". A click opens either.

### Ratings

`on_rating` adds the buttons Good answer and Bad answer. Without it, there are none. After a press on Bad answer, a box takes an optional comment:

The function runs at once, and again when the user sends a comment. It reads these fields of the answer:

| Field             | Value                                                                            |
| ----------------- | -------------------------------------------------------------------------------- |
| `message.rating`  | `"up"`, `"down"`, or `None` when a second press takes the rating back            |
| `message.comment` | the comment, or an empty text. The box on the web takes at most 2,000 characters |
| `message.run_id`  | the id of the run that wrote the answer. The agent gets the same id with the run |

With `run_id`, a rating finds the trace of its answer. This example uses [Langfuse](https://langfuse.com/docs/observability/features/user-feedback). The agent makes the id of the trace from the id of the run:

```python
langfuse = get_client()
Agent.instrument_all()
agent = Agent(model, instructions="You help the staff of a shop with its orders.")


async def run(request):
    """Answer one run, in a trace whose id comes from the id of the run."""
    adapter = await AGUIAdapter.from_request(request, agent=agent)
    trace_id = langfuse.create_trace_id(seed=adapter.run_input.run_id)

    async def answer():
        with langfuse.start_as_current_observation(
            name="chat", trace_context={"trace_id": trace_id}
        ):
            async for event in adapter.run_stream():
                yield event

    return adapter.streaming_response(answer())
```

The chat makes the same id, and adds the rating to the trace as a score:

```python
langfuse = get_client()


def rated(message, session):
    """Add the rating and its comment to the trace of the run that wrote the answer."""
    langfuse.create_score(
        trace_id=langfuse.create_trace_id(seed=message.run_id),
        name="user-rating",
        value={"up": "good", "down": "bad", None: "taken back"}[message.rating],
        data_type="CATEGORICAL",
        comment=message.comment or None,
        # The same id and time let a later rating replace the earlier one
        score_id=f"rating-{message.id}",
        timestamp=message.time,
    )


if __name__ in {"__main__", "__mp_main__"}:
    web.run("http://127.0.0.1:8000", title="Shop Assistant", on_rating=rated)
```

Both programs need the package `langfuse`, and the address and the keys of the Langfuse project in the variables `LANGFUSE_BASE_URL`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY`.

### Token Usage

`show_usage=True` shows below each answer how many tokens it took, and `on_usage` gives the tokens of each run to a function. `terminal.run` takes both options too:

```python
TOKENS = Counter()


def count(usage, session):
    """Add the tokens of a run to those of its user."""
    TOKENS[session.user] += usage.total_tokens or 0


options = {
    "title": "Shop Assistant",
    "show_usage": True,
    "on_usage": count,
    "suggestions": ["Which orders are late?"],
}
```

`on_usage` gets a [`Usage`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Usage) and the session after each run that reports a count. `ChatSession.usage` is the sum of the conversation. The line below an answer adds up all runs since the last message of the user.

A count that the agent does not report is `None`, and not 0. When a run reported nothing or was stopped, `is_complete` is `False`, and the line says "at least 1 204" or "unknown". An error in the function goes to `on_error`, and the answer stays.

[Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/connect-an-agent/#tokens-failed-tools-and-forwarded-values) lists the frameworks that send the tokens. Pydantic AI needs `include_usage=True`, as in [Agent Settings](#agent-settings).

______________________________________________________________________

## Change or Queue a Message

| Key                 | What it does                                                                          |
| ------------------- | ------------------------------------------------------------------------------------- |
| Enter               | sends the message. On a phone or a tablet, it starts a new line, and the button sends |
| Shift and Enter     | starts a new line                                                                     |
| Up, in an empty box | brings back the last message                                                          |
| Page Up, Page Down  | scrolls the chat                                                                      |

**Change:** the pencil beside a message of the user opens it. The chat says that the messages below it are removed. They go when the user presses Send, and the agent answers again from there. What a tool did in them, such as a cancelled order, is not undone.

**Queue:** the message box stays open while the agent answers. A message sent then waits above the box and goes out when the answer is complete. The pencil puts it back into the box, and the cross removes it. After a run that failed or was stopped, the message is not sent and returns to the box.

______________________________________________________________________

## Commands and Suggestions

A `Command` is a function that the user starts with a slash at the start of the message box. It has a name, a description for the list, and the function:

```python
def late(argument, session):
    """Send a question. The text after the name of the command is the argument."""
    return f"Which orders of {argument or 'all shops'} are late?"


async def new(argument, session):
    """Start again. A command that returns nothing sends nothing."""
    await session.new()


commands = [
    Command("late", "Ask for the late orders of a shop", late),
    Command("new", "Start a new conversation", new),
]
```

The function gets the text after the name, and the session. A text that it returns is sent as the message of the user. It may be async.

The arrow keys choose a command in the list, Enter or Tab writes it into the box, and Escape closes the list. Enter after a full name runs it. A text with an unknown name, such as a path, is sent as it is. When a command fails, the chat names the command, puts the typed text back into the box, and gives the error to `on_error`.

The name of a command has letters, digits, `_` and `-`. Another sign, or two commands of one name, raise a `ValueError`.

`suggestions` takes a list, or [a function of the session](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/shared-state/#offer-messages-that-fit-the-state) that runs after each answer. The chat does not wait for an async function, which can ask a small model:

```python
async def suggest(session):
    """Offer what the user may ask next, as a small model could work it out."""
    if not session.messages:
        return ["Which orders are late?"]
    await asyncio.sleep(1)  # the call of the model
    return ["Where are the parcels?"]


if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", commands=commands, suggestions=suggest)
```

The next message cancels a function that still runs. When the function fails, the chat shows no suggestions, and `on_error` gets the error.

______________________________________________________________________

## Speak and Listen

`voice` takes a `web.Voice`, which adds a microphone to the message box and a button under each answer that reads it aloud:

```python
async def transcribe(recording):
    """Turn speech into text. Here every recording says the same."""
    print(recording.file_name, len(recording.data), "bytes")
    await asyncio.sleep(1)  # the call of a speech model with recording.data
    return "Which orders are late?"


voice = web.Voice(transcribe=transcribe, read_aloud=True)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", voice=voice)
```

| Field         | Default | Type     | What it does                                                                                           |
| ------------- | ------- | -------- | ------------------------------------------------------------------------------------------------------ |
| `transcribe`  | `None`  | function | turns a `Recording` into text. Without it, there is no microphone                                      |
| `read_aloud`  | `False` | bool     | adds the button that reads an answer                                                                   |
| `language`    | `""`    | text     | the language of the answers, such as `"de-DE"`. Without it, that of the browser                        |
| `max_seconds` | `120`   | int      | after how many seconds a recording ends by itself, from 1 to 600. Another number raises a `ValueError` |

One of `transcribe` and `read_aloud` has to be set, or `web.Voice` raises a `ValueError`.

The words stand in the message box, where the user corrects them before sending. Enter starts and finishes a recording, and Escape discards it. A recording also ends when the chat is closed. When `transcribe` fails, the chat says so, and `on_error` gets the error. Browsers give the microphone only to a page over https, or on `localhost`.

Where the sound and the text go:

- **Recording:** it goes to the server of the application, and from there only to `transcribe`. ag-ui-kit does not keep it. When `transcribe` calls a service, tell the users which one.
- **Answer:** a voice of the user's device reads it. Some browsers also offer voices that send the text to the servers of their maker, and ag-ui-kit does not use those. When the device has no voice for the language, the chat says so.
- **Speech recognition of the browser:** it is not used, because some browsers send the sound to the servers of their maker for it.

______________________________________________________________________

## Runnable Example

`docs/snippets/web-channel/example.py` holds the page with the Sankey diagram:

```bash
uv run --all-extras python docs/snippets/web-channel/example.py
```

The other files of this page are in the same folder:

| File                                    | What it holds                                                                                  |
| --------------------------------------- | ---------------------------------------------------------------------------------------------- |
| `users.py`                              | the page that knows its user                                                                   |
| `settings.py`, `settings_agent.py`      | the chat with settings, started with `web` or `terminal`, and the agent that chooses its model |
| `usage.py`                              | the chat with tokens, started with `web` or `terminal`                                         |
| `answers.py`                            | the buttons under an answer and the German texts                                               |
| `langfuse_agent.py`, `langfuse_chat.py` | the agent and the chat with Langfuse                                                           |
| `commands.py`                           | the commands and the suggestions                                                               |
| `voice.py`                              | the microphone                                                                                 |

______________________________________________________________________

## Full Files

example.py

```python
"""A NiceGUI component in place of a card, and the chat inside a NiceGUI page."""

from nicegui import ui

from ag_ui_kit import ComponentRegistry, ScriptedAgent, web
from ag_ui_kit.client.scripted import call_tool, say

WAYS = [
    {"from": "Web shop", "to": "Packed", "orders": 54},
    {"from": "Web shop", "to": "Cancelled", "orders": 6},
    {"from": "Phone", "to": "Packed", "orders": 12},
    {"from": "Phone", "to": "Cancelled", "orders": 5},
    {"from": "Packed", "to": "Delivered", "orders": 58},
    {"from": "Packed", "to": "Sent back", "orders": 8},
]

agent = ScriptedAgent(
    [[call_tool("follow_orders", result=WAYS), say("Eight orders came back.")]],
    repeat=True,
)

components = ComponentRegistry()


@components.tool("follow_orders")
def follow_orders(result):
    """Draw the ways of the orders as a Sankey diagram, where width is an amount."""
    names = dict.fromkeys(way[end] for way in result for end in ("from", "to"))
    ui.echart(
        {
            "title": {"text": "Orders of this week"},
            "tooltip": {},
            "series": [
                {
                    "type": "sankey",
                    "top": 40,
                    "right": 90,
                    "data": [{"name": name} for name in names],
                    "links": [
                        {
                            "source": way["from"],
                            "target": way["to"],
                            "value": way["orders"],
                        }
                        for way in result
                    ],
                    # From few orders to many
                    "color": ["#93c5fd", "#1d4ed8"],
                    "lineStyle": {"color": "source"},
                }
            ],
        }
    )


@ui.page("/")
def page():
    """Put the chat below a heading of the application."""
    ui.label("Main Street Shop").classes("text-2xl")
    frame = "border border-gray-300 rounded-xl overflow-hidden"
    with ui.column().classes(f"w-full h-[680px] {frame}"):
        web.chat(
            agent,
            title="Shop Assistant",
            components=components,
            suggestions=["What happened to the orders of this week?"],
        )


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(host="127.0.0.1", port=8080, title="Main Street Shop")
```

users.py

```python
"""A chat that sends the token of the user who has logged in."""

import os

from fastapi.responses import RedirectResponse
from nicegui import app, ui

from ag_ui_kit import web


@ui.page("/login")
def login():
    """Take the token as it is. A real application asks its login service."""

    def enter():
        app.storage.user["token"] = token.value
        ui.navigate.to("/")

    token = ui.input("Token", password=True)
    ui.button("Log in", on_click=enter)


@ui.page("/")
def page():
    """Open a chat for the user of this browser."""
    token = app.storage.user.get("token")
    if token is None:
        return RedirectResponse("/login")
    with ui.column().classes("w-full h-screen"):
        web.chat(
            "http://127.0.0.1:8000",
            title="Shop Assistant",
            headers={"Authorization": f"Bearer {token}"},
        )


if __name__ in {"__main__", "__mp_main__"}:
    # NiceGUI signs the cookie of a user with this secret
    secret = os.environ.get("STORAGE_SECRET", "only for this example")
    ui.run(host="127.0.0.1", port=8080, storage_secret=secret)
```

settings.py

```python
"""Lets the user choose a model and a length for the answers. Run it with `web` or `terminal`."""

import sys

from ag_ui_kit import Card, Checkbox, Option, ScriptedAgent, Select
from ag_ui_kit.client.scripted import say


def answer(run_input):
    """Say what arrived. An agent picks its model with the same values."""
    props = run_input.forwarded_props
    length = "short" if props["short"] else "full"
    return say(f"A {length} answer from **{props['model']}** for {props['shop']}.")


agent = ScriptedAgent([answer], repeat=True, delay=0.05)

settings = Card(
    widgets=[
        Select(
            id="model",
            label="Model",
            options=[
                Option(label="Fast", value="small-model"),
                Option(label="Thorough", value="large-model"),
            ],
            value="small-model",
            look="list",
        ),
        Checkbox(id="short", label="Short answers", value=False),
    ]
)
options = {
    "title": "Shop Assistant",
    "settings": settings,
    "forwarded_props": {"shop": "Main Street"},
    "suggestions": ["Which orders are late?"],
}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
```

settings_agent.py

```python
"""An agent at http://127.0.0.1:8000 that reads its model from the settings of the chat."""

import uvicorn
from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

agent = Agent(instructions="You help the staff of a shop with its orders.")

# Scripted models for the example. Use the models of a provider in their place
MODELS = {
    "small-model": TestModel(custom_output_text="Orders 1041 and 1042."),
    "large-model": TestModel(custom_output_text="Orders 1041 and 1042 are late."),
}


async def run(request):
    """Answer one run with the model that the user chose."""
    adapter = await AGUIAdapter.from_request(request, agent=agent, include_usage=True)
    model = MODELS[adapter.run_input.forwarded_props["model"]]
    return adapter.streaming_response(adapter.run_stream(model=model))


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

answers.py

```python
"""Buttons under each answer, and texts in German."""

from nicegui import ui

from ag_ui_kit import Labels, ScriptedAgent, web
from ag_ui_kit.client.scripted import call_tool, say, think

agent = ScriptedAgent(
    [
        [
            think("Die Bestellungen kommen aus zwei Listen."),
            call_tool("list_orders", {"status": "late"}, result=[1041, 1042]),
            call_tool("list_orders", {"status": "packed"}, result=[1043]),
            say("Die Bestellungen **1041** und **1042** sind verspätet."),
        ]
    ],
    repeat=True,
)

labels = Labels(
    language="de",
    welcome="Womit kann ich helfen?",
    placeholder="Nachricht schreiben",
    good_answer="Gute Antwort",
    bad_answer="Schlechte Antwort",
    rating_comment="Was war falsch? (freiwillig)",
    thought_briefly="Kurz nachgedacht",
    tools_used="{count} Werkzeuge benutzt",
    tools={"list_orders": "Bestellungen lesen"},
)


def forward(message, session):
    """Send an answer on. Here it only appears as a note on the page."""
    ui.notify("An das Team gesendet")


def rated(message, session):
    """Keep what the user thinks of an answer: up, down or None, and why."""
    print(message.run_id, message.rating, message.comment)


def report(error):
    """Tell the operators of the page about an error."""
    print(f"error: {error}")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop",
        labels=labels,
        message_actions={"Weiterleiten": forward},
        on_rating=rated,
        on_error=report,
        suggestions=["Welche Bestellungen sind verspätet?"],
    )
```

langfuse_agent.py

```python
"""An agent at http://127.0.0.1:8000 whose runs become traces in Langfuse."""

import uvicorn
from langfuse import get_client
from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

model = TestModel(custom_output_text="Orders 1041 and 1042 are late.")

langfuse = get_client()
Agent.instrument_all()
agent = Agent(model, instructions="You help the staff of a shop with its orders.")


async def run(request):
    """Answer one run, in a trace whose id comes from the id of the run."""
    adapter = await AGUIAdapter.from_request(request, agent=agent)
    trace_id = langfuse.create_trace_id(seed=adapter.run_input.run_id)

    async def answer():
        with langfuse.start_as_current_observation(
            name="chat", trace_context={"trace_id": trace_id}
        ):
            async for event in adapter.run_stream():
                yield event

    return adapter.streaming_response(answer())


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

langfuse_chat.py

```python
"""A chat that sends each rating to the trace of the answer in Langfuse."""

from langfuse import get_client

from ag_ui_kit import web

langfuse = get_client()


def rated(message, session):
    """Add the rating and its comment to the trace of the run that wrote the answer."""
    langfuse.create_score(
        trace_id=langfuse.create_trace_id(seed=message.run_id),
        name="user-rating",
        value={"up": "good", "down": "bad", None: "taken back"}[message.rating],
        data_type="CATEGORICAL",
        comment=message.comment or None,
        # The same id and time let a later rating replace the earlier one
        score_id=f"rating-{message.id}",
        timestamp=message.time,
    )


if __name__ in {"__main__", "__mp_main__"}:
    web.run("http://127.0.0.1:8000", title="Shop Assistant", on_rating=rated)
```

usage.py

```python
"""Shows the tokens of each answer and adds them up. Run it with `web` or `terminal`."""

import sys
from collections import Counter

from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import report_usage, say

agent = ScriptedAgent(
    [
        [
            say("Orders **1041**, **1042** and **1044** are late."),
            report_usage(1180, 24, model="small-model"),
        ]
    ],
    repeat=True,
    delay=0.05,
)

TOKENS = Counter()


def count(usage, session):
    """Add the tokens of a run to those of its user."""
    TOKENS[session.user] += usage.total_tokens or 0


options = {
    "title": "Shop Assistant",
    "show_usage": True,
    "on_usage": count,
    "suggestions": ["Which orders are late?"],
}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
```

commands.py

```python
"""Adds commands to the message box, and suggestions that follow each answer."""

import asyncio

from ag_ui_kit import Command, ScriptedAgent, web
from ag_ui_kit.client.scripted import say


def answer(run_input):
    """Play the agent of the shop."""
    if "late" in run_input.messages[-1].content:
        return say("Orders **1041** and **1042** are late.")
    return say("The carrier has had both parcels since Monday.")


agent = ScriptedAgent([answer], repeat=True, delay=0.05)


def late(argument, session):
    """Send a question. The text after the name of the command is the argument."""
    return f"Which orders of {argument or 'all shops'} are late?"


async def new(argument, session):
    """Start again. A command that returns nothing sends nothing."""
    await session.new()


commands = [
    Command("late", "Ask for the late orders of a shop", late),
    Command("new", "Start a new conversation", new),
]


async def suggest(session):
    """Offer what the user may ask next, as a small model could work it out."""
    if not session.messages:
        return ["Which orders are late?"]
    await asyncio.sleep(1)  # the call of the model
    return ["Where are the parcels?"]


if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", commands=commands, suggestions=suggest)
```

voice.py

```python
"""Lets the user speak a message and hear the answer."""

import asyncio

from ag_ui_kit import ScriptedAgent, web
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent(
    [say("Two orders are late. Order **1042** has waited longest.")],
    repeat=True,
    delay=0.05,
)


async def transcribe(recording):
    """Turn speech into text. Here every recording says the same."""
    print(recording.file_name, len(recording.data), "bytes")
    await asyncio.sleep(1)  # the call of a speech model with recording.data
    return "Which orders are late?"


voice = web.Voice(transcribe=transcribe, read_aloud=True)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", voice=voice)
```
