# Badges

Short words side by side, such as the states or the tags of an order. Use them for states and tags of one or two words. A cell of a [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md) can be a badge too, with its field `badges`. [`Alert`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/alert/index.md) takes a whole sentence.

```python
from ag_ui_kit import Badge, Badges

example = Badges(items=[Badge(text="Gift"), Badge(text="Fragile")])
```

______________________________________________________________________

## Style

Each badge has a style of its own. `muted` is the default.

```python
styles = Badges(
    items=[
        Badge(text="Standard", style="muted"),
        Badge(text="New customer", style="info"),
        Badge(text="Paid", style="success"),
        Badge(text="Waiting", style="warning"),
        Badge(text="Late", style="danger"),
    ]
)
```

______________________________________________________________________

## Fields

| Field   | Type          | Default  | Description          |
| ------- | ------------- | -------- | -------------------- |
| `items` | `list[Badge]` | required | The badges, in order |

**`Badge`:** One short word of a `Badges` widget.

| Field   | Type  | Default   | Description                                                                         |
| ------- | ----- | --------- | ----------------------------------------------------------------------------------- |
| `text`  | `str` | required  | The word or words                                                                   |
| `style` | `str` | `"muted"` | Colour of the badge by its meaning: `muted`, `info`, `success`, `warning`, `danger` |

The first example as JSON

```json
{
  "type": "badges",
  "items": [
    {
      "text": "Gift"
    },
    {
      "text": "Fragile"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

They take no focus.

______________________________________________________________________

## In the Terminal

Each word stands on a coloured ground. A new line starts where the width ends.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/badges_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/badges_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/badges_widget.py web
uv run --all-extras python docs/snippets/widgets/badges_widget.py terminal
```
