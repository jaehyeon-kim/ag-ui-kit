# Carousel

Small cards in a row that moves sideways, such as products to choose from. Use it for things that the user compares and chooses from, such as products. [`Gallery`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/gallery/index.md) shows pictures alone, and [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md) shows many entries with few words. Each small card holds any widget, and a button in it says which one the user chose.

```python
from ag_ui_kit import Button, Carousel, Image, Section

FOLDER = "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets"
PRODUCTS = [
    ("Linen shirt", "$52.00", "shirt"),
    ("Rain jacket", "$89.00", "jacket"),
    ("Wool scarf", "$48.00", "scarf"),
    ("Canvas bag", "$31.00", "bag"),
]

example = Carousel(
    slides=[
        [
            Image(url=f"{FOLDER}/{name}.png", alt=title),
            Section(title=title, text=price),
            Button(id=name, label="Choose", value=f"I take the {title.lower()}."),
        ]
        for title, price, name in PRODUCTS
    ]
)
```

______________________________________________________________________

## Fields

| Field    | Type                 | Default  | Description                                        |
| -------- | -------------------- | -------- | -------------------------------------------------- |
| `slides` | `list[list[Widget]]` | required | The widgets of each small card, from left to right |

The first example as JSON

```json
{
  "type": "carousel",
  "slides": [
    [
      {
        "type": "image",
        "url": "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/shirt.png",
        "alt": "Linen shirt"
      },
      {
        "type": "section",
        "title": "Linen shirt",
        "text": "$52.00"
      },
      {
        "type": "button",
        "id": "shirt",
        "label": "Choose",
        "value": "I take the linen shirt."
      }
    ],
    [
      {
        "type": "image",
        "url": "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/jacket.png",
        "alt": "Rain jacket"
      },
      {
        "type": "section",
        "title": "Rain jacket",
        "text": "$89.00"
      },
      {
        "type": "button",
        "id": "jacket",
        "label": "Choose",
        "value": "I take the rain jacket."
      }
    ],
    [
      {
        "type": "image",
        "url": "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/scarf.png",
        "alt": "Wool scarf"
      },
      {
        "type": "section",
        "title": "Wool scarf",
        "text": "$48.00"
      },
      {
        "type": "button",
        "id": "scarf",
        "label": "Choose",
        "value": "I take the wool scarf."
      }
    ],
    [
      {
        "type": "image",
        "url": "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/bag.png",
        "alt": "Canvas bag"
      },
      {
        "type": "section",
        "title": "Canvas bag",
        "text": "$31.00"
      },
      {
        "type": "button",
        "id": "bag",
        "label": "Choose",
        "value": "I take the canvas bag."
      }
    ]
  ]
}
```

______________________________________________________________________

## Keyboard

Tab goes to the row, and the arrow keys left and right move it. Tab then goes from button to button.

______________________________________________________________________

## In the Terminal

The row moves with the arrow keys too.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/carousel_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/carousel_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/carousel_widget.py web
uv run --all-extras python docs/snippets/widgets/carousel_widget.py terminal
```
