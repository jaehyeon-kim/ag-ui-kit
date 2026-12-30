# GaugeChart

One number between two ends, such as how full a warehouse is. Use it for one number between two ends, such as how full a warehouse is. [`Progress`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/progress/index.md) shows how far a piece of work has come, and [`Metrics`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/metrics/index.md) a figure without an end.

```python
from ag_ui_kit import Card, GaugeChart, Limit

example = GaugeChart(value=62, unit="%", label="Shelves in use")
```

______________________________________________________________________

## Limits

From each limit on, the colour has another meaning. The number takes the colour of the last limit that it has passed.

```python
limits = Card(
    widgets=[
        GaugeChart(
            title="Warehouse",
            value=82,
            unit="%",
            limits=[
                Limit(value=0, style="success"),
                Limit(value=75, style="warning"),
                Limit(value=90, style="danger"),
            ],
        ),
        GaugeChart(
            title="Van",
            value=45,
            unit="%",
            limits=[
                Limit(value=0, style="muted"),
                Limit(value=30, style="info"),
                Limit(value=80, style="normal"),
            ],
        ),
    ]
)
```

______________________________________________________________________

## Other Ends

`min` and `max` are the numbers at both ends, which are 0 and 100 without them.

```python
cold_room = GaugeChart(
    title="Cold room", value=-6, unit="°C", min=-20, max=10, label="Now"
)
```

______________________________________________________________________

## Fields

| Field    | Type                   | Default  | Description                                                                             |
| -------- | ---------------------- | -------- | --------------------------------------------------------------------------------------- |
| `title`  | `str or None`          | `None`   | A line above the chart                                                                  |
| `unit`   | `str or None`          | `None`   | Unit of the numbers, such as min                                                        |
| `text`   | `str or None`          | `None`   | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `value`  | `int or float or None` | required | The number. None shows an empty gauge                                                   |
| `min`    | `int or float`         | `0`      | Number at the start                                                                     |
| `max`    | `int or float`         | `100`    | Number at the end                                                                       |
| `label`  | `str or None`          | `None`   | What the number is, below it                                                            |
| `limits` | `list[Limit]`          | `[]`     | Values from which on the colour changes, from the lowest up                             |

**`Limit`:** A value of a `GaugeChart` from which on it has another meaning.

| Field   | Type           | Default  | Description                                                                                    |
| ------- | -------------- | -------- | ---------------------------------------------------------------------------------------------- |
| `value` | `int or float` | required | Where the meaning starts                                                                       |
| `style` | `str`          | required | Colour from there on by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

The first example as JSON

```json
{
  "type": "gauge_chart",
  "unit": "%",
  "value": 62,
  "label": "Shelves in use"
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader reads the number, its ends and its limits.

______________________________________________________________________

## In the Terminal

The gauge is a bar with its two ends. The limits stand below it, each with its sign.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/gauge_chart_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/gauge_chart_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/gauge_chart_widget.py web
uv run --all-extras python docs/snippets/widgets/gauge_chart_widget.py terminal
```
