# Checkbox

One box to tick, such as a consent, or a switch. Use it for a yes or no, such as a consent. [`Select`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/select/index.md) with `multiple` shows several boxes under one label.

```python
from ag_ui_kit import Card, Checkbox

example = Checkbox(id="notify", label="Tell the customer", value=True)
```

______________________________________________________________________

## Look

A `switch` suits a setting that is on or off, and a `box` a consent. `box` is the default.

```python
looks = Card(
    widgets=[
        Checkbox(id="box", label="Tell the customer", look="box", value=True),
        Checkbox(id="switch", label="Send at night", look="switch", value=True),
    ]
)
```

______________________________________________________________________

## Text

A text below the label says what the user agrees to.

```python
with_text = Checkbox(
    id="refund",
    label="Refund without a return",
    text="Ana Souza gets the money back and keeps the parcel.",
)
```

______________________________________________________________________

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows when it is sent.

| Example           | Answer             |
| ----------------- | ------------------ |
| The first example | `{"notify": True}` |

Without an answer of the user, it is `False`.

______________________________________________________________________

## Fields

[Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows the shared fields.

| Field      | Type          | Default  | Description                                                  |
| ---------- | ------------- | -------- | ------------------------------------------------------------ |
| `id`       | `str`         | required | Name of the box, unique in its card                          |
| `label`    | `str`         | required | Label of the box                                             |
| `help`     | `str or None` | `None`   | A smaller line below the box that explains it                |
| `required` | `bool`        | `False`  | Whether a button sends nothing while the box has no answer   |
| `text`     | `str or None` | `None`   | What the user agrees to, below the label                     |
| `value`    | `bool`        | `False`  | Whether the box is ticked at first                           |
| `look`     | `str`         | `"box"`  | Whether it is drawn as a box or as a switch: `box`, `switch` |

The first example as JSON

```json
{
  "type": "checkbox",
  "id": "notify",
  "label": "Tell the customer",
  "value": true
}
```

______________________________________________________________________

## Keyboard

Tab goes to the box, and Space ticks it.

______________________________________________________________________

## In the Terminal

Enter ticks the box too.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/checkbox_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/checkbox_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/checkbox_widget.py web
uv run --all-extras python docs/snippets/widgets/checkbox_widget.py terminal
```
