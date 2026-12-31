# Actions

Buttons, lists and boxes side by side. A click on a button carries the answers of every list and box of the same card. Use it for buttons that belong together, and for a box with its button. A [`Button`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/button/index.md) or a box that stands alone needs none. Only buttons and boxes can stand in it.

```python
from ag_ui_kit import Actions, Button, Input, Option, Select

example = Actions(
    items=[
        Button(id="refund", label="Refund", style="primary"),
        Button(id="keep", label="Keep the order"),
    ]
)
```

______________________________________________________________________

## Boxes and a Button

A list, a box and the button that sends both stand on one line.

```python
with_boxes = Actions(
    items=[
        Select(
            id="reason",
            label="Reason",
            options=[
                Option(label="Damaged", value="damaged"),
                Option(label="Too late", value="late"),
            ],
            value="damaged",
        ),
        Input(id="note", label="Note", value="The lid is cracked"),
        Button(id="refund", label="Refund", style="primary"),
    ]
)
```

______________________________________________________________________

## Fields

| Field   | Type                                                                                                                                     | Default  | Description                            |
| ------- | ---------------------------------------------------------------------------------------------------------------------------------------- | -------- | -------------------------------------- |
| `items` | `list[Button or Select or Input or NumberInput or DateInput or TimeInput or PasswordInput or TagsInput or Checkbox or Slider or Rating]` | required | The buttons, lists and boxes, in order |

The first example as JSON

```json
{
  "type": "actions",
  "items": [
    {
      "type": "button",
      "id": "refund",
      "label": "Refund",
      "style": "primary"
    },
    {
      "type": "button",
      "id": "keep",
      "label": "Keep the order"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

Tab goes from one button or box to the next.

______________________________________________________________________

## In the Terminal

What has no room starts a new line.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/actions_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/actions_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/actions_widget.py web
uv run --all-extras python docs/snippets/widgets/actions_widget.py terminal
```
