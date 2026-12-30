# Audio

A sound from the web, which loads when the user starts it. Use it for a sound that the browser can play, such as an MP3 file. The sound loads when the user presses Play, so its server learns nothing before. For an answer of the agent that is read aloud, the option `voice` adds a button below the answer, see [Speak and Listen](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#speak-and-listen).

```python
from ag_ui_kit import Audio

example = Audio(
    url="https://mdn.github.io/shared-assets/audio/t-rex-roar.mp3",
    title="Sound of the toy in order 1044",
)
```

______________________________________________________________________

## Fields

| Field   | Type  | Default  | Description                                              |
| ------- | ----- | -------- | -------------------------------------------------------- |
| `url`   | `str` | required | Address of the file that starts with https:// or http:// |
| `title` | `str` | required | What the sound is, above it                              |

The first example as JSON

```json
{
  "type": "audio",
  "url": "https://mdn.github.io/shared-assets/audio/t-rex-roar.mp3",
  "title": "Sound of the toy in order 1044"
}
```

______________________________________________________________________

## Keyboard

Tab goes to the player, and Space starts and stops the sound.

______________________________________________________________________

## In the Terminal

The title and the address are shown, and Enter opens the sound in the browser.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/audio_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/audio_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/audio_widget.py web
uv run --all-extras python docs/snippets/widgets/audio_widget.py terminal
```
