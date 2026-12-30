# Cards and Widgets

A **card** is a list of [widgets](../../components/widgets/index.md), such as a table, a chart or a form, which the chat draws in the conversation. A **card function** is a Python function that takes data of the agent and returns a `Card`. A `ComponentRegistry` holds the card functions, and the web and the terminal draw the same cards. This guide builds on [First Chat](../../get-started/first-chat.md).

---

## Register a Card Function

Each decorator of `ComponentRegistry` registers a function for one kind of data:

| Decorator | The function takes | The card stands |
|---|---|---|
| `@cards.tool("list_orders")` | the result of the tool, parsed from JSON. A second parameter gets the arguments of the call | below the line of the tool call |
| `@cards.state("/orders")` | the part of the [shared state](../agents/shared-state.md) at a JSON pointer. An empty pointer is the whole state | at the end of the conversation when the part first has a value, and then changes in place |
| `@cards.activity("start_services")` | the content of an AG-UI activity of this type | where the activity arrived, and changes with the activity |
| `@cards.approval("cancel_order")` | the arguments of a call that waits for an [approval](../agents/approvals.md) | above the buttons of the question |

- **Result:** the function returns a `Card`, or `None` for no card.
- **Without a function:** a tool call is one line that opens to its arguments and its result as JSON. An activity shows its content as fields, and state is not shown. The records that Pydantic AI keeps for itself, whose types begin with `pydantic_ai_`, are not shown either.
- **Two functions for one name:** the second registration raises a `ValueError`.
- **An error in the function:** the chat shows a notice with the reason in place of the card, writes the traceback to the logger `ag_ui_kit.client` and calls [`on_error`](../chat-features/web-channel.md#answers-and-texts). The run goes on.

---

## Draw the Result of a Tool

The scripted agent of the example calls `list_orders`, which returns three orders:

```python title="docs/snippets/cards-and-widgets/example.py:script"
ORDERS = [
    {"id": 1041, "customer": "Oskar Lind", "days_late": 3},
    {"id": 1042, "customer": "Ana Souza", "days_late": 5},
    {"id": 1044, "customer": "Lena Fischer", "days_late": 2},
]

# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent(
    [
        [
            call_tool("list_orders", {"status": "late"}, result=ORDERS),
            say("3 are late."),
        ],
        say("Order 1042 has waited longest: 5 days."),
    ],
    repeat=True,
)
```

The card function draws them as a table and a chart in two tabs, with a button below:

```python title="docs/snippets/cards-and-widgets/example.py:card" hl_lines="4 8 9"
cards = ComponentRegistry()


@cards.tool("list_orders")
def orders(result):
    """Draw the orders that the tool returned."""
    columns = {"id": "Order", "customer": "Customer", "days_late": "Days late"}
    table = Table.from_records(result, columns=columns)
    chart = BarChart.from_records(
        result, labels="customer", series={"days_late": "Days late"}, unit="days"
    )
    return Card(
        widgets=[
            Header(text="Late orders"),
            Tabs(
                tabs=[
                    Tab(label="Table", widgets=[table]),
                    Tab(label="Chart", widgets=[chart]),
                ]
            ),
            Button(
                id="longest",
                label="Which has waited longest?",
                value="Which of these orders has waited longest?",
            ),
        ]
    )
```

- `Table.from_records` turns a list of mappings into a table. `columns` picks the keys and names the columns. An empty list needs `columns`.
- `BarChart.from_records` draws the same list as bars. `labels` is the key that names the points, and `series` picks the keys with numbers. `LineChart` and `RadarChart` have the same method. A missing number is a gap, and a value that is no number raises a `ValueError`.
- [`Tabs`](../../components/widgets/layout/tabs.md), [`Columns`](../../components/widgets/layout/columns.md), [`Carousel`](../../components/widgets/layout/carousel.md) and [`Collapsible`](../../components/widgets/layout/collapsible.md) hold widgets. One of them can hold another, and that one holds no third.

The numbers come from the result of the tool, so the model cannot change them.

Pass the registry to the chat as `cards`:

=== "Web"

    ```python title="docs/snippets/cards-and-widgets/example.py:web"
    from ag_ui_kit import web

    web.run(agent, **options)
    ```

=== "Terminal"

    ```python title="docs/snippets/cards-and-widgets/example.py:terminal"
    from ag_ui_kit import terminal

    terminal.run(agent, **options)
    ```

The question "Which orders are late?" shows the card:

```text
┃ Which orders are late?

✓ List orders

    Late orders

     Table  Chart
    ╸━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    Order   Customer       Days late
    ────────────────────────────────
    1041    Oskar Lind             3
    1042    Ana Souza              5
    1044    Lena Fischer           2

      Which has waited longest?

  3 are late.
```

The tab "Chart" shows the same orders as bars:

```text
┃ Which orders are late?

✓ List orders

    Late orders

     Table  Chart
    ━━━━━━━╸━━━━━╺━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    Oskar Lind   ████████████████████████████                   3 days
    Ana Souza    ██████████████████████████████████████████████ 5 days
    Lena Fischer ██████████████████                             2 days

      Which has waited longest?

  3 are late.
```

---

<a id="what-a-button-does"></a>

## Button Clicks

A click on a [`Button`](../../components/widgets/forms/button.md) sends its `value` as the next message of the user, or its `label` without a value:

=== "Web"

    ![The result of the tool becomes a card with a table, a tab opens a chart of the same orders, and a click on a button asks the agent which order has waited longest](../../assets/moving/tool-card-web.gif)

=== "Terminal"

    ![In a terminal, the result of the tool becomes a card with a table, a tab opens a chart of the same orders, and Enter on a button asks the agent which order has waited longest](../../assets/moving/tool-card-terminal.gif)

With `actions`, a click calls a Python function instead. `actions` maps the `id` of a button to a function, sync or async, which takes the `Interaction` and the `ChatSession`:

| Field of `Interaction` | What it holds |
|---|---|
| `widget_id` | the `id` of the button |
| `value` | the `value` of the button |
| `values` | the answers of all boxes of the card, by their ids |
| `item_id` | the `id` of the entry of the chat that holds the card |

The function sends a message with `session.send(text)`, or changes the state with `session.set_state(value)`. Without either, the agent does not hear of the click.

---

## Forms

A card with [boxes](../../components/widgets/forms/index.md) is a form. The button "Save" of this card calls `save_note`, and "Cancel" sends its value as a message:

```python title="docs/snippets/cards-and-widgets/action.py:action" hl_lines="15 16 36"
NOTES = {}


@cards.tool("get_order")
def order(result):
    """Draw a form for a note. Save checks the boxes, and Cancel does not."""
    reasons = ["The customer called", "The address is wrong"]
    reason = Select(
        id="reason",
        label="Reason",
        options=[Option(label=text, value=text) for text in reasons],
        look="list",
        required=True,
    )
    save = Button(id="save-note", label="Save", style="primary", value=result["id"])
    cancel = Button(id="cancel", label="Cancel", value="No note.", checks=False)
    return Card(
        widgets=[
            Header(text=f"Note on order {result['id']}"),
            reason,
            Input(id="note", label="Note", required=True),
            DateInput(
                id="day", label="Call back on", help="Leave it empty for no call"
            ),
            Actions(items=[save, cancel]),
        ]
    )


async def save_note(interaction, session):
    """Keep the answers, then tell the agent about them."""
    NOTES[interaction.value] = interaction.values
    await session.send(f"I saved a note on order {interaction.value}.")


actions = {"save-note": save_note}
```

=== "Web"

    ![The user picks a reason in a form, types a note and presses Save, and the agent answers](../../assets/moving/card-form-web.gif)

=== "Terminal"

    ![In a terminal, the user picks a reason in a form, types a note and presses Save, and the agent answers](../../assets/moving/card-form-terminal.gif)

- **Checks:** a button first checks `required`, `min` and `max` of every box of the card, also in a closed tab. A box with a wrong answer shows the reason, and the click does nothing else. A button with `checks=False` skips the check.
- **Types:** the answer of a `NumberInput` is a number. An empty number, date or time is `None`.
- **Without a button:** a `Select`, a `Checkbox`, a `Rating` and a `Slider` send their answer at once. A box to type in needs a button.

---

## Failed Tool Calls

A failed call has the word "failed" on its line. On the web, the line opens to the reason, and the terminal shows the reason below it. The card function is not called.

=== "Web"

    ![A failed call of list_orders with the reason of the agent, and the answer below it](../../assets/chat/failed_call-light.png#only-light){ width="740" loading=lazy }
    ![A failed call of list_orders with the reason of the agent, and the answer below it](../../assets/chat/failed_call-dark.png#only-dark){ width="740" loading=lazy }

=== "Terminal"

    ![In a terminal, a failed call of list_orders with the reason of the agent, and the answer below it](../../assets/chat/failed_call-terminal.png){ width="740" loading=lazy }

The chat reads a failure only from a mark of the agent, never from the words of a result:

- `error` on the event `TOOL_CALL_RESULT`, from the draft of AG-UI 1.1. The call fails as soon as the event arrives. An empty text counts as an error too.
- `error` on a tool message in `MESSAGES_SNAPSHOT`, which AG-UI 1.0 has. The call can already look done, and then becomes failed.
- the marks of Pydantic AI and CrewAI, which send them in an event behind the result.

[Connect an Agent](../agents/connect-an-agent.md#tokens-failed-tools-and-forwarded-values) lists what each framework marks. A call that the user denied stays "denied". In a test, `call_tool("list_orders", result="", error="The order service does not answer.")` of a [`ScriptedAgent`](../debug-and-test/test-an-interface.md) sends the first mark.

---

<a id="add-a-widget-of-your-own"></a>

## Custom Components

A `CustomWidget` is a widget that the application defines. Its class names the fields, and its `type` has a point in the name, such as `shop.shelves`. A second `ComponentRegistry` holds the function that draws it:

```python title="docs/snippets/cards-and-widgets/own_widget.py:widget" hl_lines="1 4 17 20"
class Shelves(CustomWidget):
    """The shelves of a warehouse, and which of them are full."""

    type: Literal["shop.shelves"] = "shop.shelves"
    full: dict[str, bool]


cards = ComponentRegistry()
components = ComponentRegistry()


@cards.tool("find_space")
def space(result):
    """Draw the shelves that the tool returned."""
    free = [name for name, is_full in result.items() if not is_full]
    text = f"Free: {', '.join(free)}"
    return Card(widgets=[Header(text="Shelves"), Shelves(full=result, text=text)])


@components.widget(Shelves)
def shelves(widget):
    """Draw one box for each shelf in the browser."""
    with ui.row():
        for name, is_full in widget.full.items():
            ui.badge(f"{name} {'full' if is_full else 'free'}", outline=not is_full)
```

Pass the registry with the card functions as `cards`, and the one with the drawing functions as `components`. The card is checked, saved and sent as any other card.

| Channel | The function under `@components.widget` |
|---|---|
| Web | draws NiceGUI elements and returns nothing |
| Terminal | returns a Textual widget |
| A channel without a function | shows the `text` of the widget |

`components` also takes functions under `tool`, `state`, `activity` and `approval`, which draw with the toolkit [in place of a card](../chat-features/web-channel.md#draw-a-component).

---

## Check a Card

`ag-ui-kit widgets` lists the widgets, and `ag-ui-kit widgets table` shows one as JSON and as Python code. `ag-ui-kit validate` checks a card in a JSON file. The row of this card has one value for two columns:

```json title="docs/snippets/cards-and-widgets/card.json"
{
  "widgets": [
    {"type": "header", "text": "Late orders"},
    {"type": "table", "columns": ["Order", "Customer"], "rows": [[1042]]}
  ]
}
```

```bash
ag-ui-kit validate docs/snippets/cards-and-widgets/card.json
```

```text
docs/snippets/cards-and-widgets/card.json: widgets.1: row 0 has 1 values for 2 columns, given {"type": "table", "columns": ["Order", "Customer"], "rows": [[1042]]}
```

The command ends with exit code 1 when it finds a mistake. In Python, a wrong card raises a `ValidationError` of Pydantic when it is made.

---

## Runnable Example

`docs/snippets/cards-and-widgets/example.py` holds the table and the chart, and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/cards-and-widgets/example.py web
uv run --all-extras python docs/snippets/cards-and-widgets/example.py terminal
```

`action.py` in the same folder holds the form, and `own_widget.py` the custom component.

---

## Full Files

??? example "example.py"

    ```python title="docs/snippets/cards-and-widgets/example.py"
    """Draws the result of a tool as a table and a chart, with a button. Run it with `web` or `terminal`."""

    import sys

    from ag_ui_kit import (
        BarChart,
        Button,
        Card,
        ComponentRegistry,
        Header,
        ScriptedAgent,
        Tab,
        Table,
        Tabs,
    )
    from ag_ui_kit.client.scripted import call_tool, say

    ORDERS = [
        {"id": 1041, "customer": "Oskar Lind", "days_late": 3},
        {"id": 1042, "customer": "Ana Souza", "days_late": 5},
        {"id": 1044, "customer": "Lena Fischer", "days_late": 2},
    ]

    # Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
    agent = ScriptedAgent(
        [
            [
                call_tool("list_orders", {"status": "late"}, result=ORDERS),
                say("3 are late."),
            ],
            say("Order 1042 has waited longest: 5 days."),
        ],
        repeat=True,
    )

    cards = ComponentRegistry()


    @cards.tool("list_orders")
    def orders(result):
        """Draw the orders that the tool returned."""
        columns = {"id": "Order", "customer": "Customer", "days_late": "Days late"}
        table = Table.from_records(result, columns=columns)
        chart = BarChart.from_records(
            result, labels="customer", series={"days_late": "Days late"}, unit="days"
        )
        return Card(
            widgets=[
                Header(text="Late orders"),
                Tabs(
                    tabs=[
                        Tab(label="Table", widgets=[table]),
                        Tab(label="Chart", widgets=[chart]),
                    ]
                ),
                Button(
                    id="longest",
                    label="Which has waited longest?",
                    value="Which of these orders has waited longest?",
                ),
            ]
        )


    options = {
        "title": "Shop Assistant",
        "cards": cards,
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

??? example "action.py"

    ```python title="docs/snippets/cards-and-widgets/action.py"
    """A form whose button calls a function of the application."""

    from ag_ui_kit import (
        Actions,
        Button,
        Card,
        ComponentRegistry,
        DateInput,
        Header,
        Input,
        Option,
        ScriptedAgent,
        Select,
    )
    from ag_ui_kit.client.scripted import call_tool, say

    agent = ScriptedAgent(
        [
            [call_tool("get_order", {"order_id": 1042}, result={"id": 1042})],
            say("All right."),
        ],
        repeat=True,
    )
    cards = ComponentRegistry()

    NOTES = {}


    @cards.tool("get_order")
    def order(result):
        """Draw a form for a note. Save checks the boxes, and Cancel does not."""
        reasons = ["The customer called", "The address is wrong"]
        reason = Select(
            id="reason",
            label="Reason",
            options=[Option(label=text, value=text) for text in reasons],
            look="list",
            required=True,
        )
        save = Button(id="save-note", label="Save", style="primary", value=result["id"])
        cancel = Button(id="cancel", label="Cancel", value="No note.", checks=False)
        return Card(
            widgets=[
                Header(text=f"Note on order {result['id']}"),
                reason,
                Input(id="note", label="Note", required=True),
                DateInput(
                    id="day", label="Call back on", help="Leave it empty for no call"
                ),
                Actions(items=[save, cancel]),
            ]
        )


    async def save_note(interaction, session):
        """Keep the answers, then tell the agent about them."""
        NOTES[interaction.value] = interaction.values
        await session.send(f"I saved a note on order {interaction.value}.")


    actions = {"save-note": save_note}

    options = {
        "title": "Shop Assistant",
        "cards": cards,
        "actions": actions,
        "suggestions": ["Show order 1042."],
    }

    if __name__ == "__main__":
        from ag_ui_kit import terminal

        terminal.run(agent, **options)
    ```

??? example "own_widget.py"

    ```python title="docs/snippets/cards-and-widgets/own_widget.py"
    """Shows a widget of the application: the shelves of a warehouse, drawn with NiceGUI."""

    from typing import Literal

    from nicegui import ui

    from ag_ui_kit import (
        Card,
        ComponentRegistry,
        CustomWidget,
        Header,
        ScriptedAgent,
        web,
    )
    from ag_ui_kit.client.scripted import call_tool, say


    class Shelves(CustomWidget):
        """The shelves of a warehouse, and which of them are full."""

        type: Literal["shop.shelves"] = "shop.shelves"
        full: dict[str, bool]


    cards = ComponentRegistry()
    components = ComponentRegistry()


    @cards.tool("find_space")
    def space(result):
        """Draw the shelves that the tool returned."""
        free = [name for name, is_full in result.items() if not is_full]
        text = f"Free: {', '.join(free)}"
        return Card(widgets=[Header(text="Shelves"), Shelves(full=result, text=text)])


    @components.widget(Shelves)
    def shelves(widget):
        """Draw one box for each shelf in the browser."""
        with ui.row():
            for name, is_full in widget.full.items():
                ui.badge(f"{name} {'full' if is_full else 'free'}", outline=not is_full)


    agent = ScriptedAgent(
        [
            call_tool("find_space", result={"A1": True, "A2": False, "B1": False}),
            say("Two shelves are free."),
        ],
        repeat=True,
    )

    if __name__ in {"__main__", "__mp_main__"}:
        web.run(
            agent,
            title="Shop Assistant",
            cards=cards,
            components=components,
            suggestions=["Where is space?"],
        )
    ```

??? example "card.json"

    ```json title="docs/snippets/cards-and-widgets/card.json"
    {
      "widgets": [
        {"type": "header", "text": "Late orders"},
        {"type": "table", "columns": ["Order", "Customer"], "rows": [[1042]]}
      ]
    }
    ```
