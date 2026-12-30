# Select

A list from which the user picks one option, or several. Use it for an answer from a fixed list of options. [`Input`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/input/index.md) takes any text, [`Checkbox`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/checkbox/index.md) a yes or no, and [`Rating`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/rating/index.md) a number of stars.

```python
from ag_ui_kit import Card, Option, Select

example = Select(
    id="reason",
    label="Reason",
    options=[
        Option(label="Damaged", value="damaged"),
        Option(label="Too late", value="late"),
        Option(label="Wrong size", value="size"),
    ],
    value="damaged",
)
```

______________________________________________________________________

## Look

A `menu` opens, and a `list` shows every option. Without `look`, one option is picked from a menu, and several from a list.

```python
reasons = [
    Option(label="Damaged", value="damaged", text="The parcel or what is in it"),
    Option(label="Too late", value="late"),
]

looks = Card(
    widgets=[
        Select(id="menu", label="Menu", options=reasons, value="late", look="menu"),
        Select(id="list", label="List", options=reasons, value="late", look="list"),
    ]
)
```

______________________________________________________________________

## Several Options

With `multiple`, the user picks any number of options, and the answer is a list.

```python
several = Select(
    id="reasons",
    label="Reasons",
    options=[
        Option(label="Damaged", value="damaged"),
        Option(label="Too late", value="late"),
        Option(label="Wrong size", value="size"),
    ],
    multiple=True,
    value=["damaged", "late"],
)
```

______________________________________________________________________

## Search

With `search`, the user types to find an option of a long list.

```python
searched = Select(
    id="shops",
    label="Shops",
    options=[
        Option(label="Main Street", value="main"),
        Option(label="Market Square", value="market"),
        Option(label="Station", value="station"),
        Option(label="Harbour", value="harbour"),
    ],
    multiple=True,
    search=True,
    value=["station"],
)
```

______________________________________________________________________

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows when it is sent.

| Example           | Answer                             |
| ----------------- | ---------------------------------- |
| The first example | `{"reason": "damaged"}`            |
| Several Options   | `{"reasons": ["damaged", "late"]}` |
| Search            | `{"shops": ["station"]}`           |

Without an answer of the user, it is `None`.

______________________________________________________________________

## Fields

[Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows the shared fields.

| Field      | Type                       | Default  | Description                                                                                                                                             |
| ---------- | -------------------------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`       | `str`                      | required | Name of the box, unique in its card                                                                                                                     |
| `label`    | `str`                      | required | Label of the box                                                                                                                                        |
| `help`     | `str or None`              | `None`   | A smaller line below the box that explains it                                                                                                           |
| `required` | `bool`                     | `False`  | Whether a button sends nothing while the box has no answer                                                                                              |
| `options`  | `list[Option]`             | required | The options, in order                                                                                                                                   |
| `value`    | `str or list[str] or None` | `None`   | Value of the option picked at first, or a list of values with `multiple`                                                                                |
| `multiple` | `bool`                     | `False`  | Whether the user may pick several options, or none. The answer is then a list of values                                                                 |
| `look`     | `str or None`              | `None`   | Whether the options stand in a menu that opens, or in a list below each other. Without it, a menu for one option and a list for several: `menu`, `list` |
| `search`   | `bool`                     | `False`  | Whether the user can type to find an option, for a long list                                                                                            |

**`Option`:** One choice of a `Select` widget.

| Field   | Type          | Default  | Description                             |
| ------- | ------------- | -------- | --------------------------------------- |
| `label` | `str`         | required | Text the user sees                      |
| `value` | `str`         | required | Value the agent or the handler receives |
| `text`  | `str or None` | `None`   | A smaller line that explains the option |

The first example as JSON

```json
{
  "type": "select",
  "id": "reason",
  "label": "Reason",
  "options": [
    {
      "label": "Damaged",
      "value": "damaged"
    },
    {
      "label": "Too late",
      "value": "late"
    },
    {
      "label": "Wrong size",
      "value": "size"
    }
  ],
  "value": "damaged"
}
```

______________________________________________________________________

## Keyboard

Tab goes to the menu, Enter or Space opens it, and the arrow keys go through the options. In a list, Tab goes to each option, and Space ticks it.

______________________________________________________________________

## In the Terminal

Enter opens the menu. In a list, the arrow keys go through the options, and Enter or Space ticks one.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/select_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/select_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/select_widget.py web
uv run --all-extras python docs/snippets/widgets/select_widget.py terminal
```
