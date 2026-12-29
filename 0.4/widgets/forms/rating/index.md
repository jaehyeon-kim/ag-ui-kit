# Rating

A row of stars that the user gives. Use it for a mark that the user gives, such as for a delivery. [`Slider`](https://jaehyeon.me/ag-ui-kit/latest/widgets/forms/slider/index.md) suits a longer scale, and [`Select`](https://jaehyeon.me/ag-ui-kit/latest/widgets/forms/select/index.md) marks with names. For the rating of an answer of the agent, the chat has buttons of its own, as [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#answers-and-texts) shows.

```python
from ag_ui_kit import Rating

example = Rating(id="stars", label="How was the delivery?", value=4)
```

## Number of Stars

`max` is the number of stars, from 1 to 10. Without a `value`, no star is given at first.

```python
ten_stars = Rating(id="shop", label="How do you like the shop?", max=10)
```

## What a Button Sends

A button of the same card sends the answer under the `id` of the box, in `interaction.values`. [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/widgets/forms/form-fields/index.md) shows when it is sent.

| Example           | Answer         |
| ----------------- | -------------- |
| The first example | `{"stars": 4}` |

Without an answer of the user, it is `None`.

## Fields

[Form Fields](https://jaehyeon.me/ag-ui-kit/latest/widgets/forms/form-fields/index.md) shows the shared fields.

| Field      | Type          | Default  | Description                                                |
| ---------- | ------------- | -------- | ---------------------------------------------------------- |
| `id`       | `str`         | required | Name of the box, unique in its card                        |
| `label`    | `str`         | required | Label of the box                                           |
| `help`     | `str or None` | `None`   | A smaller line below the box that explains it              |
| `required` | `bool`        | `False`  | Whether a button sends nothing while the box has no answer |
| `max`      | `int`         | `5`      | The number of stars                                        |
| `value`    | `int or None` | `None`   | Stars given at first                                       |

The first example as JSON

```json
{
  "type": "rating",
  "id": "stars",
  "label": "How was the delivery?",
  "value": 4
}
```

## Keyboard

Tab goes to the stars, the arrow keys go from star to star, and Enter or Space gives them.

## In the Terminal

The arrow keys or a number give the stars, and 0 stands for ten.

## Runnable Example

[`docs/snippets/widgets/rating_widget.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/widgets/rating_widget.py) holds every example of this page. Give it the channel to open:

```bash
uv run --all-extras python docs/snippets/widgets/rating_widget.py web
uv run --all-extras python docs/snippets/widgets/rating_widget.py terminal
```
