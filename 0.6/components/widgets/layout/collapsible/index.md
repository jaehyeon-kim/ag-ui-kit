# Collapsible

A part of a card that the user opens and closes. Use it for details that are not needed at first. [`Tabs`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/tabs/index.md) divides a card into equal parts, and [`Tree`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/tree/index.md) opens on many levels. When a button finds a wrong answer in a closed part, the part opens.

```python
from ag_ui_kit import Collapsible, Text

example = Collapsible(
    title="How this was worked out",
    widgets=[Text(text="The wait is the mean of the last 200 orders.")],
)
```

______________________________________________________________________

## Open at First

With `open`, the user sees the widgets and can close them.

```python
opened = Collapsible(
    title="How this was worked out",
    widgets=[Text(text="The wait is the mean of the last 200 orders.")],
    open=True,
)
```

______________________________________________________________________

## Fields

| Field     | Type           | Default  | Description                                 |
| --------- | -------------- | -------- | ------------------------------------------- |
| `title`   | `str`          | required | The line that opens and closes the part     |
| `widgets` | `list[Widget]` | required | The widgets of the part, from top to bottom |
| `open`    | `bool`         | `False`  | Whether the part is open at first           |

The first example as JSON

```json
{
  "type": "collapsible",
  "title": "How this was worked out",
  "widgets": [
    {
      "type": "text",
      "text": "The wait is the mean of the last 200 orders."
    }
  ]
}
```

______________________________________________________________________

## Keyboard

Tab goes to the title, and Enter or Space opens and closes the part.

______________________________________________________________________

## In the Terminal

Enter opens and closes the part.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/collapsible_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/collapsible_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/collapsible_widget.py web
uv run --all-extras python docs/snippets/widgets/collapsible_widget.py terminal
```
