# Widget Catalog

A `Catalog` is the list of [widgets](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md) that an agent may use in [A2UI](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-interfaces/index.md), by the names and the fields that they have in Python. Without a catalog, an agent uses the general components of A2UI, such as `TextField`. A catalog can also hold [Python functions](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/catalog-functions/index.md) for the cards of the agent.

______________________________________________________________________

## Offer Widgets to an Agent

Pass the catalog to `A2UI`. With `tool=True`, the agent gets the tool `render_a2ui`, whose description lists the widgets with their fields:

```python
catalog = Catalog(widgets=[Header, BarChart, Slider, Actions, Button])
interfaces = A2UI(tool=True, catalog=catalog)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Operations",
        suggestions=["How many packers do we need tomorrow?"],
        a2ui=interfaces,
    )
```

| Option of `Catalog` | Default                                 | What it does                                                                                                                                                                                                                                 |
| ------------------- | --------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `widgets`           | every widget                            | The classes that the agent may use. A box needs `Button` beside it. All of them take about 7,000 characters in each request, and a model chooses worse from a long list                                                                      |
| `functions`         | `()`                                    | Python functions that a card can call, see [Catalog Functions](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/catalog-functions/index.md)                                                                                |
| `id`                | the address of the catalog of ag-ui-kit | The `catalogId` with which an agent names the catalog. A catalog with functions or with a [`CustomWidget`](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/#custom-components) needs an `id` of its own |

A list without a widget, a box without `Button`, two entries of one name and a missing `id` raise a `ValueError`. A class that is no widget raises a `TypeError`.

______________________________________________________________________

## Components of a Card

The components are a flat list. The one with the id `root` is a `Card`, and `Card`, `Columns`, `Carousel`, `Tabs`, `Collapsible` and `Actions` name what they hold by its id:

```python
COMPONENTS = [
    {
        "id": "root",
        "component": "Card",
        "widgets": ["title", "waits", "packers", "plan"],
    },
    {"id": "title", "component": "Header", "text": "Packers for tomorrow"},
    {
        "id": "waits",
        "component": "BarChart",
        "title": "Wait with each number of packers",
        "unit": "min",
        "labels": ["2", "3", "4"],
        "series": [{"name": "Wait", "values": {"@path": "/waits"}}],
    },
    {
        "id": "packers",
        "component": "Slider",
        "label": "Packers",
        "min": 2,
        "max": 4,
        "value": 3,
    },
    {
        "id": "plan",
        "component": "Button",
        "label": "Plan the shift",
        "style": "primary",
    },
]
DATA = {"waits": [18, 9, 7]}
```

A field takes the same values as in Python. `{"@path": "/waits"}` reads one from the data.

**A component with a mistake is refused, and nothing is drawn.** The agent gets the place, the field and what it takes, so it can write the component again:

```text
'waits' (BarChart), field series.0.values.1: expected a number such as 3 or 2.5, not '9 min'
```

______________________________________________________________________

## Answer to the Agent

A click on a `Button` checks the boxes of the card. The agent then gets a message of the user, whose `context` holds the answer of every box by its id:

```python
def planned(run_input):
    """Read the answers of the card from the user's last message."""
    _, sent, text = run_input.messages[-1].content.partition("A2UI user action:\n")
    if not sent:
        return say("Press **Plan the shift** in the card.")
    context = json.loads(text)["context"]
    return say(f"I planned **{context['packers']} packers** for tomorrow.")
```

`"action": {"event": {"name": "plan", "context": {"day": "Tue"}}}` gives the event another name than the id of the button, and adds values to the answers.

______________________________________________________________________

## Agents That Write A2UI

An agent that writes A2UI itself needs no tool. It names the catalog as `catalogId` in `createSurface`, and the chat draws the widgets with `a2ui=A2UI()`:

```json
{
  "version": "1.0",
  "createSurface": {
    "surfaceId": "shift",
    "catalogId": "https://jaehyeon.me/ag-ui-kit/latest/a2ui/v1/catalog.json"
  }
}
```

The instructions of the agent need the list of the widgets. There are two forms:

| Form                                                 | Where it is                                                                                           |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Text for the instructions of a model                 | `Catalog().as_text()`                                                                                 |
| JSON Schema in the format of A2UI 1.0, for a toolkit | [`catalog.json`](https://jaehyeon.me/ag-ui-kit/latest/a2ui/v1/catalog.json), or `Catalog().as_json()` |

The JSON says for each component what may stand in it, as `allowedChildren`. The number in the address is the version of the catalog. It changes only when an agent that knows the earlier one would fail. A field that goes in a later version is marked as `deprecated` first.

______________________________________________________________________

## Limits

- The [limits of an interface](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-interfaces/#security-and-limits) hold here too.
- An `Image`, a `Gallery`, a `Video` or an `Audio` is a link until `A2UI(picture_hosts=["images.example.com"])` names its server.
- A card holds a container inside a container, and no third one.

______________________________________________________________________

## Runnable Example

`docs/snippets/widget-catalog/example.py` holds the chat with a scripted agent. The suggestion shows the card:

```bash
uv run --all-extras python docs/snippets/widget-catalog/example.py
```

______________________________________________________________________

## Full Files

example.py

```python
"""Shows a card that an agent writes with the widgets that the application offers."""

import json

from ag_ui_kit import (
    A2UI,
    Actions,
    BarChart,
    Button,
    Catalog,
    Header,
    ScriptedAgent,
    Slider,
    web,
)
from ag_ui_kit.client.scripted import call_frontend_tool, say

COMPONENTS = [
    {
        "id": "root",
        "component": "Card",
        "widgets": ["title", "waits", "packers", "plan"],
    },
    {"id": "title", "component": "Header", "text": "Packers for tomorrow"},
    {
        "id": "waits",
        "component": "BarChart",
        "title": "Wait with each number of packers",
        "unit": "min",
        "labels": ["2", "3", "4"],
        "series": [{"name": "Wait", "values": {"@path": "/waits"}}],
    },
    {
        "id": "packers",
        "component": "Slider",
        "label": "Packers",
        "min": 2,
        "max": 4,
        "value": 3,
    },
    {
        "id": "plan",
        "component": "Button",
        "label": "Plan the shift",
        "style": "primary",
    },
]
DATA = {"waits": [18, 9, 7]}


def planned(run_input):
    """Read the answers of the card from the user's last message."""
    _, sent, text = run_input.messages[-1].content.partition("A2UI user action:\n")
    if not sent:
        return say("Press **Plan the shift** in the card.")
    context = json.loads(text)["context"]
    return say(f"I planned **{context['packers']} packers** for tomorrow.")


# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent(
    [
        call_frontend_tool(
            "render_a2ui",
            {"surfaceId": "shift", "components": COMPONENTS, "data": DATA},
        ),
        say("With 3 packers, an order waits half as long as with 2."),
        planned,
    ],
    repeat=True,
    delay=0.05,
)

catalog = Catalog(widgets=[Header, BarChart, Slider, Actions, Button])
interfaces = A2UI(tool=True, catalog=catalog)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Operations",
        suggestions=["How many packers do we need tomorrow?"],
        a2ui=interfaces,
    )
```

refusal.txt

```text
'waits' (BarChart), field series.0.values.1: expected a number such as 3 or 2.5, not '9 min'
```

create.json

```json
{
  "version": "1.0",
  "createSurface": {
    "surfaceId": "shift",
    "catalogId": "https://jaehyeon.me/ag-ui-kit/latest/a2ui/v1/catalog.json"
  }
}
```
