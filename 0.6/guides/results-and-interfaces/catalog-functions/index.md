# Catalog Functions

A `CatalogFunction` is a Python function of the application that a card of the agent can call. The agent names the function and its arguments in [A2UI](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-interfaces/index.md) 1.0, and never sends code. A value of the card shows what the function returns, a check asks it whether an answer is right, and a button runs it. The other way round, a card can call a function of the agent. This guide builds on [Widget Catalog](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/widget-catalog/index.md).

______________________________________________________________________

## Register Functions

The decorator `catalog_function` makes a `CatalogFunction`, and `Catalog` takes a list of them as `functions`. A plain function in the list has the defaults of the table below. A catalog with functions needs an `id` of its own, which is an address that the application picks:

```python
@catalog_function(called_by="both")
def stock(article: str) -> int:
    """Return how many pieces of an article are in the warehouse."""
    return SHELVES[article]


@catalog_function
def fits(count: int) -> bool:
    """Tell whether the shelf has space for this many pieces."""
    return count <= 40


@catalog_function(needs_click=True)
def reorder(article: str, count: int) -> str:
    """Order more pieces of an article."""
    SHELVES[article] += count
    return f"Ordered {count} pieces. The new stock is {SHELVES[article]}."


catalog = Catalog(
    widgets=[Header, Metrics, NumberInput, Button],
    functions=[stock, fits, reorder],
    id=SHOP,
)
```

Pass the catalog as `A2UI(catalog=catalog)`. With `tool=True`, the description of the tool `render_a2ui` lists the functions for the model:

```python
options = {
    "title": "Shop Operations",
    "a2ui": A2UI(tool=True, catalog=catalog),
    "suggestions": ["Show the scarves.", "How many cups are there?"],
}
```

| Option of `catalog_function` | Default                     | What it does                                                                                                                                                                                       |
| ---------------------------- | --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`                       | name of the Python function | The name that the agent uses                                                                                                                                                                       |
| `description`                | docstring                   | What the agent reads about the function                                                                                                                                                            |
| `called_by`                  | `"card"`                    | Who may call it: `"card"`, `"agent"` or `"both"`                                                                                                                                                   |
| `needs_click`                | `False`                     | Whether only a button may run it. A function that changes something needs it, because a value runs again with each drawing of the card. It cannot be combined with `called_by="agent"` or `"both"` |

- **Type hints:** each parameter needs one. The arguments of the agent are checked against them before the function runs.
- **Result:** the function returns a value that Pydantic can write as JSON.
- **`async`:** an async function works for a button and for the agent, not for a value or a check.
- **Direct call:** the decorated function can still be called from Python as before.
- **Errors:** a name that A2UI itself uses, such as `required`, two functions of one name, and a catalog without its own `id` raise a `ValueError`.

______________________________________________________________________

## Call a Function from a Card

`{"@call": name, "args": {...}}` stands in place of a value, in the `condition` of a check, or in the `functionCall` of a button. An argument can be a `@path` or another call:

```python
COMPONENTS = [
    {
        "id": "root",
        "component": "Card",
        "widgets": ["title", "stock", "count", "order"],
    },
    {"id": "title", "component": "Header", "text": "Wool scarf"},
    {
        "id": "stock",
        "component": "Metrics",
        "items": [
            {
                "label": "In the warehouse",
                "value": {"@call": "stock", "args": {"article": "scarf"}},
            }
        ],
    },
    {
        "id": "count",
        "component": "NumberInput",
        "label": "Pieces to order",
        "value": {"@path": "/count"},
        "@checks": [
            {
                "condition": {
                    "@call": "fits",
                    "args": {"count": {"@path": "/count"}},
                },
                "message": "The shelf has space for 40 pieces.",
            }
        ],
    },
    {
        "id": "order",
        "component": "Button",
        "label": "Order",
        "style": "primary",
        "action": {
            "functionCall": {
                "@call": "reorder",
                "args": {"article": "scarf", "count": {"@path": "/count"}},
            }
        },
    },
]
```

| Place                  | What the result does                                                                                                                        |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| a value                | stands in the card, and is worked out again when the card is drawn again                                                                    |
| `@checks`              | `True` lets the answer through. `{"valid": False, "message": "..."}` does not, and its message stands below the box when the check has none |
| `action` of a `Button` | a text stands below the button. The agent hears nothing of the click                                                                        |

______________________________________________________________________

## Call a Function from the Agent

An agent calls a function with `called_by="agent"` or `"both"` through the A2UI message `callRendererFunction`. It stands in `a2ui_operations`, in the result of a tool or in an activity:

```python
CALL = {
    "version": "1.0",
    "callRendererFunction": {
        "functionCallId": "cups",
        "callFunction": {
            "@call": "stock",
            "catalogId": SHOP,
            "args": {"article": "cup"},
        },
    },
}


def count_cups(run_input):
    """Read what the function returned from the last message."""
    _, _, text = run_input.messages[-1].content.partition("A2UI messages:\n")
    result = json.loads(text)["messages"][0]["rendererFunctionResponse"]
    return say(f"There are **{result['value']} cups** in the warehouse.")
```

The chat runs the function and starts the next run with the result. The result is a message of the user that the chat does not show. It starts with the line `A2UI messages:`, and JSON with the key `messages` follows. A failed call has an `error` with `code` and `message` in place of `value`. The `functionCallId` has to be new for each call, because a call that comes again with the same id does not run again.

______________________________________________________________________

## Call a Function of the Agent

A name that the catalog does not have belongs to the agent. A `Button` of A2UI 1.0 can call it always, a value and a check only with `agent_values=True`:

```python
options = {
    "title": "Shop Assistant",
    "a2ui": A2UI(agent_values=True),
    "suggestions": ["Show the scarf."],
}
```

The value "price" and the button of this card call the agent:

```python
COMPONENTS = [
    {"id": "root", "component": "Column", "children": ["title", "price", "reserve"]},
    {"id": "title", "component": "Text", "variant": "h2", "text": "Wool scarf"},
    {"id": "price", "component": "Text", "text": call("price")},
    {
        "id": "reserve",
        "component": "Button",
        "label": "Reserve one",
        "action": {"functionCall": call("reserve")},
    },
]
```

The agent gets the calls in a message that starts with `A2UI messages:`, and answers each with `agentFunctionResponse`:

```python
def answer_calls(text):
    """Run each function that the card has called, and return the changes for the chat."""
    changes = []
    for message in json.loads(text)["messages"]:
        call = message["callAgentFunction"]
        function = call["callFunction"]
        article = function["args"]["article"]
        if function["@call"] == "price":
            value = PRICES[article]
        else:
            value = f"One {article} is reserved until Friday."
        response = {"functionCallId": call["functionCallId"], "value": value}
        changes.append({"version": "1.0", "agentFunctionResponse": response})
    return {"a2ui_operations": changes}
```

- **While the agent works:** the button is locked, and the card shows a value once its answer has come.
- **Runs:** each call of a value, a check or a button starts a run, which costs tokens. Equal calls of a value are asked once, and the answer is saved with the conversation. This is why `agent_values` is off by default.
- **No answer:** the words "The agent did not answer." stand below the button. A value stays empty.
- **`catalogId`:** the call or the `createSurface` has to name a catalog. Without one, the button is not drawn.

______________________________________________________________________

## Errors and Limits

| Case                                                             | What happens                                                                |
| ---------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Wrong arguments, or an error in the function of a value          | the value is empty, and the rest of the card stays                          |
| The same in the function of a check                              | the answer is not let through                                               |
| A name that neither side knows                                   | a widget of the catalog is refused with the reason, and a check is left out |
| The function of a button fails                                   | the words "Reorder failed." stand below the button                          |
| The agent calls a function that is unknown or only for a card    | the function does not run, and the agent gets an `error`                    |
| The agent goes on to call functions after 5 runs in a row        | the chat stops, and a notice says so                                        |
| More than 20 calls are open at once                              | the other calls get an error                                                |
| The answer of the agent to a button has more than 500 characters | the rest is not shown                                                       |

An error in a Python function goes to the logger `ag_ui_kit.client` and to `on_error`. The agent gets the type of the error and not its text, because the text can repeat what the user typed. The agent hears of a failed value with the next message of the user, and with the tool `render_a2ui` at once.

The arguments come from the agent, which may have read them in an untrusted document. A function has to check what it may do for the user, as any function that a request reaches.

______________________________________________________________________

## Runnable Example

`docs/snippets/catalog-functions/example.py` holds the functions of the application, and `agent_function.py` those of the agent. Both take the channel to open:

```bash
uv run --all-extras python docs/snippets/catalog-functions/example.py web
uv run --all-extras python docs/snippets/catalog-functions/agent_function.py terminal
```

______________________________________________________________________

## Full Files

example.py

```python
"""A card of the agent that calls Python functions. Run it with `web` or `terminal`."""

import json
import sys

from ag_ui_kit import (
    A2UI,
    Button,
    Catalog,
    Header,
    Metrics,
    NumberInput,
    ScriptedAgent,
    catalog_function,
)
from ag_ui_kit.client.scripted import call_frontend_tool, call_tool, say

SHOP = "https://shop.example.com/a2ui/v1"
SHELVES = {"scarf": 4, "cup": 31}


@catalog_function(called_by="both")
def stock(article: str) -> int:
    """Return how many pieces of an article are in the warehouse."""
    return SHELVES[article]


@catalog_function
def fits(count: int) -> bool:
    """Tell whether the shelf has space for this many pieces."""
    return count <= 40


@catalog_function(needs_click=True)
def reorder(article: str, count: int) -> str:
    """Order more pieces of an article."""
    SHELVES[article] += count
    return f"Ordered {count} pieces. The new stock is {SHELVES[article]}."


catalog = Catalog(
    widgets=[Header, Metrics, NumberInput, Button],
    functions=[stock, fits, reorder],
    id=SHOP,
)

COMPONENTS = [
    {
        "id": "root",
        "component": "Card",
        "widgets": ["title", "stock", "count", "order"],
    },
    {"id": "title", "component": "Header", "text": "Wool scarf"},
    {
        "id": "stock",
        "component": "Metrics",
        "items": [
            {
                "label": "In the warehouse",
                "value": {"@call": "stock", "args": {"article": "scarf"}},
            }
        ],
    },
    {
        "id": "count",
        "component": "NumberInput",
        "label": "Pieces to order",
        "value": {"@path": "/count"},
        "@checks": [
            {
                "condition": {
                    "@call": "fits",
                    "args": {"count": {"@path": "/count"}},
                },
                "message": "The shelf has space for 40 pieces.",
            }
        ],
    },
    {
        "id": "order",
        "component": "Button",
        "label": "Order",
        "style": "primary",
        "action": {
            "functionCall": {
                "@call": "reorder",
                "args": {"article": "scarf", "count": {"@path": "/count"}},
            }
        },
    },
]

CALL = {
    "version": "1.0",
    "callRendererFunction": {
        "functionCallId": "cups",
        "callFunction": {
            "@call": "stock",
            "catalogId": SHOP,
            "args": {"article": "cup"},
        },
    },
}


def count_cups(run_input):
    """Read what the function returned from the last message."""
    _, _, text = run_input.messages[-1].content.partition("A2UI messages:\n")
    result = json.loads(text)["messages"][0]["rendererFunctionResponse"]
    return say(f"There are **{result['value']} cups** in the warehouse.")


def answer(run_input):
    """Show the card, or call the function `stock`, in place of a model."""
    if "cups" in run_input.messages[-1].content:
        return call_tool("look_up", {}, result={"a2ui_operations": [CALL]})
    arguments = {"surfaceId": "scarf", "components": COMPONENTS, "data": {"count": 30}}
    return call_frontend_tool("render_a2ui", arguments)


def after_answer(run_input):
    """Go on after the card was shown, or after the function has returned."""
    if "A2UI messages" in str(run_input.messages[-1].content):
        return count_cups(run_input)
    return say("Only a few scarves are left.")


# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent([answer, after_answer], repeat=True)

options = {
    "title": "Shop Operations",
    "a2ui": A2UI(tool=True, catalog=catalog),
    "suggestions": ["Show the scarves.", "How many cups are there?"],
}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
```

agent_function.py

```python
"""A card that calls functions of the agent. Run it with `web` or `terminal`."""

import json
import sys

from ag_ui_kit import A2UI, ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, say

SHOP = "https://shop.example.com/a2ui/v1"
PRICES = {"scarf": "$48"}


def call(name):
    """Return the call of a function of the agent."""
    return {"@call": name, "args": {"article": "scarf"}}


COMPONENTS = [
    {"id": "root", "component": "Column", "children": ["title", "price", "reserve"]},
    {"id": "title", "component": "Text", "variant": "h2", "text": "Wool scarf"},
    {"id": "price", "component": "Text", "text": call("price")},
    {
        "id": "reserve",
        "component": "Button",
        "label": "Reserve one",
        "action": {"functionCall": call("reserve")},
    },
]
surface = {"surfaceId": "scarf"}
CARD = [
    {"version": "1.0", "createSurface": {**surface, "catalogId": SHOP}},
    {"version": "1.0", "updateComponents": {**surface, "components": COMPONENTS}},
]


def answer_calls(text):
    """Run each function that the card has called, and return the changes for the chat."""
    changes = []
    for message in json.loads(text)["messages"]:
        call = message["callAgentFunction"]
        function = call["callFunction"]
        article = function["args"]["article"]
        if function["@call"] == "price":
            value = PRICES[article]
        else:
            value = f"One {article} is reserved until Friday."
        response = {"functionCallId": call["functionCallId"], "value": value}
        changes.append({"version": "1.0", "agentFunctionResponse": response})
    return {"a2ui_operations": changes}


def run(run_input):
    """Show the card, or answer its calls, in place of a model."""
    _, is_call, text = run_input.messages[-1].content.partition("A2UI messages:\n")
    if is_call:
        return call_tool("answer_card", {}, result=answer_calls(text))
    card = call_tool("show_article", {}, result={"a2ui_operations": CARD})
    return [card, say("This is the scarf.")]


# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent([run], repeat=True)

options = {
    "title": "Shop Assistant",
    "a2ui": A2UI(agent_values=True),
    "suggestions": ["Show the scarf."],
}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agent, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
```
