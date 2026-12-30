# Slider

A number, or a range of numbers, that the user sets by moving a handle. Use it for a number between two ends when a rough choice is enough. [`NumberInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/number-input/index.md) suits an exact number.

```python
from ag_ui_kit import Slider

example = Slider(id="packers", label="Packers at work", min=1, max=12, value=3)
```

______________________________________________________________________

## Range

With `range`, the user sets a start and an end, and the answer is a list of both.

```python
hours = Slider(
    id="hours",
    label="Hours of the delivery",
    min=6,
    max=22,
    value=[9, 12],
    range=True,
)
```

______________________________________________________________________

## Unit and Step

The unit stands behind the number, and `step` is the distance between two numbers.

```python
weight = Slider(id="weight", label="Weight", max=30, step=0.5, value=2.5, unit="kg")
```

______________________________________________________________________

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows when it is sent.

| Example           | Answer               |
| ----------------- | -------------------- |
| The first example | `{"packers": 3}`     |
| Range             | `{"hours": [9, 12]}` |

Without an answer of the user, it is `None`.

______________________________________________________________________

## Fields

[Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows the shared fields.

| Field      | Type                                         | Default  | Description                                                                                                                           |
| ---------- | -------------------------------------------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `id`       | `str`                                        | required | Name of the box, unique in its card                                                                                                   |
| `label`    | `str`                                        | required | Label of the box                                                                                                                      |
| `help`     | `str or None`                                | `None`   | A smaller line below the box that explains it                                                                                         |
| `required` | `bool`                                       | `False`  | Whether a button sends nothing while the box has no answer                                                                            |
| `min`      | `int or float`                               | `0`      | Number at the start                                                                                                                   |
| `max`      | `int or float`                               | `100`    | Number at the end                                                                                                                     |
| `step`     | `int or float`                               | `1`      | Distance between two numbers, such as 0.5                                                                                             |
| `value`    | `int or float or list[int or float] or None` | `None`   | Number at first, or a list of the first and the last one with `range`. Without it, there is no answer until the user moves the handle |
| `unit`     | `str or None`                                | `None`   | Unit of the number, such as kg                                                                                                        |
| `range`    | `bool`                                       | `False`  | Whether the user sets a start and an end. The answer is then a list of both                                                           |

The first example as JSON

```json
{
  "type": "slider",
  "id": "packers",
  "label": "Packers at work",
  "min": 1,
  "max": 12,
  "value": 3
}
```

______________________________________________________________________

## Keyboard

Tab goes to the handle, and the arrow keys move it by a step.

______________________________________________________________________

## In the Terminal

The slider is a box for a number with its two ends below. The arrow keys up and down change the number by a step.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/slider_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/slider_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/slider_widget.py web
uv run --all-extras python docs/snippets/widgets/slider_widget.py terminal
```
