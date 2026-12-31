# Alert

A message that stands out, such as a warning before a step that cannot be undone. Use it for a warning, an error or a notice that has to stand out. [`Text`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/text/index.md) with a style is enough for a remark, and [`Badges`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/badges/index.md) for a state in one word.

```python
from ag_ui_kit import Alert, Card

example = Alert(title="The van leaves at 15:00", text="Later orders go out tomorrow.")
```

______________________________________________________________________

## Style

Each style has a colour and a sign of its own. `info` is the default.

```python
styles = Card(
    widgets=[
        Alert(title="A new carrier starts on Monday", style="info"),
        Alert(title="Order 1041 has arrived", style="success"),
        Alert(title="Order 1044 waits for a packer", style="warning"),
        Alert(
            title="Order 1042 is lost",
            text="The carrier has not seen the parcel for five days.",
            style="danger",
        ),
    ]
)
```

______________________________________________________________________

## Fields

| Field   | Type  | Default  | Description                                                                           |
| ------- | ----- | -------- | ------------------------------------------------------------------------------------- |
| `title` | `str` | required | The message in a few words                                                            |
| `text`  | `str` | `""`     | Plain text below the title                                                            |
| `style` | `str` | `"info"` | Colour and sign of the message by its meaning: `info`, `success`, `warning`, `danger` |

The first example as JSON

```json
{
  "type": "alert",
  "title": "The van leaves at 15:00",
  "text": "Later orders go out tomorrow."
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader says the meaning before the title, such as "Warning".

______________________________________________________________________

## In the Terminal

The colour of the frame and a sign before the title show the meaning.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/alert_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/alert_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/alert_widget.py web
uv run --all-extras python docs/snippets/widgets/alert_widget.py terminal
```
