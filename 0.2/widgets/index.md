# Widgets

A card is a list of widgets. This page shows each widget with its fields, the Python code of an example and the same example as JSON.

## Text

A line or a paragraph of plain text.

| Field   | Type  | Default    | Description                                                                          |
| ------- | ----- | ---------- | ------------------------------------------------------------------------------------ |
| `text`  | `str` | required   | The text, shown exactly as written                                                   |
| `style` | `str` | `"normal"` | Colour of the text by its meaning: `normal`, `muted`, `success`, `warning`, `danger` |

```python
Text(
    text="Order 1042 is two days late.",
    style="warning",
)
```

```json
{
  "type": "text",
  "text": "Order 1042 is two days late.",
  "style": "warning"
}
```

In a web page:

In a terminal:

## Markdown

Text with Markdown formatting, such as lists, links and code.

| Field  | Type  | Default  | Description                                |
| ------ | ----- | -------- | ------------------------------------------ |
| `text` | `str` | required | The Markdown source; HTML in it is not run |

```python
Markdown(
    text="**2 orders** are late:\n\n- 1042\n- 1051",
)
```

```json
{
  "type": "markdown",
  "text": "**2 orders** are late:\n\n- 1042\n- 1051"
}
```

In a web page:

In a terminal:

## Header

The title of a card, with an optional line below it.

| Field      | Type          | Default  | Description                    |
| ---------- | ------------- | -------- | ------------------------------ |
| `text`     | `str`         | required | The title                      |
| `subtitle` | `str or None` | `None`   | A smaller line below the title |

```python
Header(
    text="Late orders",
    subtitle="2 of 14 orders",
)
```

```json
{
  "type": "header",
  "text": "Late orders",
  "subtitle": "2 of 14 orders"
}
```

In a web page:

In a terminal:

## Section

A titled paragraph inside a card.

| Field   | Type  | Default  | Description                                |
| ------- | ----- | -------- | ------------------------------------------ |
| `title` | `str` | required | Title of the section                       |
| `text`  | `str` | `""`     | Plain text of the section, below its title |

```python
Section(
    title="Bottleneck",
    text="Orders wait longest for a packer.",
)
```

```json
{
  "type": "section",
  "title": "Bottleneck",
  "text": "Orders wait longest for a packer."
}
```

In a web page:

In a terminal:

## Fields

Labels with their values, such as the details of one order.

| Field    | Type          | Default  | Description                     |
| -------- | ------------- | -------- | ------------------------------- |
| `fields` | `list[Field]` | required | The labels and values, in order |

```python
Fields(
    fields=[
        Field(
            label="Order",
            value="1042",
        ),
        Field(
            label="Customer",
            value="Ann Lee",
        ),
    ],
)
```

```json
{
  "type": "fields",
  "fields": [
    {
      "label": "Order",
      "value": "1042"
    },
    {
      "label": "Customer",
      "value": "Ann Lee"
    }
  ]
}
```

In a web page:

In a terminal:

## Image

A picture from the web, or one held in the card itself.

| Field     | Type          | Default  | Description                                                                                                            |
| --------- | ------------- | -------- | ---------------------------------------------------------------------------------------------------------------------- |
| `url`     | `str`         | required | Address that starts with https:// or http://, or a data:image/ address with a PNG, JPEG, GIF or WebP picture in base64 |
| `alt`     | `str`         | required | What the picture shows, for a channel or a reader that cannot see it                                                   |
| `caption` | `str or None` | `None`   | A line below the picture                                                                                               |

```python
Image(
    url="https://example.com/orders/1042.png",
    alt="Photo of the damaged parcel",
    caption="Parcel of order 1042",
)
```

```json
{
  "type": "image",
  "url": "https://example.com/orders/1042.png",
  "alt": "Photo of the damaged parcel",
  "caption": "Parcel of order 1042"
}
```

In a web page:

In a terminal:

## Divider

A line between two parts of a card.

It has no fields.

```python
Divider()
```

```json
{
  "type": "divider"
}
```

In a web page:

In a terminal:

## Actions

Buttons, lists and boxes side by side. A click on a button carries the values of every list and box of the same card.

| Field   | Type                              | Default  | Description                               |
| ------- | --------------------------------- | -------- | ----------------------------------------- |
| `items` | `list[Button or Select or Input]` | required | The buttons, selects and inputs, in order |

```python
Actions(
    items=[
        Button(
            id="refund",
            label="Refund",
            style="primary",
        ),
        Button(
            id="keep",
            label="Keep the order",
        ),
    ],
)
```

```json
{
  "type": "actions",
  "items": [
    {
      "type": "button",
      "id": "refund",
      "label": "Refund",
      "style": "primary"
    },
    {
      "type": "button",
      "id": "keep",
      "label": "Keep the order"
    }
  ]
}
```

In a web page:

In a terminal:

## Button

A button that starts an action.

| Field   | Type             | Default     | Description                                                                                                                   |
| ------- | ---------------- | ----------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `id`    | `str`            | required    | Name of the button, unique in its card                                                                                        |
| `label` | `str`            | required    | Text on the button                                                                                                            |
| `style` | `str`            | `"default"` | Weight of the button: `default`, `primary`, `danger`                                                                          |
| `value` | `any JSON value` | `None`      | What a click carries. Without a handler for the button, it is sent as the user's message, or the label when there is no value |

```python
Button(
    id="refund",
    label="Refund the order",
    style="primary",
    value="Refund order 1042",
)
```

```json
{
  "type": "button",
  "id": "refund",
  "label": "Refund the order",
  "style": "primary",
  "value": "Refund order 1042"
}
```

In a web page:

In a terminal:

## Select

A list from which the user picks one option.

| Field     | Type           | Default  | Description                            |
| --------- | -------------- | -------- | -------------------------------------- |
| `id`      | `str`          | required | Name of the choice, unique in its card |
| `label`   | `str`          | required | Label of the list                      |
| `options` | `list[Option]` | required | The options, in order                  |
| `value`   | `str or None`  | `None`   | Value of the option picked at first    |

```python
Select(
    id="reason",
    label="Reason",
    options=[
        Option(
            label="Damaged",
            value="damaged",
        ),
        Option(
            label="Too late",
            value="late",
        ),
    ],
    value="damaged",
)
```

```json
{
  "type": "select",
  "id": "reason",
  "label": "Reason",
  "options": [
    {
      "label": "Damaged",
      "value": "damaged"
    },
    {
      "label": "Too late",
      "value": "late"
    }
  ],
  "value": "damaged"
}
```

In a web page:

In a terminal:

## Input

A box in which the user types text.

| Field         | Type   | Default  | Description                            |
| ------------- | ------ | -------- | -------------------------------------- |
| `id`          | `str`  | required | Name of the box, unique in its card    |
| `label`       | `str`  | required | Label of the box                       |
| `value`       | `str`  | `""`     | Text in the box at first               |
| `placeholder` | `str`  | `""`     | Grey text shown while the box is empty |
| `multiline`   | `bool` | `False`  | Whether the box takes several lines    |

```python
Input(
    id="note",
    label="Note to the customer",
    placeholder="Sorry for the delay",
    multiline=True,
)
```

```json
{
  "type": "input",
  "id": "note",
  "label": "Note to the customer",
  "placeholder": "Sorry for the delay",
  "multiline": true
}
```

In a web page:

In a terminal:

## Table

Rows of values under named columns.

| Field     | Type                                              | Default  | Description                                                                                                                 |
| --------- | ------------------------------------------------- | -------- | --------------------------------------------------------------------------------------------------------------------------- |
| `columns` | `list[str]`                                       | required | Names of the columns, in order                                                                                              |
| `rows`    | `list[list[str or int or float or bool or None]]` | required | The rows, each with one value for each column                                                                               |
| `caption` | `str or None`                                     | `None`   | A line that says what the table holds                                                                                       |
| `badges`  | `dict[str, str]`                                  | `None`   | Texts of cells to show as a badge, such as a status, each with the meaning of its colour: muted, success, warning or danger |

```python
Table(
    columns=["Order", "Customer", "Days late"],
    rows=[[1042, "Ann Lee", 2], [1051, "Bo Chen", 1]],
    caption="Orders past their date",
)
```

```json
{
  "type": "table",
  "columns": [
    "Order",
    "Customer",
    "Days late"
  ],
  "rows": [
    [
      1042,
      "Ann Lee",
      2
    ],
    [
      1051,
      "Bo Chen",
      1
    ]
  ],
  "caption": "Orders past their date"
}
```

In a web page:

In a terminal:
