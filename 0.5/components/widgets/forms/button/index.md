# Button

A button that starts an action. Use it for a next step of the user. A click sends `value` as the next message of the user, or the label when there is no value. With a function for its `id` in the option `actions` of the chat, the click calls the function instead, see [Button Clicks](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/#what-a-button-does). [`Actions`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/actions/index.md) puts several buttons side by side.

```python
from ag_ui_kit import Actions, Button

example = Button(id="refund", label="Refund the order", value="Refund order 1042")
```

______________________________________________________________________

## Style

The style is the weight of the button. `primary` is for the main step, `danger` for one that cannot be undone, and `default` for the others.

```python
styles = Actions(
    items=[
        Button(id="refund", label="Refund", style="primary"),
        Button(id="keep", label="Keep the order", style="default"),
        Button(id="cancel", label="Cancel the order", style="danger"),
    ]
)
```

______________________________________________________________________

## Fields

| Field    | Type             | Default     | Description                                                                                                                        |
| -------- | ---------------- | ----------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `id`     | `str`            | required    | Name of the button, unique in its card                                                                                             |
| `label`  | `str`            | required    | Text on the button                                                                                                                 |
| `style`  | `str`            | `"default"` | Weight of the button: `default`, `primary`, `danger`                                                                               |
| `value`  | `any JSON value` | `None`      | What a click carries. Without a handler for the button, it is sent as the user's message, or the label when there is no value      |
| `checks` | `bool`           | `True`      | Whether a click sends nothing while a box of the card lacks its answer or has a wrong one. Turn it off for a button such as Cancel |

The first example as JSON

```json
{
  "type": "button",
  "id": "refund",
  "label": "Refund the order",
  "value": "Refund order 1042"
}
```

______________________________________________________________________

## Keyboard

Tab goes to the button, and Enter or Space presses it.

______________________________________________________________________

## In the Terminal

The label stands on a coloured ground, and Enter presses the button.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/button_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/button_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/button_widget.py web
uv run --all-extras python docs/snippets/widgets/button_widget.py terminal
```
