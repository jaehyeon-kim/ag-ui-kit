# Columns

Widgets side by side, which stand below each other where there is no room. Use it for things that the user compares or reads together. [`Tabs`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/tabs/index.md) shows one part at a time, and [`Actions`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/actions/index.md) puts buttons and boxes side by side.

```python
from ag_ui_kit import Columns, Section

example = Columns(
    columns=[
        [Section(title="From", text="Warehouse North")],
        [Section(title="To", text="Ana Souza, Bremen")],
    ]
)
```

______________________________________________________________________

## Widths

Each number is the share of a column. Here the second column has twice the width of the first.

```python
one_to_two = Columns(
    columns=[
        [Section(title="Order", text="1042")],
        [
            Section(
                title="Note",
                text="The customer is at home after 17:00 and wants no parcel at the door.",
            )
        ],
    ],
    widths=[1, 2],
)
```

______________________________________________________________________

## Fields

| Field     | Type                         | Default  | Description                                                                    |
| --------- | ---------------------------- | -------- | ------------------------------------------------------------------------------ |
| `columns` | `list[list[Widget]]`         | required | The widgets of each column, from left to right                                 |
| `widths`  | `list[int or float] or None` | `None`   | Share of the width for each column, such as 1 and 2. Without it, all are equal |

The first example as JSON

```json
{
  "type": "columns",
  "columns": [
    [
      {
        "type": "section",
        "title": "From",
        "text": "Warehouse North"
      }
    ],
    [
      {
        "type": "section",
        "title": "To",
        "text": "Ana Souza, Bremen"
      }
    ]
  ]
}
```

______________________________________________________________________

## Keyboard

It takes no focus itself. Tab goes through the widgets of the first column, then through those of the next.

______________________________________________________________________

## In the Terminal

In a terminal with fewer than 80 columns of text, the parts stand below each other.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/columns_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/columns_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/columns_widget.py web
uv run --all-extras python docs/snippets/widgets/columns_widget.py terminal
```
