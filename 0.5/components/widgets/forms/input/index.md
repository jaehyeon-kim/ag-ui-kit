# Input

A box in which the user types text. Use it for a free text. [`Select`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/select/index.md) offers the answers, and [`NumberInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/number-input/index.md), [`DateInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/date-input/index.md), [`TimeInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/time-input/index.md) and [`PasswordInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/password-input/index.md) check or hide what is typed.

```python
from ag_ui_kit import Input

example = Input(id="name", label="Name on the parcel", value="Ana Souza")
```

______________________________________________________________________

## Placeholder

A grey text shows an example while the box is empty. It is no answer.

```python
with_placeholder = Input(id="shelf", label="Shelf", placeholder="A4")
```

______________________________________________________________________

## Several Lines

With `multiline`, the box takes line ends and grows with the text.

```python
several_lines = Input(
    id="note",
    label="Note to the customer",
    value="We are sorry for the delay.\nThe parcel leaves today.",
    multiline=True,
)
```

______________________________________________________________________

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows when it is sent.

| Example           | Answer                                                              |
| ----------------- | ------------------------------------------------------------------- |
| The first example | `{"name": "Ana Souza"}`                                             |
| Several Lines     | `{"note": "We are sorry for the delay.\nThe parcel leaves today."}` |

Without an answer of the user, it is `""`.

______________________________________________________________________

## Fields

[Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows the shared fields.

| Field         | Type          | Default  | Description                                                |
| ------------- | ------------- | -------- | ---------------------------------------------------------- |
| `id`          | `str`         | required | Name of the box, unique in its card                        |
| `label`       | `str`         | required | Label of the box                                           |
| `help`        | `str or None` | `None`   | A smaller line below the box that explains it              |
| `required`    | `bool`        | `False`  | Whether a button sends nothing while the box has no answer |
| `value`       | `str`         | `""`     | Text in the box at first                                   |
| `placeholder` | `str`         | `""`     | Grey text shown while the box is empty                     |
| `multiline`   | `bool`        | `False`  | Whether the box takes several lines                        |

The first example as JSON

```json
{
  "type": "input",
  "id": "name",
  "label": "Name on the parcel",
  "value": "Ana Souza"
}
```

______________________________________________________________________

## Keyboard

Tab goes to the box. In a box with several lines, Enter starts a new line.

______________________________________________________________________

## In the Terminal

The box works as in the browser.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/input_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/widgets/input_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/input_widget.py web
uv run --all-extras python docs/snippets/widgets/input_widget.py terminal
```
