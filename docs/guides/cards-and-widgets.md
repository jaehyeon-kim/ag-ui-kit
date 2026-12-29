# Cards and Widgets

The Shop Assistant has a tool, `list_orders`, that returns the late orders. This guide shows its result as a table with a button. It builds on [Getting Started](../getting-started.md).

## What the Agent Returns

A scripted agent plays the Shop Assistant's part, so the file runs alone. In its first run it calls the tool and says one sentence:

```python title="docs/snippets/cards-and-widgets/example.py:script"
ORDERS = [
    {"id": 1041, "customer": "Oskar Lind", "days_late": 3},
    {"id": 1042, "customer": "Ana Souza", "days_late": 5},
    {"id": 1044, "customer": "Lena Fischer", "days_late": 2},
]

# Plays the part of the agent. Your chat has the agent's address here.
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

Your chat has the address of your agent in place of `agent`. Without a card, the chat shows the line `List orders` and the sentence. The orders appear only when the user opens the line, as JSON.

## Draw the Result

Register a function for the name of the tool. It takes the result and returns a card:

```python title="docs/snippets/cards-and-widgets/example.py:card"
cards = ComponentRegistry()


@cards.tool("list_orders")
def orders(result):
    """Draw the orders that the tool returned."""
    columns = {"id": "Order", "customer": "Customer", "days_late": "Days late"}
    return Card(
        widgets=[
            Header(text="Late orders"),
            Table.from_records(result, columns=columns),
            Button(
                id="longest",
                label="Which has waited longest?",
                value="Which of these orders has waited longest?",
            ),
        ]
    )
```

`Table.from_records` turns a list of dictionaries into a table. `columns` picks the keys to show and names each column. `BarChart.from_records` and `LineChart.from_records` draw the same list as a chart. `labels` is the key that names the points. `series` picks the keys with numbers. The numbers come from the tool, so a model cannot change them.

Pass the registry to the chat as `cards`. In a web page:

```python title="docs/snippets/cards-and-widgets/example.py:web"
from ag_ui_kit import web

web.run(agent, **options)
```

In a terminal:

```python title="docs/snippets/cards-and-widgets/example.py:terminal"
from ag_ui_kit import terminal

terminal.run(agent, **options)
```

The question "Which orders are late?" now shows the table:

```text
┃ Which orders are late?

✓ List orders

    Late orders

    Order   Customer       Days late
    ────────────────────────────────
    1041    Oskar Lind             3
    1042    Ana Souza              5
    1044    Lena Fischer           2

      Which has waited longest?

  3 are late.
```

[`Columns`](../widgets/layout/columns.md), [`Tabs`](../widgets/layout/tabs.md) and [`Collapsible`](../widgets/layout/collapsible.md) hold widgets of their own. One of them can hold another, and that one holds no third. The boxes in them count as boxes of the card.

## What a Button Does

A click sends the button's `value` as the user's next message. Without a value, it sends the label.

=== "Web"

    ![The result of the tool becomes a table with a button, and a click on the button asks the agent which order has waited longest](../assets/moving/tool-card-web.gif)

=== "Terminal"

    ![In a terminal, the result of the tool becomes a table with a button, and Enter on the button asks the agent which order has waited longest](../assets/moving/tool-card-terminal.gif)

A button can call a function of yours instead. Give the chat `actions`, a dictionary from the button's id to a function of the interaction and the session:

```python title="docs/snippets/cards-and-widgets/action.py:action"
NOTES = {}


@cards.tool("get_order")
def order(result):
    """Draw a box for a note, with a button that saves it."""
    save = Button(id="save-note", label="Save", value=result["id"])
    return Card(widgets=[Actions(items=[Input(id="note", label="Note"), save])])


async def save_note(interaction, session):
    """Keep the note, then tell the agent about it."""
    NOTES[interaction.value] = interaction.values["note"]
    await session.send(f"I saved a note on order {interaction.value}.")


actions = {"save-note": save_note}
```

`interaction.values` holds what the user chose and typed in the other widgets of the card, by their ids. The answer of a `NumberInput` is a number, and an empty number, date or time is `None`. In a card without a button, a `Select`, a `Checkbox`, a `Rating` and a `Slider` send their answer at once, and a box to type in does not.

A button first checks `required`, `min` and `max` of every box, also in a closed tab. A box with a wrong answer says why, and nothing is sent. Set `checks=False` on a button such as Cancel, which sends without the check.

## Add a Widget of Your Own

A card can hold a widget that ag-ui-kit does not have. Its model is a subclass of `CustomWidget`, with a type that has a point in its name. A function draws it, and `components.widget` registers the function:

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

Pass both registries to the chat, as `cards` and `components`. The card is checked, saved and sent as any other. Each channel has a function of its own, because one draws with NiceGUI and the other returns a Textual widget. A channel without a function shows the `text` of the widget.

## Check a Card

`ag-ui-kit widgets` lists the widgets, and `ag-ui-kit widgets table` shows one with an example. [Widgets](../widgets/index.md) shows them all.

A card can also be written as JSON. This one has a mistake:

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

## Runnable Example

[`docs/snippets/cards-and-widgets/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/cards-and-widgets/example.py) holds the whole guide in one file. Give it the channel to open:

```bash
uv run --all-extras python docs/snippets/cards-and-widgets/example.py web
uv run --all-extras python docs/snippets/cards-and-widgets/example.py terminal
```

Press the suggestion "Which orders are late?" to see the table above.
