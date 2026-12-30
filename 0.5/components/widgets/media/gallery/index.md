# Gallery

Several pictures in a row, each of which opens large. Use it for several pictures of one thing. [`Image`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/image/index.md) shows one of them large. A click on a picture shows it large below the row, and a second click closes it.

```python
from ag_ui_kit import Gallery, Picture

FOLDER = "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets"

example = Gallery(
    images=[
        Picture(url=f"{FOLDER}/parcel-front.png", alt="Parcel with a hole"),
        Picture(url=f"{FOLDER}/parcel-top.png", alt="Top of the parcel"),
        Picture(url=f"{FOLDER}/parcel-label.png", alt="Label of the parcel"),
    ]
)
```

______________________________________________________________________

## Captions

Each picture can have a line below it.

```python
with_captions = Gallery(
    images=[
        Picture(
            url=f"{FOLDER}/parcel-front.png", alt="Parcel with a hole", caption="Front"
        ),
        Picture(url=f"{FOLDER}/parcel-top.png", alt="Top of the parcel", caption="Top"),
        Picture(
            url=f"{FOLDER}/parcel-label.png", alt="Label of the parcel", caption="Label"
        ),
    ]
)
```

______________________________________________________________________

## Fields

| Field    | Type            | Default  | Description            |
| -------- | --------------- | -------- | ---------------------- |
| `images` | `list[Picture]` | required | The pictures, in order |

**`Picture`:** The fields of a picture, alone or in a `Gallery`.

| Field     | Type          | Default  | Description                                                                                                            |
| --------- | ------------- | -------- | ---------------------------------------------------------------------------------------------------------------------- |
| `url`     | `str`         | required | Address that starts with https:// or http://, or a data:image/ address with a PNG, JPEG, GIF or WebP picture in base64 |
| `alt`     | `str`         | required | What the picture shows, for a channel or a reader that cannot see it                                                   |
| `caption` | `str or None` | `None`   | A line below the picture                                                                                               |

The first example as JSON

```json
{
  "type": "gallery",
  "images": [
    {
      "url": "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/parcel-front.png",
      "alt": "Parcel with a hole"
    },
    {
      "url": "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/parcel-top.png",
      "alt": "Top of the parcel"
    },
    {
      "url": "https://jaehyeon.me/ag-ui-kit/latest/assets/widgets/parcel-label.png",
      "alt": "Label of the parcel"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

Tab goes from picture to picture, and Enter or Space opens one.

______________________________________________________________________

## In the Terminal

The pictures stand below each other, as an [`Image`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/image/index.md) does.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/gallery_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/gallery_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/gallery_widget.py web
uv run --all-extras python docs/snippets/widgets/gallery_widget.py terminal
```
