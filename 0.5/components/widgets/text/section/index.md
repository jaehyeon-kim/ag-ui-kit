# Section

A titled paragraph inside a card. Use it to divide a longer card into parts with names. [`Header`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/header/index.md) is the title of the whole card, and [`Collapsible`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/collapsible/index.md) hides a part until the user opens it.

```python
from ag_ui_kit import Section

example = Section(title="Bottleneck", text="Orders wait longest for a packer.")
```

______________________________________________________________________

## Title Alone

Without a text, the title names the widgets that follow it.

```python
title_alone = Section(title="Orders of today")
```

______________________________________________________________________

## Fields

| Field   | Type  | Default  | Description                                |
| ------- | ----- | -------- | ------------------------------------------ |
| `title` | `str` | required | Title of the section                       |
| `text`  | `str` | `""`     | Plain text of the section, below its title |

The first example as JSON

```json
{
  "type": "section",
  "title": "Bottleneck",
  "text": "Orders wait longest for a packer."
}
```

______________________________________________________________________

## Keyboard

It takes no focus.

______________________________________________________________________

## In the Terminal

The title is bold, in the size of the other text.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/section_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/section_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/section_widget.py web
uv run --all-extras python docs/snippets/widgets/section_widget.py terminal
```
