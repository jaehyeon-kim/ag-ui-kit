# Markdown

Text with Markdown formatting, such as lists, links, code and formulas. Use it for a text with formatting that an agent or a person wrote. For values of a program, [`Fields`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/fields/index.md), [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md) and [`Links`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/links/index.md) are easier to fill and look the same each time. HTML in the text is shown as text and never runs.

```python
from ag_ui_kit import Markdown

example = Markdown(
    text="""Two orders are **late**:

- 1042, for *Ana Souza*
- 1044, see [the rules for a refund](https://example.com/refunds)

Run `track 1042` to see where the parcel is."""
)
```

______________________________________________________________________

## Formulas

A formula in LaTeX stands between dollar signs. Two on each side give it a line of its own. Write `\$` for a dollar sign that begins no formula, as in `\$5 or 6\$`.

```python
formula = Markdown(
    text=r"""The mean wait $W$ follows from the queue and the arrivals:

$$W = \frac{L}{\lambda}$$"""
)
```

______________________________________________________________________

## Code and Tables

A block of code has the colours of its language. A table suits a few words, and [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md) more rows.

````python
code_and_table = Markdown(
    text="""| Packers | Wait |
|---|---|
| 2 | 18 min |
| 3 | 9 min |

```python
wait = queue / arrivals
```"""
)
````

______________________________________________________________________

## Fields

| Field  | Type  | Default  | Description                                                                                                        |
| ------ | ----- | -------- | ------------------------------------------------------------------------------------------------------------------ |
| `text` | `str` | required | The Markdown source; HTML in it is not run. A formula in LaTeX stands between dollar signs, such as $\\frac{a}{b}$ |

The first example as JSON

```json
{
  "type": "markdown",
  "text": "Two orders are **late**:\n\n- 1042, for *Ana Souza*\n- 1044, see [the rules for a refund](https://example.com/refunds)\n\nRun `track 1042` to see where the parcel is."
}
```

______________________________________________________________________

## Keyboard

Tab goes to each link, and Enter opens it.

______________________________________________________________________

## In the Terminal

Lists, tables, code and bold words are drawn with the signs of a terminal. A formula stays as it is written in LaTeX.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/markdown_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/markdown_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/markdown_widget.py web
uv run --all-extras python docs/snippets/widgets/markdown_widget.py terminal
```
