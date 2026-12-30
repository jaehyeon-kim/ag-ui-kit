# Tabs

Parts of a card of which the user sees one at a time. Use it for parts of which the user needs one at a time. [`Collapsible`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/collapsible/index.md) hides one part, and [`Columns`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/columns/index.md) shows all of them. A button sends the answers of the boxes in every tab, also in the closed ones.

```python
from ag_ui_kit import Field, Fields, Tab, Tabs, Text

example = Tabs(
    tabs=[
        Tab(
            label="Order",
            widgets=[
                Fields(
                    fields=[
                        Field(label="Order", value="1042"),
                        Field(label="Parcels", value="2"),
                    ]
                )
            ],
        ),
        Tab(label="Customer", widgets=[Text(text="Ana Souza, Bremen")]),
        Tab(label="Way", widgets=[Text(text="Handed to the carrier on Tuesday")]),
    ]
)
```

______________________________________________________________________

## Fields

| Field  | Type        | Default  | Description                                   |
| ------ | ----------- | -------- | --------------------------------------------- |
| `tabs` | `list[Tab]` | required | The tabs, of which the first is open at first |

**`Tab`:** One tab of a `Tabs` widget.

| Field     | Type           | Default  | Description                                        |
| --------- | -------------- | -------- | -------------------------------------------------- |
| `label`   | `str`          | required | Text of the tab                                    |
| `widgets` | `list[Widget]` | required | The widgets that the tab shows, from top to bottom |

The first example as JSON

```json
{
  "type": "tabs",
  "tabs": [
    {
      "label": "Order",
      "widgets": [
        {
          "type": "fields",
          "fields": [
            {
              "label": "Order",
              "value": "1042"
            },
            {
              "label": "Parcels",
              "value": "2"
            }
          ]
        }
      ]
    },
    {
      "label": "Customer",
      "widgets": [
        {
          "type": "text",
          "text": "Ana Souza, Bremen"
        }
      ]
    },
    {
      "label": "Way",
      "widgets": [
        {
          "type": "text",
          "text": "Handed to the carrier on Tuesday"
        }
      ]
    }
  ]
}
```

______________________________________________________________________

## Keyboard

Tab goes to the row of tabs, the arrow keys left and right go from tab to tab, and Enter opens one.

______________________________________________________________________

## In the Terminal

The arrow keys left and right open the tab at once.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/tabs_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/tabs_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/tabs_widget.py web
uv run --all-extras python docs/snippets/widgets/tabs_widget.py terminal
```
