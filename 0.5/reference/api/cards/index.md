# Card and Widget Classes

A `Card` holds a list of widgets, and each widget is a class. All of them are imported from `ag_ui_kit`. [Widgets](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md) shows each one with its pictures and code.

## ag_ui_kit.Card

Bases: `Model`

A list of widgets that a channel draws as one block.

Example

```python
Card(widgets=[Header(text="Late orders"), Table(columns=["Order"], rows=[[1042]])])
```

### levels

```python
levels = MOST_LEVELS
```

How deep widgets stand inside each other: the card, a container, and one inside it.

### actions

```python
actions()
```

List every widget the user acts on, wherever it stands in the card.

Returns:

| Type           | Description |
| -------------- | ----------- |
| \`list\[Button | Box\]\`     |

## ag_ui_kit.validate_card

```python
validate_card(data)
```

Check a card, or a single widget, that was written as JSON.

Parameters:

| Name   | Type  | Description                                                           | Default    |
| ------ | ----- | --------------------------------------------------------------------- | ---------- |
| `data` | `Any` | The parsed JSON: an object with widgets, or one widget with its type. | *required* |

Returns:

| Type        | Description                                                                          |
| ----------- | ------------------------------------------------------------------------------------ |
| `CardCheck` | Whether it is valid, and each mistake with its place, what was expected and what was |
| `CardCheck` | given.                                                                               |

## ag_ui_kit.Actions

Bases: `Group`

Buttons, lists and boxes side by side.

A click on a button carries the answers of every list and box of the same card.

### groups

```python
groups()
```

List the buttons, lists and boxes.

Returns:

| Type                      | Description                     |
| ------------------------- | ------------------------------- |
| \`list\[tuple\[tuple\[str | int, ...\], Sequence[Any]\]\]\` |

## ag_ui_kit.Alert

Bases: `Model`

A message that stands out, such as a warning before a step that cannot be undone.

## ag_ui_kit.Audio

Bases: `Model`

A sound from the web, which loads when the user starts it.

## ag_ui_kit.Badge

Bases: `Model`

One short word of a `Badges` widget.

## ag_ui_kit.Badges

Bases: `Model`

Short words side by side, such as the states or the tags of an order.

## ag_ui_kit.BarChart

Bases: `SeriesChart`

Numbers as bars, to compare a few things with each other.

### from_records

```python
from_records(
    records,
    *,
    labels,
    series,
    title=None,
    unit=None,
    text=None,
    **settings,
)
```

Build the chart from a list of dictionaries, such as a tool's result.

Parameters:

| Name       | Type                          | Description                                                             | Default                                                         |
| ---------- | ----------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------- |
| `records`  | `Iterable[Mapping[str, Any]]` | One dictionary for each label.                                          | *required*                                                      |
| `labels`   | `str`                         | The key that holds the label.                                           | *required*                                                      |
| `series`   | `Mapping[str, str]`           | The keys that hold the numbers, in order, with the name of each series. | *required*                                                      |
| `title`    | \`str                         | None\`                                                                  | A line above the chart.                                         |
| `unit`     | \`str                         | None\`                                                                  | Unit of the numbers.                                            |
| `text`     | \`str                         | None\`                                                                  | What the chart shows, for a screen reader and for the terminal. |
| `settings` | `Any`                         | The other fields of the chart, such as stacked.                         | `{}`                                                            |

Returns:

| Type   | Description                                                   |
| ------ | ------------------------------------------------------------- |
| `Self` | The chart. A key that a record lacks, None and NaN are a gap. |

Raises:

| Type         | Description                          |
| ------------ | ------------------------------------ |
| `ValueError` | A value of a series is not a number. |

## ag_ui_kit.Button

Bases: `Model`

A button that starts an action.

## ag_ui_kit.Checkbox

Bases: `Box`

One box to tick, such as a consent, or a switch.

### answer

```python
answer(given)
```

Return whether the box is ticked.

Parameters:

| Name    | Type  | Description           | Default    |
| ------- | ----- | --------------------- | ---------- |
| `given` | `Any` | The state of the box. | *required* |

Returns:

| Type        | Description                                          |
| ----------- | ---------------------------------------------------- |
| `JsonValue` | True or False. With required, only True can be sent. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Code

Bases: `Model`

Code, a file or the changes of one, with the colours of its language.

## ag_ui_kit.Collapsible

Bases: `Group`

A part of a card that the user opens and closes.

### groups

```python
groups()
```

List the widgets of the part.

Returns:

| Type                      | Description                     |
| ------------------------- | ------------------------------- |
| \`list\[tuple\[tuple\[str | int, ...\], Sequence[Any]\]\]\` |

## ag_ui_kit.Columns

Bases: `Group`

Widgets side by side, which stand below each other where there is no room.

### groups

```python
groups()
```

List the widgets of each column.

Returns:

| Type                      | Description                     |
| ------------------------- | ------------------------------- |
| \`list\[tuple\[tuple\[str | int, ...\], Sequence[Any]\]\]\` |

## ag_ui_kit.CustomWidget

Bases: `Model`

The base of a custom widget, which a card checks, holds and sends as any other.

Its type holds a point, so that it is never the name of a later widget of ag-ui-kit. Register a function that draws it with `ComponentRegistry.widget` for each channel. A channel without one shows its `text`.

Example

```python
class SeatMap(CustomWidget):
    type: Literal["shop.seat_map"] = "shop.seat_map"
    rows: list[str]

Card(widgets=[SeatMap(rows=["A", "B"], text="Rows A and B are free")])
```

## ag_ui_kit.DateInput

Bases: `Box`

A box that takes a date, or a date with its time.

### answer

```python
answer(given)
```

Return the date as ISO 8601 writes it.

Parameters:

| Name    | Type  | Description                                            | Default    |
| ------- | ----- | ------------------------------------------------------ | ---------- |
| `given` | `Any` | The text in the box. With range, a list of both texts. | *required* |

Returns:

| Type        | Description                                                                |
| ----------- | -------------------------------------------------------------------------- |
| `JsonValue` | The date, such as 2026-12-30, or 2026-12-30T14:30 with time. With range, a |
| `JsonValue` | list of two dates. None for an empty box and for a text that is no date.   |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |
| \`Problem | None\`      |

## ag_ui_kit.Diagram

Bases: `Model`

Boxes with arrows between them, such as the steps of a process.

### lines

```python
lines(signs=None)
```

Write each arrow as a line, for a reader that has no picture.

Parameters:

| Name    | Type                | Description | Default                                             |
| ------- | ------------------- | ----------- | --------------------------------------------------- |
| `signs` | \`Mapping[str, str] | None\`      | What stands before the name of a box, by its style. |

Returns:

| Type        | Description                                                                   |
| ----------- | ----------------------------------------------------------------------------- |
| `list[str]` | Lines such as "Pack → Ship: 95 %", and the name of each box without an arrow. |

## ag_ui_kit.DiagramEdge

Bases: `Model`

One arrow of a `Diagram`.

## ag_ui_kit.DiagramNode

Bases: `Model`

One box of a `Diagram`.

## ag_ui_kit.Divider

Bases: `Model`

A line between two parts of a card.

## ag_ui_kit.Field

Bases: `Model`

One label with its value, as a `Fields` widget holds them.

## ag_ui_kit.Fields

Bases: `Model`

Labels with their values, such as the details of one order.

### from_mapping

```python
from_mapping(values, *, labels=None)
```

Build the widget from a dictionary, such as one record of a tool's result.

Parameters:

| Name     | Type                | Description        | Default                                                                                                |
| -------- | ------------------- | ------------------ | ------------------------------------------------------------------------------------------------------ |
| `values` | `Mapping[str, Any]` | The values by key. | *required*                                                                                             |
| `labels` | \`Mapping[str, str] | None\`             | The keys to show, in order, with the label of each. Without it, every key is shown under its own name. |

Returns:

| Type   | Description                                                                 |
| ------ | --------------------------------------------------------------------------- |
| `Self` | One field for each key shown. A key that values lacks shows an empty value. |

## ag_ui_kit.Gallery

Bases: `Model`

Several pictures in a row, each of which opens large.

## ag_ui_kit.GaugeChart

Bases: `Chart`

One number between two ends, such as how full a warehouse is.

## ag_ui_kit.Header

Bases: `Model`

The title of a card, with an optional line below it.

## ag_ui_kit.HeatmapChart

Bases: `Chart`

A grid whose cells are darker the higher their number is.

## ag_ui_kit.Image

Bases: `Picture`

A picture from the web, or one held in the card itself.

## ag_ui_kit.Input

Bases: `Box`

A box in which the user types text.

### answer

```python
answer(given)
```

Return the text.

Parameters:

| Name    | Type  | Description          | Default    |
| ------- | ----- | -------------------- | ---------- |
| `given` | `Any` | The text in the box. | *required* |

Returns:

| Type        | Description                       |
| ----------- | --------------------------------- |
| `JsonValue` | The text, empty for an empty box. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Limit

Bases: `Model`

A value of a `GaugeChart` from which on it has another meaning.

## ag_ui_kit.LineChart

Bases: `SeriesChart`

Numbers as lines, to show how they change.

### from_records

```python
from_records(
    records,
    *,
    labels,
    series,
    title=None,
    unit=None,
    text=None,
    **settings,
)
```

Build the chart from a list of dictionaries, such as a tool's result.

Parameters:

| Name       | Type                          | Description                                                             | Default                                                         |
| ---------- | ----------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------- |
| `records`  | `Iterable[Mapping[str, Any]]` | One dictionary for each label.                                          | *required*                                                      |
| `labels`   | `str`                         | The key that holds the label.                                           | *required*                                                      |
| `series`   | `Mapping[str, str]`           | The keys that hold the numbers, in order, with the name of each series. | *required*                                                      |
| `title`    | \`str                         | None\`                                                                  | A line above the chart.                                         |
| `unit`     | \`str                         | None\`                                                                  | Unit of the numbers.                                            |
| `text`     | \`str                         | None\`                                                                  | What the chart shows, for a screen reader and for the terminal. |
| `settings` | `Any`                         | The other fields of the chart, such as stacked.                         | `{}`                                                            |

Returns:

| Type   | Description                                                   |
| ------ | ------------------------------------------------------------- |
| `Self` | The chart. A key that a record lacks, None and NaN are a gap. |

Raises:

| Type         | Description                          |
| ------------ | ------------------------------------ |
| `ValueError` | A value of a series is not a number. |

## ag_ui_kit.Link

Bases: `Model`

One entry of a `Links` widget.

## ag_ui_kit.Links

Bases: `Model`

Links to pages, such as the sources of an answer.

## ag_ui_kit.Map

Bases: `Model`

Places on a map, or as a list where the application names no server for maps.

## ag_ui_kit.Markdown

Bases: `Model`

Text with Markdown formatting, such as lists, links, code and formulas.

## ag_ui_kit.Metric

Bases: `Model`

One figure of a `Metrics` widget.

### is_good

```python
is_good
```

Whether the way is the better one, None when the card does not say so.

### way

```python
way
```

Whether the figure rose or fell, by its change or else by its trend.

## ag_ui_kit.Metrics

Bases: `Model`

A few figures side by side, each with its change.

## ag_ui_kit.NumberInput

Bases: `Box`

A box that takes a number.

### answer

```python
answer(given)
```

Return the number that the text writes.

Parameters:

| Name    | Type  | Description                       | Default    |
| ------- | ----- | --------------------------------- | ---------- |
| `given` | `Any` | The text in the box, or a number. | *required* |

Returns:

| Type        | Description                                                         |
| ----------- | ------------------------------------------------------------------- |
| `JsonValue` | The number, None for an empty box and for a text that is no number. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Option

Bases: `Model`

One choice of a `Select` widget.

## ag_ui_kit.PasswordInput

Bases: `Box`

A box whose text is hidden. The chat neither keeps the text nor shows it again.

It has no `value`, because a password never stands in a card.

### answer

```python
answer(given)
```

Return the text.

Parameters:

| Name    | Type  | Description          | Default    |
| ------- | ----- | -------------------- | ---------- |
| `given` | `Any` | The text in the box. | *required* |

Returns:

| Type        | Description                       |
| ----------- | --------------------------------- |
| `JsonValue` | The text, empty for an empty box. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Picture

Bases: `Model`

The fields of a picture, alone or in a `Gallery`.

## ag_ui_kit.PieChart

Bases: `Chart`

The parts of a whole, each with its share.

## ag_ui_kit.Place

Bases: `Model`

One place of a `Map`.

### coordinates

```python
coordinates
```

Both numbers as a map writes them, such as `53.55, 9.99`.

## ag_ui_kit.Point

Bases: `Model`

One point of a `ScatterChart`.

## ag_ui_kit.PointSeries

Bases: `Model`

Points of one kind in a `ScatterChart`.

## ag_ui_kit.Progress

Bases: `Model`

How far one piece of work has come.

## ag_ui_kit.RadarChart

Bases: `SeriesChart`

A few things compared by several numbers, each on an axis of its own.

### from_records

```python
from_records(
    records,
    *,
    labels,
    series,
    title=None,
    unit=None,
    text=None,
    **settings,
)
```

Build the chart from a list of dictionaries, such as a tool's result.

Parameters:

| Name       | Type                          | Description                                                             | Default                                                         |
| ---------- | ----------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------- |
| `records`  | `Iterable[Mapping[str, Any]]` | One dictionary for each label.                                          | *required*                                                      |
| `labels`   | `str`                         | The key that holds the label.                                           | *required*                                                      |
| `series`   | `Mapping[str, str]`           | The keys that hold the numbers, in order, with the name of each series. | *required*                                                      |
| `title`    | \`str                         | None\`                                                                  | A line above the chart.                                         |
| `unit`     | \`str                         | None\`                                                                  | Unit of the numbers.                                            |
| `text`     | \`str                         | None\`                                                                  | What the chart shows, for a screen reader and for the terminal. |
| `settings` | `Any`                         | The other fields of the chart, such as stacked.                         | `{}`                                                            |

Returns:

| Type   | Description                                                   |
| ------ | ------------------------------------------------------------- |
| `Self` | The chart. A key that a record lacks, None and NaN are a gap. |

Raises:

| Type         | Description                          |
| ------------ | ------------------------------------ |
| `ValueError` | A value of a series is not a number. |

## ag_ui_kit.Rating

Bases: `Box`

A row of stars that the user gives.

### answer

```python
answer(given)
```

Return the number of stars.

Parameters:

| Name    | Type  | Description | Default    |
| ------- | ----- | ----------- | ---------- |
| `given` | `Any` | The number. | *required* |

Returns:

| Type        | Description                      |
| ----------- | -------------------------------- |
| `JsonValue` | The number, None without a star. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.ScatterChart

Bases: `Chart`

Points with two numbers each, to show whether one depends on the other.

## ag_ui_kit.Section

Bases: `Model`

A titled paragraph inside a card.

## ag_ui_kit.Select

Bases: `Box`

A list from which the user picks one option, or several.

### is_menu

```python
is_menu
```

Whether the options stand in a menu, by `look` or by what fits `multiple`.

### answer

```python
answer(given)
```

Return the value of the option, or a list of values with `multiple`.

Parameters:

| Name    | Type  | Description                                   | Default    |
| ------- | ----- | --------------------------------------------- | ---------- |
| `given` | `Any` | The value or the values that the user picked. | *required* |

Returns:

| Type        | Description                                                         |
| ----------- | ------------------------------------------------------------------- |
| `JsonValue` | The answer, None when nothing is picked from a list for one option. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Series

Bases: `Model`

One row of numbers in a chart, such as the waits of one day.

## ag_ui_kit.Slider

Bases: `Box`

A number, or a range of numbers, that the user sets by moving a handle.

### answer

```python
answer(given)
```

Return the number, or both ends with `range`.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | A number or its text. With range, a list of two of them. | *required* |

Returns:

| Type        | Description                                   |
| ----------- | --------------------------------------------- |
| `JsonValue` | The answer, None before the user has set one. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |
| \`Problem | None\`      |

## ag_ui_kit.Tab

Bases: `Model`

One tab of a `Tabs` widget.

## ag_ui_kit.Table

Bases: `Model`

Rows of values under named columns.

### from_records

```python
from_records(
    records,
    *,
    columns=None,
    caption=None,
    badges=None,
    page_size=None,
)
```

Build the table from a list of dictionaries, such as a tool's result.

Parameters:

| Name        | Type                          | Description                  | Default                                                                                                                          |
| ----------- | ----------------------------- | ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `records`   | `Iterable[Mapping[str, Any]]` | One dictionary for each row. | *required*                                                                                                                       |
| `columns`   | \`Mapping[str, str]           | None\`                       | The keys to show, in order, with the name of each column. Without it, every key of the first record is shown under its own name. |
| `caption`   | \`str                         | None\`                       | A line that says what the table holds.                                                                                           |
| `badges`    | \`Mapping[str, BadgeStyle]    | None\`                       | Texts of cells to show as a badge, each with the meaning of its colour.                                                          |
| `page_size` | \`int                         | None\`                       | How many rows to show at once. Without it, all of them.                                                                          |

Returns:

| Type   | Description                                                                    |
| ------ | ------------------------------------------------------------------------------ |
| `Self` | The table. A key that a record lacks gives an empty value, and a value that is |
| `Self` | not text, a number or a truth value is shown as its text.                      |

Raises:

| Type         | Description                                                       |
| ------------ | ----------------------------------------------------------------- |
| `ValueError` | columns is missing and there is no record to read the names from. |

### is_numeric

```python
is_numeric(column)
```

Tell whether a channel aligns a column at the right, so that numbers compare.

Parameters:

| Name     | Type  | Description                     | Default    |
| -------- | ----- | ------------------------------- | ---------- |
| `column` | `int` | Position of the column, from 0. | *required* |

Returns:

| Type   | Description                                                                   |
| ------ | ----------------------------------------------------------------------------- |
| `bool` | True when each value of the column is a number or empty, and one is a number. |
| `bool` | The first column names the row, so it is never one of them.                   |

## ag_ui_kit.Tabs

Bases: `Group`

Parts of a card of which the user sees one at a time.

### groups

```python
groups()
```

List the widgets of each tab.

Returns:

| Type                      | Description                     |
| ------------------------- | ------------------------------- |
| \`list\[tuple\[tuple\[str | int, ...\], Sequence[Any]\]\]\` |

## ag_ui_kit.TagsInput

Bases: `Box`

A box that takes several words, such as the tags of an order.

### answer

```python
answer(given)
```

Return the words.

Parameters:

| Name    | Type  | Description                                                         | Default    |
| ------- | ----- | ------------------------------------------------------------------- | ---------- |
| `given` | `Any` | The words as a list, or as a text with a comma between two of them. | *required* |

Returns:

| Type        | Description               |
| ----------- | ------------------------- |
| `JsonValue` | Each word once, in order. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Task

Bases: `Model`

One step of a `Tasks` widget.

## ag_ui_kit.Tasks

Bases: `Model`

The steps of a piece of work, each with its status.

## ag_ui_kit.Text

Bases: `Model`

A line or a paragraph of plain text.

## ag_ui_kit.TimeInput

Bases: `Box`

A box that takes a time of the day.

### answer

```python
answer(given)
```

Return the time with its hours and minutes.

Parameters:

| Name    | Type  | Description          | Default    |
| ------- | ----- | -------------------- | ---------- |
| `given` | `Any` | The text in the box. | *required* |

Returns:

| Type        | Description                                                                    |
| ----------- | ------------------------------------------------------------------------------ |
| `JsonValue` | The time, such as 14:30. None for an empty box and for a text that is no time. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Timeline

Bases: `Model`

What happened one after the other, such as the way of an order.

## ag_ui_kit.TimelineEvent

Bases: `Model`

One event of a `Timeline`.

## ag_ui_kit.Tree

Bases: `Model`

Entries with others below them, such as folders, that open and close.

### from_value

```python
from_value(value, *, label='value')
```

Build the tree from JSON data, such as a nested result of a tool.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `value` | `Any` | Dictionaries, lists and single values inside each other. | *required* |
| `label` | `str` | Name of the entry at the top.                            | `'value'`  |

Returns:

| Type   | Description                                                                    |
| ------ | ------------------------------------------------------------------------------ |
| `Self` | The tree. Its first level is open. A key is the name of an entry, and an entry |
| `Self` | of a list has its number.                                                      |

## ag_ui_kit.TreeNode

Bases: `Model`

One entry of a `Tree`, with the entries below it.

## ag_ui_kit.Video

Bases: `Model`

A video from the web, which loads when the user starts it.
