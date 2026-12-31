# Progress

How far one piece of work has come. Use it for one piece of work whose end is known. [`Tasks`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/tasks/index.md) shows the steps of the work, and [`GaugeChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/gauge-chart/index.md) a number that is no progress. In a card of the shared state, the bar moves as the agent works, as [Shared State](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/shared-state/index.md) shows.

```python
from ag_ui_kit import Card, Progress

example = Progress(label="Import of the orders", value=68)
```

______________________________________________________________________

## Custom Text

`max` is how much there is to do, and `text` stands beside the label in place of the share.

```python
own_text = Progress(
    label="Import of the orders", value=340, max=500, text="340 of 500 orders"
)
```

______________________________________________________________________

## Style

The style is the meaning of the bar. `normal` is the default.

```python
styles = Card(
    widgets=[
        Progress(label="Import of the orders", value=68, style="normal"),
        Progress(label="Import of last year", value=20, style="muted"),
        Progress(label="Labels printed", value=45, style="info"),
        Progress(label="Parcels packed", value=100, style="success"),
        Progress(label="Space on the shelves", value=85, style="warning"),
        Progress(label="Space in the van", value=97, style="danger"),
    ]
)
```

______________________________________________________________________

## Fields

| Field   | Type           | Default    | Description                                                                                 |
| ------- | -------------- | ---------- | ------------------------------------------------------------------------------------------- |
| `label` | `str`          | required   | What the work is                                                                            |
| `value` | `int or float` | required   | How much of it is done                                                                      |
| `max`   | `int or float` | `100`      | How much there is to do                                                                     |
| `text`  | `str or None`  | `None`     | What stands beside the label. Without it, the share in percent                              |
| `style` | `str`          | `"normal"` | Colour of the bar by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

The first example as JSON

```json
{
  "type": "progress",
  "label": "Import of the orders",
  "value": 68
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader reads the label and the text beside it.

______________________________________________________________________

## In the Terminal

The bar is a line. A sign before the label shows the style.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/progress_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/progress_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/progress_widget.py web
uv run --all-extras python docs/snippets/widgets/progress_widget.py terminal
```
