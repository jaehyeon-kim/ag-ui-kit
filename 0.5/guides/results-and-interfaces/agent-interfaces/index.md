# Agent Interfaces

An agent can describe an interface, such as a form with a chart, in [A2UI](https://a2ui.org/), a format in JSON. The option `a2ui` draws it in the chat with the [widgets](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md) of ag-ui-kit, on the web and in the terminal. This guide is about interfaces of the agent. For cards that the application makes, see [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md).

______________________________________________________________________

## Turn On A2UI

`web.run` and `terminal.run` take an `A2UI` as `a2ui`. Without it, nothing of an interface is drawn:

```python
interfaces = A2UI()

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        suggestions=["I want to return order 1042."],
        a2ui=interfaces,
    )
```

| Option of `A2UI` | Default | What it does                                                                                                                                                                                                                    |
| ---------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `tool`           | `False` | Offers the agent the tool `render_a2ui`, for an agent that does not know A2UI. The description of the tool is part of each request                                                                                              |
| `catalog`        | `None`  | The widgets and the functions that the tool offers, as a [`Catalog`](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/widget-catalog/index.md). Without it, the tool describes the general components of A2UI |
| `picture_hosts`  | `()`    | The servers whose pictures, videos and sounds are loaded, such as `images.example.com`. One of another server is a link                                                                                                         |
| `agent_values`   | `False` | Lets a value and a check of a card call a [function of the agent](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/catalog-functions/#call-a-function-of-the-agent). Each call starts a run                   |

______________________________________________________________________

## Sources of an Interface

| Agent                                                     | What it needs     |
| --------------------------------------------------------- | ----------------- |
| returns A2UI from a tool, under the key `a2ui_operations` | `A2UI()`          |
| uses the A2UI middleware or toolkit of AG-UI              | `A2UI()`          |
| does not know A2UI                                        | `A2UI(tool=True)` |

With a tool that returns A2UI, the code of the agent writes the form, and the model only chooses when to show it:

```python
agent = Agent(
    FunctionModel(stream_function=answer),
    instructions="You help customers. Show the return form when one asks for it.",
)


@agent.tool_plain
def return_form():
    """Show the form for the return of an order."""
    return FORM
```

With `tool=True`, the model writes the whole interface. The chat returns a mistake to the agent, which can then try again. A small model makes such mistakes often, and a catalog with few widgets helps it.

______________________________________________________________________

## Components

`FORM` of the example holds a flat list of components. The one with the id `root` stands at the top, and the others are named by their ids. `Tabs` holds the form and a chart, and `{"@path": "/note"}` connects a box to the data:

```python
COMPONENTS = [
    {
        "id": "root",
        "component": "Column",
        "children": ["title", "parts"],
    },
    {"id": "title", "component": "Text", "text": "Return order 1042", "variant": "h2"},
    {
        "id": "parts",
        "component": "Tabs",
        "tabs": [
            {"title": "Form", "child": "form"},
            {"title": "Refund", "child": "refund"},
        ],
    },
    {
        "id": "refund",
        "component": "BarChart",
        "title": "Days until the money is back",
        "unit": "days",
        "data": [
            {"way": "Voucher", "days": 2},
            {"way": "Card", "days": 3},
            {"way": "Bank transfer", "days": 5},
        ],
    },
    {
        "id": "form",
        "component": "Column",
        "children": ["reason", "date", "note", "send"],
    },
    {
        "id": "reason",
        "component": "ChoicePicker",
        "label": "Why do you return it?",
        "options": REASONS,
        "value": {"@path": "/reason"},
    },
    {
        "id": "date",
        "component": "DateTimeInput",
        "label": "Pick-up day",
        "enableDate": True,
        "value": {"@path": "/date"},
    },
    {
        "id": "note",
        "component": "TextField",
        "label": "What happened?",
        "value": {"@path": "/note"},
        "@checks": [
            {
                "condition": {
                    "@call": "required",
                    "args": {"value": {"@path": "/note"}},
                },
                "message": "Write a few words.",
            }
        ],
    },
    {
        "id": "send",
        "component": "Button",
        "variant": "primary",
        "child": "send-text",
        "action": {
            "event": {
                "name": "return_order",
                "context": {
                    "reason": {"@path": "/reason"},
                    "date": {"@path": "/date"},
                    "note": {"@path": "/note"},
                },
            }
        },
    },
    {"id": "send-text", "component": "Text", "text": "Send the return"},
]

surface = {"surfaceId": "return-1042"}
FORM = {
    "a2ui_operations": [
        {"version": "1.0", "createSurface": surface},
        {
            "version": "1.0",
            "updateComponents": {**surface, "components": COMPONENTS},
        },
        {
            "version": "1.0",
            "updateDataModel": {
                **surface,
                "value": {"reason": ["damaged"], "date": "2026-12-30", "note": ""},
            },
        },
    ]
}
```

The chat reads A2UI 1.0 and 0.9. Version 0.9 writes `path`, `call` and `checks` without the sign `@`. The chat draws every component of the [basic catalog](https://a2ui.org/specification/v1.0-a2ui/):

| Component                                                                                   | What the chat draws                                                                                                                                              |
| ------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Tabs`                                                                                      | [`Tabs`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/tabs/index.md)                                                                           |
| `Modal`                                                                                     | a [`Collapsible`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/collapsible/index.md) with the words of its button                              |
| `Row`                                                                                       | one line, a row of buttons and boxes, or [`Columns`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/columns/index.md) where the parts are longer |
| `TextField`                                                                                 | an `Input`, a `NumberInput` or a `PasswordInput`, by its `variant`                                                                                               |
| `DateTimeInput`                                                                             | a `DateInput` or a `TimeInput`. In the terminal, a date is typed as `2026-12-30` and a time as `14:30`                                                           |
| `CheckBox`                                                                                  | a `Checkbox`                                                                                                                                                     |
| `ChoicePicker`                                                                              | a `Select`, with a search when it is `filterable`                                                                                                                |
| `Slider`                                                                                    | a `Slider`                                                                                                                                                       |
| `Video`, `AudioPlayer`                                                                      | a `Video` or an `Audio` from a server in `picture_hosts`, and a link otherwise                                                                                   |
| `Icon`                                                                                      | the words for a screen reader, if it has any                                                                                                                     |
| `Table` and the charts of another catalog, such as `BarChart`, `DonutChart` or `GaugeChart` | the [widget](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md) for it, from its `rows`, `data` or `value`                                        |
| any other component                                                                         | its title, its values and its button                                                                                                                             |

A card holds a container inside a container. What lies deeper is drawn below its title. The colours come from the `Theme` of the chat.

______________________________________________________________________

## Answer to the Agent

A button with an `event` sends the values that its `context` names. The chat first runs the `@checks` of those boxes, and shows the message of a check that fails. The agent then gets a message of the user, which holds the name of the event and the values as JSON:

```python
def booked(run_input):
    """Read the pressed button from the user's last message."""
    _, _, text = run_input.messages[-1].content.partition("A2UI user action:\n")
    context = json.loads(text)["context"]
    return say(f"Thank you. We collect order 1042 on **{context['date']}**.")
```

- **Types:** a number is sent as a number, and an empty number, date or time as `null`.
- **Checks in the agent:** the values come from the user, so the agent has to check them again before it acts on them.
- **`actions`:** the names of these buttons do not reach the `actions` of the application.

A button with a `functionCall` runs a function in place of the event, see [Catalog Functions](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/catalog-functions/index.md). An A2UI card can also ask for an [approval](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/approvals/#a2ui-card-of-the-agent).

______________________________________________________________________

## Security and Limits

The text of an interface can come from a document or a web page that the model read. The chat treats it as untrusted:

- **No code:** a text is shown as text, and a link opens only `http` and `https` addresses.
- **Pictures, videos and sounds:** one from a server is a link, because its address can carry data out of the chat. `picture_hosts` names the servers to load from.
- **Passwords:** a password goes to the agent with the button, as every value does. The saved [conversation](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md) and the [inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/inspector/index.md) hold the message without it, and the box is empty after the click. A text in which the agent repeats the password is saved as it is.

| Limit                                              | Value |
| -------------------------------------------------- | ----- |
| Interfaces in one place of the chat                | 20    |
| Components of an interface                         | 1,000 |
| Components inside each other                       | 50    |
| Characters of JSON for one place, with all changes | 1 MB  |
| Texts, boxes, buttons and rows that are drawn      | 500   |

An interface over a limit is refused, and the chat says why.

______________________________________________________________________

## Runnable Example

`docs/snippets/agent-interfaces/example.py` holds the chat with a scripted agent. `agent.py` is the same agent with Pydantic AI, and `form.py` is the form of both:

```bash
uv run --all-extras python docs/snippets/agent-interfaces/example.py
```

______________________________________________________________________

## Full Files

example.py

```python
"""Shows a form that the agent of a shop makes, and answers when it is sent."""

import json
import sys
from pathlib import Path

from ag_ui_kit import A2UI, ScriptedAgent, web
from ag_ui_kit.client.scripted import call_tool, say

sys.path.insert(0, str(Path(__file__).parent))
from form import FORM


def booked(run_input):
    """Read the pressed button from the user's last message."""
    _, _, text = run_input.messages[-1].content.partition("A2UI user action:\n")
    context = json.loads(text)["context"]
    return say(f"Thank you. We collect order 1042 on **{context['date']}**.")


agent = ScriptedAgent(
    [
        [say("Please fill in this form."), call_tool("return_form", result=FORM)],
        booked,
    ],
    repeat=True,
    delay=0.05,
)

interfaces = A2UI()

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        suggestions=["I want to return order 1042."],
        a2ui=interfaces,
    )
```

form.py

```python
"""The form with which a customer returns an order, and a chart, as A2UI."""

REASONS = [
    {"label": "It is damaged", "value": "damaged"},
    {"label": "It is the wrong size", "value": "size"},
    {"label": "I changed my mind", "value": "mind"},
]

COMPONENTS = [
    {
        "id": "root",
        "component": "Column",
        "children": ["title", "parts"],
    },
    {"id": "title", "component": "Text", "text": "Return order 1042", "variant": "h2"},
    {
        "id": "parts",
        "component": "Tabs",
        "tabs": [
            {"title": "Form", "child": "form"},
            {"title": "Refund", "child": "refund"},
        ],
    },
    {
        "id": "refund",
        "component": "BarChart",
        "title": "Days until the money is back",
        "unit": "days",
        "data": [
            {"way": "Voucher", "days": 2},
            {"way": "Card", "days": 3},
            {"way": "Bank transfer", "days": 5},
        ],
    },
    {
        "id": "form",
        "component": "Column",
        "children": ["reason", "date", "note", "send"],
    },
    {
        "id": "reason",
        "component": "ChoicePicker",
        "label": "Why do you return it?",
        "options": REASONS,
        "value": {"@path": "/reason"},
    },
    {
        "id": "date",
        "component": "DateTimeInput",
        "label": "Pick-up day",
        "enableDate": True,
        "value": {"@path": "/date"},
    },
    {
        "id": "note",
        "component": "TextField",
        "label": "What happened?",
        "value": {"@path": "/note"},
        "@checks": [
            {
                "condition": {
                    "@call": "required",
                    "args": {"value": {"@path": "/note"}},
                },
                "message": "Write a few words.",
            }
        ],
    },
    {
        "id": "send",
        "component": "Button",
        "variant": "primary",
        "child": "send-text",
        "action": {
            "event": {
                "name": "return_order",
                "context": {
                    "reason": {"@path": "/reason"},
                    "date": {"@path": "/date"},
                    "note": {"@path": "/note"},
                },
            }
        },
    },
    {"id": "send-text", "component": "Text", "text": "Send the return"},
]

surface = {"surfaceId": "return-1042"}
FORM = {
    "a2ui_operations": [
        {"version": "1.0", "createSurface": surface},
        {
            "version": "1.0",
            "updateComponents": {**surface, "components": COMPONENTS},
        },
        {
            "version": "1.0",
            "updateDataModel": {
                **surface,
                "value": {"reason": ["damaged"], "date": "2026-12-30", "note": ""},
            },
        },
    ]
}
```

agent.py

```python
"""A Pydantic AI agent that answers with a form, at http://127.0.0.1:8000."""

import sys
from pathlib import Path

import uvicorn
from pydantic_ai import Agent
from pydantic_ai.models.function import DeltaToolCall, FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).parent))
from form import FORM


async def answer(messages, info):
    """Call the tool once, in place of a real model."""
    if messages[-1].parts[-1].part_kind == "tool-return":
        yield "Please fill in the form."
    elif "A2UI user action" in str(messages[-1].parts[-1].content):
        yield "Thank you. Your return is booked."
    else:
        yield {0: DeltaToolCall(name="return_form", json_args="{}")}


agent = Agent(
    FunctionModel(stream_function=answer),
    instructions="You help customers. Show the return form when one asks for it.",
)


@agent.tool_plain
def return_form():
    """Show the form for the return of an order."""
    return FORM


async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
```
