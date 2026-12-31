# TagsInput

A box that takes several words, such as the tags of an order. Use it for several words that the user makes up, such as the tags of an order. [`Select`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/select/index.md) with `multiple` offers the words.

```python
from ag_ui_kit import TagsInput

example = TagsInput(id="tags", label="Tags of the order", value=["fragile", "gift"])
```

______________________________________________________________________

## Placeholder

A grey text shows an example while the box is empty.

```python
with_placeholder = TagsInput(
    id="tags", label="Tags of the order", placeholder="Add a tag"
)
```

______________________________________________________________________

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows when it is sent.

| Example           | Answer                          |
| ----------------- | ------------------------------- |
| The first example | `{"tags": ["fragile", "gift"]}` |

Without an answer of the user, it is `[]`.

______________________________________________________________________

## Fields

[Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows the shared fields.

| Field         | Type          | Default  | Description                                                |
| ------------- | ------------- | -------- | ---------------------------------------------------------- |
| `id`          | `str`         | required | Name of the box, unique in its card                        |
| `label`       | `str`         | required | Label of the box                                           |
| `help`        | `str or None` | `None`   | A smaller line below the box that explains it              |
| `required`    | `bool`        | `False`  | Whether a button sends nothing while the box has no answer |
| `value`       | `list[str]`   | `[]`     | The words in the box at first                              |
| `placeholder` | `str`         | `""`     | Grey text shown while the box is empty                     |

The first example as JSON

```json
{
  "type": "tags_input",
  "id": "tags",
  "label": "Tags of the order",
  "value": [
    "fragile",
    "gift"
  ]
}
```

______________________________________________________________________

## Keyboard

Enter or a comma ends a word, and so does leaving the box. Backspace in the empty box removes the last word.

______________________________________________________________________

## In the Terminal

The words stand on one line with a comma between two of them.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/tags_input_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/tags_input_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/tags_input_widget.py web
uv run --all-extras python docs/snippets/widgets/tags_input_widget.py terminal
```
