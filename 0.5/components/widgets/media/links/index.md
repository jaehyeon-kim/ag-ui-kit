# Links

Links to pages, such as the sources of an answer. Use it for pages that belong to an answer. A link inside a sentence belongs into [`Markdown`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/markdown/index.md). Each link opens in a new tab, and the page learns nothing of the chat.

```python
from ag_ui_kit import Link, Links

example = Links(
    items=[
        Link(title="Track order 1042", url="https://example.com/track/1042"),
        Link(title="Write to the carrier", url="https://example.com/contact"),
    ]
)
```

______________________________________________________________________

## Numbers

With `numbered`, each link has the number that the answer names, as `[1]` does.

```python
sources = Links(
    items=[
        Link(title="Returns of damaged parcels", url="https://example.com/returns"),
        Link(title="Prices of the carrier", url="https://example.com/prices"),
    ],
    numbered=True,
)
```

______________________________________________________________________

## Source and Text

`source` says who wrote the page, and `text` can hold a quotation.

```python
with_source = Links(
    items=[
        Link(
            title="Returns of damaged parcels",
            url="https://example.com/returns",
            source="Shop handbook",
            text="A damaged parcel can be returned within 30 days.",
        )
    ]
)
```

______________________________________________________________________

## Fields

| Field      | Type         | Default  | Description                                                      |
| ---------- | ------------ | -------- | ---------------------------------------------------------------- |
| `items`    | `list[Link]` | required | The links, in order                                              |
| `numbered` | `bool`       | `False`  | Whether each link has its number, as the sources of an answer do |

**`Link`:** One entry of a `Links` widget.

| Field    | Type          | Default  | Description                                    |
| -------- | ------------- | -------- | ---------------------------------------------- |
| `title`  | `str`         | required | Text of the link                               |
| `url`    | `str`         | required | Address that starts with https:// or http://   |
| `text`   | `str or None` | `None`   | A smaller line below, such as a quotation      |
| `source` | `str or None` | `None`   | Who wrote the page, such as the name of a site |

The first example as JSON

```json
{
  "type": "links",
  "items": [
    {
      "title": "Track order 1042",
      "url": "https://example.com/track/1042"
    },
    {
      "title": "Write to the carrier",
      "url": "https://example.com/contact"
    }
  ]
}
```

______________________________________________________________________

## Keyboard

Tab goes from link to link, and Enter opens one.

______________________________________________________________________

## In the Terminal

Each address stands below its title, and Enter opens it in the browser.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/links_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/links_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/links_widget.py web
uv run --all-extras python docs/snippets/widgets/links_widget.py terminal
```
