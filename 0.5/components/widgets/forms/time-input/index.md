# TimeInput

A box that takes a time of the day. Use it for a time of the day. [`DateInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/date-input/index.md) with `time` takes the day too.

```python
from ag_ui_kit import TimeInput

example = TimeInput(id="pickup", label="Time of the pickup", value="14:30")
```

______________________________________________________________________

## Limits

`min` and `max` are the earliest and the latest time that a button sends.

```python
opening_hours = TimeInput(
    id="visit",
    label="Visit",
    help="The shop is open from 08:00 to 18:00.",
    value="09:15",
    min="08:00",
    max="18:00",
)
```

______________________________________________________________________

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows when it is sent.

| Example           | Answer                |
| ----------------- | --------------------- |
| The first example | `{"pickup": "14:30"}` |

Without an answer of the user, it is `None`.

______________________________________________________________________

## Fields

[Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows the shared fields.

| Field      | Type          | Default  | Description                                                |
| ---------- | ------------- | -------- | ---------------------------------------------------------- |
| `id`       | `str`         | required | Name of the box, unique in its card                        |
| `label`    | `str`         | required | Label of the box                                           |
| `help`     | `str or None` | `None`   | A smaller line below the box that explains it              |
| `required` | `bool`        | `False`  | Whether a button sends nothing while the box has no answer |
| `value`    | `str or None` | `None`   | Time in the box at first, such as 14:30                    |
| `min`      | `str or None` | `None`   | The earliest time, such as 08:00                           |
| `max`      | `str or None` | `None`   | The latest time, such as 18:00                             |

The first example as JSON

```json
{
  "type": "time_input",
  "id": "pickup",
  "label": "Time of the pickup",
  "value": "14:30"
}
```

______________________________________________________________________

## Keyboard

Tab goes to the hours and the minutes, and the arrow keys change each of them.

______________________________________________________________________

## In the Terminal

The time is typed as `14:30`.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/time_input_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/time_input_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/time_input_widget.py web
uv run --all-extras python docs/snippets/widgets/time_input_widget.py terminal
```
