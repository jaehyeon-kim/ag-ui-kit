# Text

A line or a paragraph of plain text. Use it for one sentence or a short paragraph. [`Markdown`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/markdown/index.md) takes lists, links and bold words, [`Section`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/section/index.md) puts a title above the text, and [`Alert`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/alert/index.md) makes a message stand out.

```python
from ag_ui_kit import Card, Text

example = Text(text="Order 1042 is five days late.")
```

______________________________________________________________________

## Style

The style is the meaning of the text, and the chat chooses the colour that fits it. `normal` is the default.

```python
styles = Card(
    widgets=[
        Text(text="Order 1042 is for Ana Souza.", style="normal"),
        Text(text="Read from the warehouse a minute ago.", style="muted"),
        Text(text="A new carrier starts on Monday.", style="info"),
        Text(text="Order 1041 has arrived.", style="success"),
        Text(text="Order 1044 waits for a packer.", style="warning"),
        Text(text="Order 1042 is lost.", style="danger"),
    ]
)
```

______________________________________________________________________

## Fields

| Field   | Type  | Default    | Description                                                                                  |
| ------- | ----- | ---------- | -------------------------------------------------------------------------------------------- |
| `text`  | `str` | required   | The text, shown exactly as written                                                           |
| `style` | `str` | `"normal"` | Colour of the text by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

The first example as JSON

```json
{
  "type": "text",
  "text": "Order 1042 is five days late."
}
```

______________________________________________________________________

## Keyboard

It takes no focus.

______________________________________________________________________

## In the Terminal

The text wraps at the width of the terminal. The colours are those of the theme of the terminal chat.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/text_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/text_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/text_widget.py web
uv run --all-extras python docs/snippets/widgets/text_widget.py terminal
```
