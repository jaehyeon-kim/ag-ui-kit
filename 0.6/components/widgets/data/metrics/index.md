# Metrics

A few figures side by side, each with its change. Use it for up to about six figures at the top of a card. [`Fields`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/fields/index.md) suits values that are no figures, and [`LineChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/line-chart/index.md) a change that the user should read exactly.

```python
from ag_ui_kit import Metric, Metrics

example = Metrics(
    items=[
        Metric(label="Orders", value=1284),
        Metric(label="Wait for a packer", value=9.5, unit="min"),
        Metric(label="Late", value="3 of 14"),
    ]
)
```

______________________________________________________________________

## Change

`change` says how the figure differs from an earlier one. A minus at its start is a fall.

```python
changes = Metrics(
    items=[
        Metric(label="Orders", value=1284, change="+12 %"),
        Metric(label="Parcels", value=1410, change="-3 %"),
    ]
)
```

______________________________________________________________________

## Good or Bad

`better` says whether a rise or a fall is good. The change is then green or red.

```python
good_and_bad = Metrics(
    items=[
        Metric(label="Orders", value=1284, change="+12 %", better="up"),
        Metric(label="Wait", value=9.5, unit="min", change="+2.5", better="down"),
        Metric(label="Returns", value=40, change="-8", better="down"),
    ]
)
```

______________________________________________________________________

## Trend

The earlier numbers become a small line below the figure. None is a gap in it.

```python
trends = Metrics(
    items=[
        Metric(label="Orders", value=1284, trend=[980, 1010, 940, 1130, 1284]),
        Metric(
            label="Wait",
            value=9.5,
            unit="min",
            better="down",
            trend=[18, 16, 17, 12, 9.5],
        ),
    ]
)
```

______________________________________________________________________

## Fields

| Field   | Type           | Default  | Description           |
| ------- | -------------- | -------- | --------------------- |
| `items` | `list[Metric]` | required | The figures, in order |

**`Metric`:** One figure of a `Metrics` widget.

| Field    | Type                          | Default  | Description                                                                                       |
| -------- | ----------------------------- | -------- | ------------------------------------------------------------------------------------------------- |
| `label`  | `str`                         | required | What the figure is                                                                                |
| `value`  | `str or int or float or None` | required | The figure, as a number or as a text. None shows a dash                                           |
| `unit`   | `str or None`                 | `None`   | Unit of the figure, such as min                                                                   |
| `change` | `str or int or float or None` | `None`   | How the figure changed, such as 3 or -12 %. A minus at the start is a fall                        |
| `better` | `str or None`                 | `None`   | Whether a rise or a fall is good, which gives the change and the trend their colour: `up`, `down` |
| `trend`  | `list[int or float or None]`  | `[]`     | Earlier numbers up to now, which make a small line. None is a gap                                 |

The first example as JSON

```json
{
  "type": "metrics",
  "items": [
    {
      "label": "Orders",
      "value": 1284
    },
    {
      "label": "Wait for a packer",
      "value": 9.5,
      "unit": "min"
    },
    {
      "label": "Late",
      "value": "3 of 14"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader says whether a figure rose or fell.

______________________________________________________________________

## In the Terminal

As many figures stand side by side as have room. A trend is a row of small bars.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/metrics_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/metrics_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/metrics_widget.py web
uv run --all-extras python docs/snippets/widgets/metrics_widget.py terminal
```
