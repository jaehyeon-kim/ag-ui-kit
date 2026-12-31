# NumberInput

A box that takes a number. Use it for a number that the user knows. [`Slider`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/slider/index.md) suits a number between two ends that need not be exact, and [`Rating`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/rating/index.md) a mark.

```python
from ag_ui_kit import NumberInput

example = NumberInput(id="parcels", label="Number of parcels", value=2)
```

______________________________________________________________________

## Unit and Limits

The unit stands in the box. A button sends only a number between `min` and `max` that `step` leads to.

```python
weight = NumberInput(
    id="weight",
    label="Weight",
    value=2.5,
    unit="kg",
    min=0.5,
    max=30,
    step=0.5,
)
```

______________________________________________________________________

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows when it is sent.

| Example           | Answer           |
| ----------------- | ---------------- |
| The first example | `{"parcels": 2}` |

Without an answer of the user, it is `None`.

______________________________________________________________________

## Fields

[Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows the shared fields.

| Field      | Type                   | Default  | Description                                                                                                   |
| ---------- | ---------------------- | -------- | ------------------------------------------------------------------------------------------------------------- |
| `id`       | `str`                  | required | Name of the box, unique in its card                                                                           |
| `label`    | `str`                  | required | Label of the box                                                                                              |
| `help`     | `str or None`          | `None`   | A smaller line below the box that explains it                                                                 |
| `required` | `bool`                 | `False`  | Whether a button sends nothing while the box has no answer                                                    |
| `value`    | `int or float or None` | `None`   | Number in the box at first                                                                                    |
| `min`      | `int or float or None` | `None`   | The lowest number the box takes                                                                               |
| `max`      | `int or float or None` | `None`   | The highest number the box takes                                                                              |
| `step`     | `int or float or None` | `None`   | Distance between two numbers that the box takes, such as 0.5, counted from `min` or 0. Without it, any number |
| `unit`     | `str or None`          | `None`   | Unit of the number, such as kg                                                                                |

The first example as JSON

```json
{
  "type": "number_input",
  "id": "parcels",
  "label": "Number of parcels",
  "value": 2
}
```

______________________________________________________________________

## Keyboard

Tab goes to the box, and the arrow keys up and down change the number by a step.

______________________________________________________________________

## In the Terminal

The box takes only the signs of a number. The unit stands in the label, and the arrow keys do not change the number.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/number_input_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/number_input_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/number_input_widget.py web
uv run --all-extras python docs/snippets/widgets/number_input_widget.py terminal
```
