# DateInput

A box that takes a date, or a date with its time. Use it for a day. [`TimeInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/time-input/index.md) takes a time of the day, and [`Select`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/select/index.md) suits a few days to pick from.

```python
from ag_ui_kit import DateInput

example = DateInput(id="delivery", label="Day of the delivery", value="2026-12-30")
```

______________________________________________________________________

## Date with Its Time

With `time`, the box takes the time of the day too.

```python
with_time = DateInput(id="pickup", label="Pickup", value="2026-12-30T14:30", time=True)
```

______________________________________________________________________

## Range

With `range`, the user gives a first and a last day, and the answer is a list of both.

```python
holiday = DateInput(
    id="holiday",
    label="Shop closed",
    value=["2026-12-24", "2026-12-31"],
    range=True,
)
```

______________________________________________________________________

## Limits

`min` and `max` are the earliest and the latest day. The calendar of the browser offers no other.

```python
this_week = DateInput(
    id="day",
    label="Day of the delivery",
    value="2026-12-30",
    min="2026-12-28",
    max="2026-12-31",
)
```

______________________________________________________________________

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows when it is sent.

| Example            | Answer                                      |
| ------------------ | ------------------------------------------- |
| The first example  | `{"delivery": "2026-12-30"}`                |
| Date with Its Time | `{"pickup": "2026-12-30T14:30"}`            |
| Range              | `{"holiday": ["2026-12-24", "2026-12-31"]}` |

Without an answer of the user, it is `None`.

______________________________________________________________________

## Fields

[Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows the shared fields.

| Field      | Type                       | Default  | Description                                                                                                                       |
| ---------- | -------------------------- | -------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `id`       | `str`                      | required | Name of the box, unique in its card                                                                                               |
| `label`    | `str`                      | required | Label of the box                                                                                                                  |
| `help`     | `str or None`              | `None`   | A smaller line below the box that explains it                                                                                     |
| `required` | `bool`                     | `False`  | Whether a button sends nothing while the box has no answer                                                                        |
| `value`    | `str or list[str] or None` | `None`   | Date in the box at first, such as 2026-12-30, or 2026-12-30T14:30 with `time`. With `range`, a list of the first and the last one |
| `time`     | `bool`                     | `False`  | Whether the box takes the time of the day too                                                                                     |
| `min`      | `str or None`              | `None`   | The earliest date, in the form of `value`                                                                                         |
| `max`      | `str or None`              | `None`   | The latest date, in the form of `value`                                                                                           |
| `range`    | `bool`                     | `False`  | Whether the user gives a first and a last date. The answer is then a list of both                                                 |

The first example as JSON

```json
{
  "type": "date_input",
  "id": "delivery",
  "label": "Day of the delivery",
  "value": "2026-12-30",
  "min": null,
  "max": null
}
```

______________________________________________________________________

## Keyboard

Tab goes to the day, the month and the year, and the arrow keys change each of them. Most browsers have a button behind the date that opens a calendar.

______________________________________________________________________

## In the Terminal

The date is typed as `2026-12-30`, and there is no calendar. With `time`, it is `2026-12-30T14:30`.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/date_input_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/date_input_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/date_input_widget.py web
uv run --all-extras python docs/snippets/widgets/date_input_widget.py terminal
```
