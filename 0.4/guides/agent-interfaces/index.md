# Interfaces Made by the Agent

This guide shows a form that the agent makes while it talks with a customer. [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/cards-and-widgets/index.md) is for the cards that your application makes.

## Let the Agent Draw

An agent describes an interface with [A2UI](https://a2ui.org/), a format in JSON. The chat draws nothing of it until you pass `A2UI`:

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

`terminal.run` takes `a2ui` as well.

The chat uses its own [widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md): the tabs, the boxes and the chart above are the same ones that a card of your application has. So the form has the colours of your [`Theme`](https://jaehyeon.me/ag-ui-kit/latest/guides/your-own-style/index.md). In the terminal, the user writes a date as `2026-12-30` and a time as `14:30`. A text that is no date turns red, and the button sends no date.

## Where an Interface Comes From

The chat draws the interface of any of these agents:

| The agent                                                 | What it needs                                             |
| --------------------------------------------------------- | --------------------------------------------------------- |
| returns A2UI from a tool, under the key `a2ui_operations` | nothing more                                              |
| uses the A2UI middleware or toolkit of AG-UI              | nothing more                                              |
| knows nothing of A2UI                                     | `A2UI(tool=True)`, which offers it the tool `render_a2ui` |

The first one gives you the most control, because your code writes the form and the model only chooses when to show it:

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

With `tool=True`, the model writes the whole interface. [Widget Catalog](https://jaehyeon.me/ag-ui-kit/latest/guides/widget-catalog/index.md) offers it the widgets of ag-ui-kit by their own names. The description of the tool is part of each request, and a small model makes mistakes in it. The chat returns a mistake to the agent, which can then try again.

## Describe a Form

`FORM` holds a flat list of components. The one with the id `root` stands at the top, and the others are named by their ids. `Tabs` holds the form and a chart, and `{"@path": "/note"}` connects an input to the data:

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

The chat reads A2UI 1.0 and 0.9, which writes `path`, `call` and `checks` without the sign `@`. It draws every component of the [basic catalog](https://a2ui.org/specification/v1.0-a2ui/). Some look different from a page made for A2UI:

| Component                                                                                   | What the chat shows                                                                                                                                   |
| ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Tabs`                                                                                      | [`Tabs`](https://jaehyeon.me/ag-ui-kit/latest/widgets/layout/tabs/index.md)                                                                           |
| `Modal`                                                                                     | a [`Collapsible`](https://jaehyeon.me/ag-ui-kit/latest/widgets/layout/collapsible/index.md) with the words of its button                              |
| `Row`                                                                                       | one line, a row of buttons and boxes, or [`Columns`](https://jaehyeon.me/ag-ui-kit/latest/widgets/layout/columns/index.md) where the parts are longer |
| `TextField`                                                                                 | an `Input`, a `NumberInput` or a `PasswordInput`, by its `variant`                                                                                    |
| `DateTimeInput`                                                                             | a `DateInput` or a `TimeInput`                                                                                                                        |
| `CheckBox`                                                                                  | a `Checkbox`                                                                                                                                          |
| `ChoicePicker`                                                                              | a `Select`, with a search when it is `filterable`                                                                                                     |
| `Slider`                                                                                    | a `Slider`                                                                                                                                            |
| `Video`, `AudioPlayer`                                                                      | a `Video` or an `Audio` from a server in `picture_hosts`, and a link otherwise                                                                        |
| `Icon`                                                                                      | the words for a screen reader, if it has any                                                                                                          |
| `Table` and the charts of another catalog, such as `BarChart`, `DonutChart` or `GaugeChart` | the [widget](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md) for it, from its `rows`, `data` or `value`                                        |
| any other component                                                                         | its title, its values and its button                                                                                                                  |

A card holds a container inside a container. What lies deeper is drawn below its title.

## What the Agent Gets

A pressed button sends the values that its `context` names. The chat first runs the `@checks` of those inputs, and shows the message of a check that fails. The agent gets a message of the user with the name of the button and the values:

```python
def booked(run_input):
    """Read the pressed button from the user's last message."""
    _, _, text = run_input.messages[-1].content.partition("A2UI user action:\n")
    context = json.loads(text)["context"]
    return say(f"Thank you. We collect order 1042 on **{context['date']}**.")
```

A number is sent as a number, and an empty number, date or time as `null`. The values come from the user, so check them again in the agent before you act on them. The names of these buttons never reach the `actions` of your application.

## What an Interface May Do

The text of an interface can come from a document or a web page that the model read. The chat treats it as untrusted:

- **No code:** every text is shown as text, and a link opens only `http` and `https` addresses.
- **Pictures, videos and sounds:** one from a server is a link, because its address can carry data out of the chat. `A2UI(picture_hosts=["images.example.com"])` loads those of a server that you trust.
- **Size:** an interface with more than 1,000 components, 50 levels or 1 MB is refused, and the chat says why.
- **Passwords:** a password that the user types goes to the agent with the button, as every value does. Ask for none that matters outside your application. The saved [conversation](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md) and the [inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/inspector/index.md) hold the message without it, and its box is empty after the click. If the agent repeats it in a text of its own, that text is kept.

## Runnable Example

[`example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/agent-interfaces/example.py) in `docs/snippets/agent-interfaces` holds the chat with a scripted agent. [`agent.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/agent-interfaces/agent.py) is the same agent with Pydantic AI, and `form.py` is the form of both:

```bash
uv run --all-extras python docs/snippets/agent-interfaces/example.py
```
