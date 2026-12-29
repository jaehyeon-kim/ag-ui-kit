"""Use it for several things with the same values, such as a list of orders. `Fields` shows one thing, and a chart shows how the numbers compare.

Keyboard: Tab goes to the name of each column, and Enter sorts the rows by it. Below a table with `page_size`, Tab goes to the buttons for the other rows.

Terminal: Tab goes to a table with `page_size`, and the arrow keys left and right turn its pages. The rows cannot be sorted.
"""

# --8<-- [start:example]
from ag_ui_kit import Table

example = Table(
    columns=["Order", "Customer", "Days late"],
    rows=[[1041, "Oskar Lind", 3], [1042, "Ana Souza", 5], [1044, "Lena Fischer", 2]],
)
# --8<-- [end:example]

# Caption: A line that says what the table holds.
# --8<-- [start:caption]
with_caption = Table(
    columns=["Order", "Customer", "Days late"],
    rows=[[1041, "Oskar Lind", 3], [1042, "Ana Souza", 5]],
    caption="Orders past their date, read at 09:30",
)
# --8<-- [end:caption]

# Badges: A cell whose text is a key of `badges` becomes a badge in the colour of its
# meaning.
# --8<-- [start:badges]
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
# --8<-- [end:badges]

# Pages: `page_size` shows a few rows at a time, with buttons for the others.
# --8<-- [start:page_size]
with_pages = Table(
    columns=["Order", "Shelf", "Parcels"],
    rows=[[1040 + n, f"A{n + 1}", 1 + n % 3] for n in range(14)],
    page_size=4,
)
# --8<-- [end:page_size]

# From Records: `from_records` takes a list of dictionaries, as a tool returns it.
# `columns` picks the keys to show and names each column.
# --8<-- [start:from_records]
orders = [
    {"id": 1041, "customer": "Oskar Lind", "days_late": 3, "row": 7},
    {"id": 1042, "customer": "Ana Souza", "days_late": 5, "row": 9},
]

from_records = Table.from_records(
    orders, columns={"id": "Order", "customer": "Customer", "days_late": "Days late"}
)
# --8<-- [end:from_records]


if __name__ == "__main__":
    from show import show

    show(globals())
