"""Use it for the details of one thing, such as an order or a customer. `Table` compares several things, and `Metrics` shows a few figures large.

Keyboard: It takes no focus.

Terminal: The labels stand in one column and the values in the next.
"""

# --8<-- [start:example]
from ag_ui_kit import Field, Fields

example = Fields(
    fields=[
        Field(label="Order", value="1042"),
        Field(label="Customer", value="Ana Souza"),
        Field(label="Days late", value="5"),
    ]
)
# --8<-- [end:example]

# From a Dictionary: `from_mapping` takes a record as a tool returns it. `labels` picks the
# keys to show and names each of them.
# --8<-- [start:from_mapping]
order = {"id": 1042, "customer": "Ana Souza", "tags": ["gift", "fragile"], "row": 88}

from_record = Fields.from_mapping(
    order, labels={"id": "Order", "customer": "Customer", "tags": "Tags"}
)
# --8<-- [end:from_mapping]


if __name__ == "__main__":
    from show import show

    show(globals())
