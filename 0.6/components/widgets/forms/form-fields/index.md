# Form Fields

Every widget that the user fills in has an `id`, a `label`, a `help` and `required`: [`Select`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/select/index.md), [`Input`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/input/index.md), [`NumberInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/number-input/index.md), [`DateInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/date-input/index.md), [`TimeInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/time-input/index.md), [`PasswordInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/password-input/index.md), [`TagsInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/tags-input/index.md), [`Checkbox`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/checkbox/index.md), [`Slider`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/slider/index.md) and [`Rating`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/rating/index.md). The `id` is unique in the card and names the answer.

```python
from ag_ui_kit import Actions, Button, Card, Checkbox, Input, NumberInput, Rating

example = Card(
    widgets=[
        NumberInput(id="parcels", label="Number of parcels", value=2),
        Input(id="note", label="Note", value="The lid is cracked"),
        Button(id="send", label="Send the return", style="primary"),
    ]
)
```

______________________________________________________________________

## Help

A smaller line below the box explains it.

```python
with_help = NumberInput(
    id="weight", label="Weight", unit="kg", help="With the box. Up to 30 kg."
)
```

______________________________________________________________________

## Required

The label says that the box needs an answer. A [`Checkbox`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/checkbox/index.md) with `required` needs its tick.

```python
required = Card(
    widgets=[
        Input(id="name", label="Name on the parcel", required=True),
        Checkbox(id="rules", label="I have read the rules", required=True),
    ]
)
```

______________________________________________________________________

## Wrong Answers

A click checks `required`, `min`, `max` and `step` of every box. A box with a wrong answer says why, and nothing is sent. With `checks=False`, a button sends without the check, which suits a button such as Cancel.

```python
checked = Card(
    widgets=[
        NumberInput(id="parcels", label="Number of parcels", value=9, max=5),
        Input(id="note", label="Note", required=True),
        Actions(
            items=[
                Button(id="send", label="Send the return", style="primary"),
                Button(id="cancel", label="Cancel", checks=False),
            ]
        ),
    ]
)
```

______________________________________________________________________

## Without a Button

A [`Select`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/select/index.md), a [`Checkbox`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/checkbox/index.md), a [`Rating`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/rating/index.md) and a [`Slider`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/slider/index.md) send their answer at once in a card that has no button. A box to type in does not.

```python
at_once = Rating(id="stars", label="How was the delivery?")
```

______________________________________________________________________

## What a Button Sends

A click sends the answers of all boxes of the card by their ids, also of those in a closed tab. A function in `actions` gets them as `interaction.values`, see [Button Clicks](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/#what-a-button-does). The first example sends `{"parcels": 2, "note": "The lid is cracked"}`.

______________________________________________________________________

## Fields

| Field      | Type          | Default  | Description                                                |
| ---------- | ------------- | -------- | ---------------------------------------------------------- |
| `id`       | `str`         | required | Name of the box, unique in its card                        |
| `label`    | `str`         | required | Label of the box                                           |
| `help`     | `str or None` | `None`   | A smaller line below the box that explains it              |
| `required` | `bool`        | `False`  | Whether a button sends nothing while the box has no answer |

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/form_fields.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/form_fields.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/form_fields.py web
uv run --all-extras python docs/snippets/widgets/form_fields.py terminal
```
