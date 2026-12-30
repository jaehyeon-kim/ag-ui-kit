# Code

Code, a file or the changes of one, with the colours of its language. Use it for a file, a command or a change of a file. A short name of code inside a sentence belongs into [`Markdown`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/markdown/index.md). The code is shown and never run.

```python
from ag_ui_kit import Code

example = Code(
    text="""def wait(queue, arrivals):
    # The mean wait of an order, in minutes
    return queue / arrivals""",
    language="python",
)
```

______________________________________________________________________

## Changes of a File

With the language `diff`, a line that starts with + is new, and one that starts with - is gone.

```python
diff = Code(
    text=""" packers:
-  count: 2
+  count: 3""",
    language="diff",
)
```

______________________________________________________________________

## Title

A line above the code, such as the name of the file.

```python
with_title = Code(
    title="shop.yaml",
    text="packers:\n  count: 3\n  shift: early",
    language="yaml",
)
```

______________________________________________________________________

## Fields

| Field      | Type          | Default  | Description                                                                     |
| ---------- | ------------- | -------- | ------------------------------------------------------------------------------- |
| `text`     | `str`         | required | The code, shown exactly as written                                              |
| `language` | `str`         | `""`     | Language of the code, such as python, or diff for lines that start with + and - |
| `title`    | `str or None` | `None`   | A line above the code, such as the name of the file                             |

The first example as JSON

```json
{
  "type": "code",
  "text": "def wait(queue, arrivals):\n    # The mean wait of an order, in minutes\n    return queue / arrivals",
  "language": "python"
}
```

______________________________________________________________________

## Keyboard

Tab goes to the button that copies the code, then to the code, which the arrow keys scroll.

______________________________________________________________________

## In the Terminal

A long line wraps. There is no button that copies the code. The key `c` does it when the code has the focus.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/code_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/code_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/code_widget.py web
uv run --all-extras python docs/snippets/widgets/code_widget.py terminal
```
