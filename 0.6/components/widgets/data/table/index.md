# Table

Rows of values under named columns. Use it for several things with the same values, such as a list of orders. [`Fields`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/fields/index.md) shows one thing, and a chart shows how the numbers compare.

```python
from ag_ui_kit import Table

example = Table(
    columns=["Order", "Customer", "Days late"],
    rows=[[1041, "Oskar Lind", 3], [1042, "Ana Souza", 5], [1044, "Lena Fischer", 2]],
)
```

______________________________________________________________________

## Caption

A line that says what the table holds.

```python
with_caption = Table(
    columns=["Order", "Customer", "Days late"],
    rows=[[1041, "Oskar Lind", 3], [1042, "Ana Souza", 5]],
    caption="Orders past their date, read at 09:30",
)
```

______________________________________________________________________

## Badges

A cell whose text is a key of `badges` becomes a badge in the colour of its meaning.

```python
with_badges = Table(
    columns=["Order", "Status"],
    rows=[
        [1040, "Collected"],
        [1041, "Packed"],
        [1042, "Delivered"],
        [1043, "Waiting"],
        [1044, "Lost"],
    ],
    badges={
        "Collected": "muted",
        "Packed": "info",
        "Delivered": "success",
        "Waiting": "warning",
        "Lost": "danger",
    },
)
```

______________________________________________________________________

## Pages

`page_size` shows a few rows at a time, with buttons for the others.

```python
with_pages = Table(
    columns=["Order", "Shelf", "Parcels"],
    rows=[[1040 + n, f"A{n + 1}", 1 + n % 3] for n in range(14)],
    page_size=4,
)
```

______________________________________________________________________

## From Records

`from_records` takes a list of dictionaries, as a tool returns it. `columns` picks the keys to show and names each column.

```python
orders = [
    {"id": 1041, "customer": "Oskar Lind", "days_late": 3, "row": 7},
    {"id": 1042, "customer": "Ana Souza", "days_late": 5, "row": 9},
]

from_records = Table.from_records(
    orders, columns={"id": "Order", "customer": "Customer", "days_late": "Days late"}
)
```

______________________________________________________________________

## Fields

| Field       | Type                                              | Default  | Description                                                                                                                       |
| ----------- | ------------------------------------------------- | -------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `columns`   | `list[str]`                                       | required | Names of the columns, in order                                                                                                    |
| `rows`      | `list[list[str or int or float or bool or None]]` | required | The rows, each with one value for each column                                                                                     |
| `caption`   | `str or None`                                     | `None`   | A line that says what the table holds                                                                                             |
| `badges`    | `dict[str, str]`                                  | `{}`     | Texts of cells to show as a badge, such as a status, each with the meaning of its colour: muted, info, success, warning or danger |
| `page_size` | `int or None`                                     | `None`   | How many rows to show at once, with buttons for the other pages. Without it, all of them                                          |

The first example as JSON

```json
{
  "type": "table",
  "columns": [
    "Order",
    "Customer",
    "Days late"
  ],
  "rows": [
    [
      1041,
      "Oskar Lind",
      3
    ],
    [
      1042,
      "Ana Souza",
      5
    ],
    [
      1044,
      "Lena Fischer",
      2
    ]
  ]
}
```

______________________________________________________________________

## Keyboard

Tab goes to the name of each column, and Enter sorts the rows by it. Below a table with `page_size`, Tab goes to the buttons for the other rows.

______________________________________________________________________

## In the Terminal

Tab goes to a table with `page_size`, and the arrow keys left and right turn its pages. The rows cannot be sorted.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/table_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/table_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/table_widget.py web
uv run --all-extras python docs/snippets/widgets/table_widget.py terminal
```
