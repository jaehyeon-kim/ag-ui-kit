# Video

A video from the web, which loads when the user starts it. Use it for a film that the browser can play, such as an MP4 file. A page with a film, such as one of a video site, is a link in [`Links`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/links/index.md). The film loads when the user presses Play, so its server learns nothing before.

```python
from ag_ui_kit import Video

example = Video(
    url="https://mdn.github.io/shared-assets/videos/flower.mp4",
    title="How the flowers of order 1042 open",
)
```

______________________________________________________________________

## Fields

| Field   | Type  | Default  | Description                                              |
| ------- | ----- | -------- | -------------------------------------------------------- |
| `url`   | `str` | required | Address of the file that starts with https:// or http:// |
| `title` | `str` | required | What the video shows, above it                           |

The first example as JSON

```json
{
  "type": "video",
  "url": "https://mdn.github.io/shared-assets/videos/flower.mp4",
  "title": "How the flowers of order 1042 open"
}
```

______________________________________________________________________

## Keyboard

Tab goes to the player, and Space starts and stops the film.

______________________________________________________________________

## In the Terminal

The title and the address are shown, and Enter opens the film in the browser.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/video_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/video_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/video_widget.py web
uv run --all-extras python docs/snippets/widgets/video_widget.py terminal
```
