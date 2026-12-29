# Header

The title of a card, with an optional line below it. Use it once, at the top of a card. A title further down is a [`Section`](https://jaehyeon.me/ag-ui-kit/latest/widgets/text/section/index.md).

```python
from ag_ui_kit import Header

example = Header(text="Late orders")
```

## Subtitle

A smaller line below the title says what the card covers.

```python
with_subtitle = Header(text="Late orders", subtitle="3 of 14 orders, read at 09:30")
```

## Fields

| Field      | Type          | Default  | Description                    |
| ---------- | ------------- | -------- | ------------------------------ |
| `text`     | `str`         | required | The title                      |
| `subtitle` | `str or None` | `None`   | A smaller line below the title |

The first example as JSON

```json
{
  "type": "header",
  "text": "Late orders"
}
```

## Keyboard

It takes no focus. A screen reader finds it in its list of headings.

## In the Terminal

The title is bold, in the size of the other text.

## Runnable Example

[`docs/snippets/widgets/header_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/widgets/header_widget.py) holds every example of this page. Give it the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/header_widget.py web
uv run --all-extras python docs/snippets/widgets/header_widget.py terminal
```
