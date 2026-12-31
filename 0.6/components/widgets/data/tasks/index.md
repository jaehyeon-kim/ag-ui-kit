# Tasks

The steps of a piece of work, each with its status. Use it for the steps of a piece of work that goes on. [`Progress`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/progress/index.md) shows one number, and [`Timeline`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/timeline/index.md) what happened and when. In a card of the shared state, the steps change as the agent works, as [Shared State](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/shared-state/index.md) shows.

```python
from ag_ui_kit import Task, Tasks

example = Tasks(
    items=[
        Task(title="Read the orders", status="done"),
        Task(title="Print the labels", status="running"),
        Task(title="Tell the carrier"),
    ]
)
```

______________________________________________________________________

## Status

Each status has a sign and a colour. `waiting` is the default. A text below the title can give a reason.

```python
every_status = Tasks(
    items=[
        Task(title="Read the orders", status="done"),
        Task(title="Check the stock", status="skipped", text="The stock is of today"),
        Task(title="Print the labels", status="failed", text="The printer is empty"),
        Task(title="Pack the parcels", status="running"),
        Task(title="Tell the carrier", status="waiting"),
    ]
)
```

______________________________________________________________________

## Fields

| Field   | Type         | Default  | Description         |
| ------- | ------------ | -------- | ------------------- |
| `items` | `list[Task]` | required | The steps, in order |

**`Task`:** One step of a `Tasks` widget.

| Field    | Type          | Default     | Description                                                                  |
| -------- | ------------- | ----------- | ---------------------------------------------------------------------------- |
| `title`  | `str`         | required    | What is to do                                                                |
| `status` | `str`         | `"waiting"` | How far the step has come: `waiting`, `running`, `done`, `failed`, `skipped` |
| `text`   | `str or None` | `None`      | A smaller line below, such as the reason of a fault                          |

The first example as JSON

```json
{
  "type": "tasks",
  "items": [
    {
      "title": "Read the orders",
      "status": "done"
    },
    {
      "title": "Print the labels",
      "status": "running"
    },
    {
      "title": "Tell the carrier"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader says the status of each step.

______________________________________________________________________

## In the Terminal

Each status has a sign of its own, and nothing moves.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/tasks_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/tasks_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/tasks_widget.py web
uv run --all-extras python docs/snippets/widgets/tasks_widget.py terminal
```
