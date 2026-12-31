# Divider

A line between two parts of a card. Use it between two parts of a card that have no title. [`Section`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/section/index.md) gives a part a title, and [`Tabs`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/tabs/index.md) shows one part at a time.

```python
from ag_ui_kit import Card, Divider, Text

example = Card(
    widgets=[
        Text(text="Order 1042 is for Ana Souza."),
        Divider(),
        Text(text="Order 1044 is for Lena Fischer."),
    ]
)
```

______________________________________________________________________

## Fields

It has no fields.

The first example as JSON

```json
{
  "type": "divider"
}
```

______________________________________________________________________

## Keyboard

It takes no focus.

______________________________________________________________________

## In the Terminal

The line has the width of the card.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/divider_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/divider_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/divider_widget.py web
uv run --all-extras python docs/snippets/widgets/divider_widget.py terminal
```
