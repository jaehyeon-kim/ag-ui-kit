"""Use it for a text with formatting that an agent or a person wrote. For values of a program, `Fields`, `Table` and `Links` are easier to fill and look the same each time. HTML in the text is shown as text and never runs.

Keyboard: Tab goes to each link, and Enter opens it.

Terminal: Lists, tables, code and bold words are drawn with the signs of a terminal. A formula stays as it is written in LaTeX.
"""

# --8<-- [start:example]
from ag_ui_kit import Markdown

example = Markdown(
    text="""Two orders are **late**:

- 1042, for *Ana Souza*
- 1044, see [the rules for a refund](https://example.com/refunds)

Run `track 1042` to see where the parcel is."""
)
# --8<-- [end:example]

# Formulas: A formula in LaTeX stands between dollar signs. Two on each side give it a line
# of its own. Write `\$` for a dollar sign that begins no formula, as in `\$5 or 6\$`.
# --8<-- [start:formulas]
formula = Markdown(
    text=r"""The mean wait $W$ follows from the queue and the arrivals:

$$W = \frac{L}{\lambda}$$"""
)
# --8<-- [end:formulas]

# Code and Tables: A block of code has the colours of its language. A table suits a few
# words, and `Table` more rows.
# --8<-- [start:code]
code_and_table = Markdown(
    text="""| Packers | Wait |
|---|---|
| 2 | 18 min |
| 3 | 9 min |

```python
wait = queue / arrivals
```"""
)
# --8<-- [end:code]


if __name__ == "__main__":
    from show import show

    show(globals())
