# Widget Catalog

An agent that draws with [A2UI](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/index.md) uses general components, such as a text field. With a `Catalog`, it uses the [widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md) of ag-ui-kit by their own names and fields. This guide shows an agent that asks how many packers a shop needs, with a chart and a slider.

## Offer the Widgets

`Catalog` takes the classes that the agent may use. With `tool=True`, the agent gets the tool `render_a2ui`, whose description lists them with their fields:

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

Offer only what the agent needs, because a model chooses worse from a long list. `Catalog()` offers every widget, and its description has about 7,000 characters in each request. Offer `Button` with every widget that the user fills in. A widget of your own, a `CustomWidget`, can be in a catalog that has an `id` of its own.

## What the Agent Writes

The components are a flat list. The one with the id `root` is a `Card`, and `Card`, `Columns`, `Tabs`, `Collapsible` and `Actions` name what they hold by its id:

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

A component with a mistake is refused, and nothing is drawn. The agent gets the place, the field and what it takes, so it can write the component again:

```text
'waits' (BarChart), field series.0.values.1: expected a number such as 3 or 2.5, not '9 min'
```

## What the Agent Gets

A click on a `Button` checks the boxes of the card, as in any card. The agent then gets a message of the user, whose `context` holds the answer of every box by its id:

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

## Use the Catalog in Another Agent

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

Its instructions need the list of the widgets. There are two forms:

| Form                                                 | Where it is                                                                                           |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Text for the instructions of a model                 | `Catalog().as_text()`                                                                                 |
| JSON Schema in the format of A2UI 1.0, for a toolkit | [`catalog.json`](https://jaehyeon.me/ag-ui-kit/latest/a2ui/v1/catalog.json), or `Catalog().as_json()` |

The JSON says for each component what may stand in it, as `allowedChildren`. The number in the address is the version of the catalog. It changes only when an agent that knows the earlier one would fail. A field that goes in a later version is marked as `deprecated` first.

## Safety and Size

The [rules for interfaces](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/#what-an-interface-may-do) hold here too. An `Image`, a `Gallery`, a `Video` or an `Audio` is a link until `A2UI(picture_hosts=["images.example.com"])` names its server. A card holds a container inside a container, and no third one.

## Runnable Example

[`docs/snippets/widget-catalog/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/widget-catalog/example.py) holds the chat with a scripted agent. Press the suggestion to see the card:

```bash
uv run --all-extras python docs/snippets/widget-catalog/example.py
```
