# Timeline

What happened one after the other, such as the way of an order. Use it for what happened, with the first event at the top. [`Tasks`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/tasks/index.md) shows what is still to do.

```python
from ag_ui_kit import Timeline, TimelineEvent

example = Timeline(
    events=[
        TimelineEvent(time="Mon 09:12", title="Order received"),
        TimelineEvent(time="Mon 15:40", title="Packed", text="By Lena Fischer"),
        TimelineEvent(time="Tue 08:05", title="Handed to the carrier"),
    ]
)
```

______________________________________________________________________

## Style

The style is the meaning of an event, which gives it a colour and a sign. `normal` is the default.

```python
styles = Timeline(
    events=[
        TimelineEvent(time="Mon", title="Order received", style="normal"),
        TimelineEvent(time="Mon", title="Note read", style="muted"),
        TimelineEvent(time="Tue", title="New address given", style="info"),
        TimelineEvent(time="Tue", title="Packed", style="success"),
        TimelineEvent(time="Wed", title="Late", style="warning"),
        TimelineEvent(time="Fri", title="Lost", style="danger"),
    ]
)
```

______________________________________________________________________

## Fields

| Field    | Type                  | Default  | Description                               |
| -------- | --------------------- | -------- | ----------------------------------------- |
| `events` | `list[TimelineEvent]` | required | The events, with the first one at the top |

**`TimelineEvent`:** One event of a `Timeline`.

| Field   | Type          | Default    | Description                                                                                   |
| ------- | ------------- | ---------- | --------------------------------------------------------------------------------------------- |
| `title` | `str`         | required   | What happened                                                                                 |
| `time`  | `str or None` | `None`     | When it happened, as the user reads it                                                        |
| `text`  | `str or None` | `None`     | Plain text below the title                                                                    |
| `style` | `str`         | `"normal"` | Colour of the event by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

The first example as JSON

```json
{
  "type": "timeline",
  "events": [
    {
      "title": "Order received",
      "time": "Mon 09:12"
    },
    {
      "title": "Packed",
      "time": "Mon 15:40",
      "text": "By Lena Fischer"
    },
    {
      "title": "Handed to the carrier",
      "time": "Tue 08:05"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

It takes no focus.

______________________________________________________________________

## In the Terminal

A line joins the signs at the left, and the time stands before the title.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/timeline_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/timeline_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/timeline_widget.py web
uv run --all-extras python docs/snippets/widgets/timeline_widget.py terminal
```
