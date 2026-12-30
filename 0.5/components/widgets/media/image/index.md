# Image

A picture from the web, or one held in the card itself. Use it for one picture. [`Gallery`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/gallery/index.md) shows several in a row. The address starts with `https://` or `http://`, or the picture stands in the card as a `data:` address. An address of a file on a disk is refused.

```python
from ag_ui_kit import Image

example = Image(
    url="https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/parcel-front.png",
    alt="Parcel with a hole at its right corner",
)
```

______________________________________________________________________

## Caption

A line below the picture.

```python
with_caption = Image(
    url="https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/parcel-front.png",
    alt="Parcel with a hole at its right corner",
    caption="Parcel of order 1042, as the customer got it",
)
```

______________________________________________________________________

## Fields

| Field     | Type          | Default  | Description                                                                                                            |
| --------- | ------------- | -------- | ---------------------------------------------------------------------------------------------------------------------- |
| `url`     | `str`         | required | Address that starts with https:// or http://, or a data:image/ address with a PNG, JPEG, GIF or WebP picture in base64 |
| `alt`     | `str`         | required | What the picture shows, for a channel or a reader that cannot see it                                                   |
| `caption` | `str or None` | `None`   | A line below the picture                                                                                               |

The first example as JSON

```json
{
  "type": "image",
  "url": "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/parcel-front.png",
  "alt": "Parcel with a hole at its right corner"
}
```

______________________________________________________________________

## Keyboard

It takes no focus. A screen reader reads `alt`.

______________________________________________________________________

## In the Terminal

A terminal that can draw pictures, such as Kitty or Ghostty, shows the picture when `Media(picture_hosts=[...])` names its server. Every other terminal shows `alt`, the caption and the address.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/image_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/image_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/image_widget.py web
uv run --all-extras python docs/snippets/widgets/image_widget.py terminal
```
