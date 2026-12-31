# PasswordInput

A box whose text is hidden. The chat neither keeps the text nor shows it again. It has no `value`, because a password never stands in a card. Use it for a secret text, such as the code of a voucher. The box is empty again after a click. [`Input`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/input/index.md) shows what is typed.

```python
from ag_ui_kit import PasswordInput

example = PasswordInput(id="code", label="Code of the voucher")
```

______________________________________________________________________

## Placeholder

A grey text shows an example while the box is empty.

```python
with_placeholder = PasswordInput(
    id="code", label="Code of the voucher", placeholder="8 letters"
)
```

______________________________________________________________________

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md) shows when it is sent.

| Example           | Answer                 |
| ----------------- | ---------------------- |
| The first example | `{"code": "SPRINGXY"}` |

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
| `placeholder` | `str`         | `""`     | Grey text shown while the box is empty                     |

The first example as JSON

```json
{
  "type": "password_input",
  "id": "code",
  "label": "Code of the voucher"
}
```

______________________________________________________________________

## Keyboard

Tab goes to the box.

______________________________________________________________________

## In the Terminal

Each letter is shown as a dot.

______________________________________________________________________

## Runnable Example

[`docs/snippets/widgets/password_input_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.6.0/docs/snippets/widgets/password_input_widget.py) holds every example of this page and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/password_input_widget.py web
uv run --all-extras python docs/snippets/widgets/password_input_widget.py terminal
```
