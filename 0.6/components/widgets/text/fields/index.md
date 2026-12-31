# Fields

Labels with their values, such as the details of one order. Use it for the details of one thing, such as an order or a customer. [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md) compares several things, and [`Metrics`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/metrics/index.md) shows a few figures large.

```python
from ag_ui_kit import Field, Fields

example = Fields(
    fields=[
        Field(label="Order", value="1042"),
        Field(label="Customer", value="Ana Souza"),
        Field(label="Days late", value="5"),
    ]
)
```

______________________________________________________________________

## From a Dictionary

`from_mapping` takes a record as a tool returns it. `labels` picks the keys to show and names each of them.

```python
order = {"id": 1042, "customer": "Ana Souza", "tags": ["gift", "fragile"], "row": 88}

from_record = Fields.from_mapping(
    order, labels={"id": "Order", "customer": "Customer", "tags": "Tags"}
)
```

______________________________________________________________________

## Fields

| Field    | Type          | Default  | Description                     |
| -------- | ------------- | -------- | ------------------------------- |
| `fields` | `list[Field]` | required | The labels and values, in order |

**`Field`:** One label with its value, as a `Fields` widget holds them.

| Field   | Type  | Default  | Description       |
| ------- | ----- | -------- | ----------------- |
| `label` | `str` | required | Name of the value |
| `value` | `str` | required | The value as text |

The first example as JSON

```json
{
  "type": "fields",
  "fields": [
    {
      "label": "Order",
      "value": "1042"
    },
    {
      "label": "Customer",
      "value": "Ana Souza"
    },
    {
      "label": "Days late",
      "value": "5"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

It takes no focus.

______________________________________________________________________

## In the Terminal

The labels stand in one column and the values in the next.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/fields_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/fields_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/fields_widget.py web
uv run --all-extras python docs/snippets/widgets/fields_widget.py terminal
```
