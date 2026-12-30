# Widgets

A card is a list of widgets. This page shows each widget with its fields, the Python code of an example and the same example as JSON.

## Text

A line or a paragraph of plain text.

| Field | Type | Default | Description |
|---|---|---|---|
| `text` | `str` | required | The text, shown exactly as written |
| `style` | `str` | `"normal"` | Colour of the text by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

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

## Markdown

Text with Markdown formatting, such as lists, links, code and formulas.

| Field | Type | Default | Description |
|---|---|---|---|
| `text` | `str` | required | The Markdown source; HTML in it is not run. A formula in LaTeX stands between dollar signs, such as $\frac{a}{b}$ |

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

## Header

The title of a card, with an optional line below it.

| Field | Type | Default | Description |
|---|---|---|---|
| `text` | `str` | required | The title |
| `subtitle` | `str or None` | `None` | A smaller line below the title |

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

## Section

A titled paragraph inside a card.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str` | required | Title of the section |
| `text` | `str` | `""` | Plain text of the section, below its title |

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

## Fields

Labels with their values, such as the details of one order.

| Field | Type | Default | Description |
|---|---|---|---|
| `fields` | `list[Field]` | required | The labels and values, in order |

**`Field`:** One label with its value, as a `Fields` widget holds them.

| Field | Type | Default | Description |
|---|---|---|---|
| `label` | `str` | required | Name of the value |
| `value` | `str` | required | The value as text |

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

## Alert

A message that stands out, such as a warning before a step that cannot be undone.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str` | required | The message in a few words |
| `text` | `str` | `""` | Plain text below the title |
| `style` | `str` | `"info"` | Colour and sign of the message by its meaning: `info`, `success`, `warning`, `danger` |

```python
Alert(
    title="Two orders are late",
    text="Order 1042 has waited since Monday.",
    style="warning",
)
```

```json
{
  "type": "alert",
  "title": "Two orders are late",
  "text": "Order 1042 has waited since Monday.",
  "style": "warning"
}
```

## Badges

Short words side by side, such as the states or the tags of an order.

| Field | Type | Default | Description |
|---|---|---|---|
| `items` | `list[Badge]` | required | The badges, in order |

**`Badge`:** One short word of a `Badges` widget.

| Field | Type | Default | Description |
|---|---|---|---|
| `text` | `str` | required | The word or words |
| `style` | `str` | `"muted"` | Colour of the badge by its meaning: `muted`, `info`, `success`, `warning`, `danger` |

```python
Badges(
    items=[
        Badge(
            text="Late",
            style="danger",
        ),
        Badge(
            text="Paid",
            style="success",
        ),
        Badge(
            text="Gift",
        ),
    ],
)
```

```json
{
  "type": "badges",
  "items": [
    {
      "text": "Late",
      "style": "danger"
    },
    {
      "text": "Paid",
      "style": "success"
    },
    {
      "text": "Gift"
    }
  ]
}
```

## Code

Code, a file or the changes of one, with the colours of its language.

| Field | Type | Default | Description |
|---|---|---|---|
| `text` | `str` | required | The code, shown exactly as written |
| `language` | `str` | `""` | Language of the code, such as python, or diff for lines that start with + and - |
| `title` | `str or None` | `None` | A line above the code, such as the name of the file |

```python
Code(
    text=" packers:\n-  count: 2\n+  count: 3",
    language="diff",
    title="model.yaml",
)
```

```json
{
  "type": "code",
  "title": "model.yaml",
  "language": "diff",
  "text": " packers:\n-  count: 2\n+  count: 3"
}
```

## BarChart

Numbers as bars, to compare a few things with each other.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str or None` | `None` | A line above the chart |
| `unit` | `str or None` | `None` | Unit of the numbers, such as min |
| `text` | `str or None` | `None` | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `labels` | `list[str]` | required | Names of the points, from left to right |
| `series` | `list[Series]` | required | The rows of numbers, each with one value for each label |
| `stacked` | `bool` | `False` | Whether the series stand on top of each other, for the sum of them |
| `horizontal` | `bool` | `False` | Whether the bars go from left to right, which leaves room for long labels. The bars of a terminal always do |

**`Series`:** One row of numbers in a chart, such as the waits of one day.

| Field | Type | Default | Description |
|---|---|---|---|
| `name` | `str` | required | Name of the series, for the legend |
| `values` | `list[int or float or None]` | required | One number for each label. None is a gap, never a zero |

```python
BarChart(
    title="Wait for a packer",
    unit="min",
    labels=["Mon", "Tue", "Wed", "Thu"],
    series=[
        Series(
            name="This week",
            values=[12, 18, None, 9],
        ),
        Series(
            name="Last week",
            values=[10, 11, 14, 12],
        ),
    ],
)
```

```json
{
  "type": "bar_chart",
  "title": "Wait for a packer",
  "unit": "min",
  "labels": [
    "Mon",
    "Tue",
    "Wed",
    "Thu"
  ],
  "series": [
    {
      "name": "This week",
      "values": [
        12,
        18,
        null,
        9
      ]
    },
    {
      "name": "Last week",
      "values": [
        10,
        11,
        14,
        12
      ]
    }
  ]
}
```

## LineChart

Numbers as lines, to show how they change.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str or None` | `None` | A line above the chart |
| `unit` | `str or None` | `None` | Unit of the numbers, such as min |
| `text` | `str or None` | `None` | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `labels` | `list[str]` | required | Names of the points, from left to right |
| `series` | `list[Series]` | required | The rows of numbers, each with one value for each label |
| `stacked` | `bool` | `False` | Whether the series stand on top of each other, for the sum of them |
| `area` | `bool` | `False` | Whether the area below each line is filled |

**`Series`:** One row of numbers in a chart, such as the waits of one day.

| Field | Type | Default | Description |
|---|---|---|---|
| `name` | `str` | required | Name of the series, for the legend |
| `values` | `list[int or float or None]` | required | One number for each label. None is a gap, never a zero |

```python
LineChart(
    title="Orders by hour",
    text="The orders grow from 14 at nine to 35 at one.",
    labels=["09:00", "10:00", "11:00", "12:00", "13:00"],
    series=[
        Series(
            name="Orders",
            values=[14, 22, 31, 27, 35],
        ),
    ],
)
```

```json
{
  "type": "line_chart",
  "title": "Orders by hour",
  "labels": [
    "09:00",
    "10:00",
    "11:00",
    "12:00",
    "13:00"
  ],
  "series": [
    {
      "name": "Orders",
      "values": [
        14,
        22,
        31,
        27,
        35
      ]
    }
  ],
  "text": "The orders grow from 14 at nine to 35 at one."
}
```

## PieChart

The parts of a whole, each with its share.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str or None` | `None` | A line above the chart |
| `unit` | `str or None` | `None` | Unit of the numbers, such as min |
| `text` | `str or None` | `None` | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `labels` | `list[str]` | required | Names of the parts, in order |
| `values` | `list[int or float or None]` | required | One number for each label. None leaves the part out |
| `ring` | `bool` | `True` | Whether the middle of the pie is empty. A terminal shows bars |

```python
PieChart(
    title="Reasons for a return",
    unit="orders",
    labels=["Damaged", "Too late", "Wrong size"],
    values=[12, 7, 21],
)
```

```json
{
  "type": "pie_chart",
  "title": "Reasons for a return",
  "unit": "orders",
  "labels": [
    "Damaged",
    "Too late",
    "Wrong size"
  ],
  "values": [
    12,
    7,
    21
  ]
}
```

## ScatterChart

Points with two numbers each, to show whether one depends on the other.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str or None` | `None` | A line above the chart |
| `unit` | `str or None` | `None` | Unit of the numbers, such as min |
| `text` | `str or None` | `None` | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `series` | `list[PointSeries]` | required | The points, one list for each kind |
| `x_label` | `str or None` | `None` | What the numbers from left to right are |
| `y_label` | `str or None` | `None` | What the numbers from bottom to top are, which `unit` belongs to |

**`PointSeries`:** Points of one kind in a `ScatterChart`.

| Field | Type | Default | Description |
|---|---|---|---|
| `name` | `str` | required | Name of the series, for the legend |
| `points` | `list[Point]` | required | The points, in any order |

**`Point`:** One point of a `ScatterChart`.

| Field | Type | Default | Description |
|---|---|---|---|
| `x` | `int or float` | required | Place from left to right |
| `y` | `int or float` | required | Place from bottom to top |

```python
ScatterChart(
    title="Weight and price",
    unit="USD",
    series=[
        PointSeries(
            name="Parcels",
            points=[
                Point(
                    x=1,
                    y=4,
                ),
                Point(
                    x=2.5,
                    y=6,
                ),
                Point(
                    x=8,
                    y=11,
                ),
            ],
        ),
    ],
    x_label="Weight in kg",
    y_label="Price",
)
```

```json
{
  "type": "scatter_chart",
  "title": "Weight and price",
  "x_label": "Weight in kg",
  "y_label": "Price",
  "unit": "USD",
  "series": [
    {
      "name": "Parcels",
      "points": [
        {
          "x": 1,
          "y": 4
        },
        {
          "x": 2.5,
          "y": 6
        },
        {
          "x": 8,
          "y": 11
        }
      ]
    }
  ]
}
```

## RadarChart

A few things compared by several numbers, each on an axis of its own.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str or None` | `None` | A line above the chart |
| `unit` | `str or None` | `None` | Unit of the numbers, such as min |
| `text` | `str or None` | `None` | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `labels` | `list[str]` | required | Names of the points, from left to right |
| `series` | `list[Series]` | required | The rows of numbers, each with one value for each label |
| `max` | `int or float or None` | `None` | Number at the end of every axis. Without it, the largest value |

**`Series`:** One row of numbers in a chart, such as the waits of one day.

| Field | Type | Default | Description |
|---|---|---|---|
| `name` | `str` | required | Name of the series, for the legend |
| `values` | `list[int or float or None]` | required | One number for each label. None is a gap, never a zero |

```python
RadarChart(
    title="Two carriers",
    labels=["Price", "Speed", "Care", "Reach"],
    series=[
        Series(
            name="North Post",
            values=[4, 3, 5, 2],
        ),
        Series(
            name="Quick Van",
            values=[2, 5, 3, 4],
        ),
    ],
    max=5,
)
```

```json
{
  "type": "radar_chart",
  "title": "Two carriers",
  "labels": [
    "Price",
    "Speed",
    "Care",
    "Reach"
  ],
  "series": [
    {
      "name": "North Post",
      "values": [
        4,
        3,
        5,
        2
      ]
    },
    {
      "name": "Quick Van",
      "values": [
        2,
        5,
        3,
        4
      ]
    }
  ],
  "max": 5
}
```

## GaugeChart

One number between two ends, such as how full a warehouse is.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str or None` | `None` | A line above the chart |
| `unit` | `str or None` | `None` | Unit of the numbers, such as min |
| `text` | `str or None` | `None` | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `value` | `int or float or None` | required | The number. None shows an empty gauge |
| `min` | `int or float` | `0` | Number at the start |
| `max` | `int or float` | `100` | Number at the end |
| `label` | `str or None` | `None` | What the number is, below it |
| `limits` | `list[Limit]` | `[]` | Values from which on the colour changes, from the lowest up |

**`Limit`:** A value of a `GaugeChart` from which on it has another meaning.

| Field | Type | Default | Description |
|---|---|---|---|
| `value` | `int or float` | required | Where the meaning starts |
| `style` | `str` | required | Colour from there on by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

```python
GaugeChart(
    title="Warehouse",
    unit="%",
    value=82,
    label="Shelves in use",
    limits=[
        Limit(
            value=75,
            style="warning",
        ),
        Limit(
            value=90,
            style="danger",
        ),
    ],
)
```

```json
{
  "type": "gauge_chart",
  "title": "Warehouse",
  "label": "Shelves in use",
  "value": 82,
  "unit": "%",
  "limits": [
    {
      "value": 75,
      "style": "warning"
    },
    {
      "value": 90,
      "style": "danger"
    }
  ]
}
```

## HeatmapChart

A grid whose cells are darker the higher their number is.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str or None` | `None` | A line above the chart |
| `unit` | `str or None` | `None` | Unit of the numbers, such as min |
| `text` | `str or None` | `None` | What the chart shows, for a screen reader and as a line below the chart in the terminal |
| `columns` | `list[str]` | required | Names of the columns, from left to right |
| `rows` | `list[str]` | required | Names of the rows, from top to bottom |
| `values` | `list[list[int or float or None]]` | required | One list for each row, with one number for each column. None is an empty cell |

```python
HeatmapChart(
    title="Orders by day and hour",
    columns=["09:00", "12:00", "15:00"],
    rows=["Mon", "Tue"],
    values=[[4, 18, 9], [6, None, 12]],
)
```

```json
{
  "type": "heatmap_chart",
  "title": "Orders by day and hour",
  "columns": [
    "09:00",
    "12:00",
    "15:00"
  ],
  "rows": [
    "Mon",
    "Tue"
  ],
  "values": [
    [
      4,
      18,
      9
    ],
    [
      6,
      null,
      12
    ]
  ]
}
```

## Table

Rows of values under named columns.

| Field | Type | Default | Description |
|---|---|---|---|
| `columns` | `list[str]` | required | Names of the columns, in order |
| `rows` | `list[list[str or int or float or bool or None]]` | required | The rows, each with one value for each column |
| `caption` | `str or None` | `None` | A line that says what the table holds |
| `badges` | `dict[str, str]` | `{}` | Texts of cells to show as a badge, such as a status, each with the meaning of its colour: muted, info, success, warning or danger |
| `page_size` | `int or None` | `None` | How many rows to show at once, with buttons for the other pages. Without it, all of them |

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

## Metrics

A few figures side by side, each with its change.

| Field | Type | Default | Description |
|---|---|---|---|
| `items` | `list[Metric]` | required | The figures, in order |

**`Metric`:** One figure of a `Metrics` widget.

| Field | Type | Default | Description |
|---|---|---|---|
| `label` | `str` | required | What the figure is |
| `value` | `str or int or float or None` | required | The figure, as a number or as a text. None shows a dash |
| `unit` | `str or None` | `None` | Unit of the figure, such as min |
| `change` | `str or int or float or None` | `None` | How the figure changed, such as 3 or -12 %. A minus at the start is a fall |
| `better` | `str or None` | `None` | Whether a rise or a fall is good, which gives the change and the trend their colour: `up`, `down` |
| `trend` | `list[int or float or None]` | `[]` | Earlier numbers up to now, which make a small line. None is a gap |

```python
Metrics(
    items=[
        Metric(
            label="Orders",
            value=1284,
            change="+12 %",
            better="up",
            trend=[980, 1010, 1130, 1284],
        ),
        Metric(
            label="Wait for a packer",
            value=9.5,
            unit="min",
            change=-2.5,
            better="down",
        ),
    ],
)
```

```json
{
  "type": "metrics",
  "items": [
    {
      "label": "Orders",
      "value": 1284,
      "change": "+12 %",
      "better": "up",
      "trend": [
        980,
        1010,
        1130,
        1284
      ]
    },
    {
      "label": "Wait for a packer",
      "value": 9.5,
      "unit": "min",
      "change": -2.5,
      "better": "down"
    }
  ]
}
```

## Progress

How far one piece of work has come.

| Field | Type | Default | Description |
|---|---|---|---|
| `label` | `str` | required | What the work is |
| `value` | `int or float` | required | How much of it is done |
| `max` | `int or float` | `100` | How much there is to do |
| `text` | `str or None` | `None` | What stands beside the label. Without it, the share in percent |
| `style` | `str` | `"normal"` | Colour of the bar by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

```python
Progress(
    label="Import of the orders",
    value=340,
    max=500,
    text="340 of 500 orders",
)
```

```json
{
  "type": "progress",
  "label": "Import of the orders",
  "value": 340,
  "max": 500,
  "text": "340 of 500 orders"
}
```

## Tasks

The steps of a piece of work, each with its status.

| Field | Type | Default | Description |
|---|---|---|---|
| `items` | `list[Task]` | required | The steps, in order |

**`Task`:** One step of a `Tasks` widget.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str` | required | What is to do |
| `status` | `str` | `"waiting"` | How far the step has come: `waiting`, `running`, `done`, `failed`, `skipped` |
| `text` | `str or None` | `None` | A smaller line below, such as the reason of a fault |

```python
Tasks(
    items=[
        Task(
            title="Start Kafka",
            status="done",
        ),
        Task(
            title="Start Flink",
            status="running",
            text="Waits for its port",
        ),
        Task(
            title="Send the orders",
        ),
    ],
)
```

```json
{
  "type": "tasks",
  "items": [
    {
      "title": "Start Kafka",
      "status": "done"
    },
    {
      "title": "Start Flink",
      "status": "running",
      "text": "Waits for its port"
    },
    {
      "title": "Send the orders"
    }
  ]
}
```

## Timeline

What happened one after the other, such as the way of an order.

| Field | Type | Default | Description |
|---|---|---|---|
| `events` | `list[TimelineEvent]` | required | The events, with the first one at the top |

**`TimelineEvent`:** One event of a `Timeline`.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str` | required | What happened |
| `time` | `str or None` | `None` | When it happened, as the user reads it |
| `text` | `str or None` | `None` | Plain text below the title |
| `style` | `str` | `"normal"` | Colour of the event by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

```python
Timeline(
    events=[
        TimelineEvent(
            title="Order received",
            time="Mon 09:12",
        ),
        TimelineEvent(
            title="Packed",
            time="Mon 15:40",
            text="By Ann Lee",
        ),
        TimelineEvent(
            title="Late",
            time="Wed 08:05",
            style="warning",
        ),
    ],
)
```

```json
{
  "type": "timeline",
  "events": [
    {
      "time": "Mon 09:12",
      "title": "Order received"
    },
    {
      "time": "Mon 15:40",
      "title": "Packed",
      "text": "By Ann Lee"
    },
    {
      "time": "Wed 08:05",
      "title": "Late",
      "style": "warning"
    }
  ]
}
```

## Tree

Entries with others below them, such as folders, that open and close.

| Field | Type | Default | Description |
|---|---|---|---|
| `nodes` | `list[TreeNode]` | required | The entries at the top, in order |

**`TreeNode`:** One entry of a `Tree`, with the entries below it.

| Field | Type | Default | Description |
|---|---|---|---|
| `label` | `str` | required | Name of the entry |
| `value` | `str or int or float or bool or None` | `None` | What stands beside the name, such as a size |
| `open` | `bool` | `False` | Whether the entries below it are shown at first |
| `nodes` | `list[TreeNode]` | `[]` | The entries below it, in order |

```python
Tree(
    nodes=[
        TreeNode(
            label="orders",
            open=True,
            nodes=[
                TreeNode(
                    label="2026-12-29.csv",
                    value="14 rows",
                ),
                TreeNode(
                    label="2026-12-30.csv",
                    value="9 rows",
                ),
            ],
        ),
        TreeNode(
            label="README.md",
        ),
    ],
)
```

```json
{
  "type": "tree",
  "nodes": [
    {
      "label": "orders",
      "open": true,
      "nodes": [
        {
          "label": "2026-12-29.csv",
          "value": "14 rows"
        },
        {
          "label": "2026-12-30.csv",
          "value": "9 rows"
        }
      ]
    },
    {
      "label": "README.md"
    }
  ]
}
```

## Diagram

Boxes with arrows between them, such as the steps of a process.

| Field | Type | Default | Description |
|---|---|---|---|
| `nodes` | `list[DiagramNode]` | required | The boxes |
| `edges` | `list[DiagramEdge]` | `[]` | The arrows between the boxes |
| `direction` | `str` | `"right"` | Where the arrows lead: `right`, `down` |

**`DiagramNode`:** One box of a `Diagram`.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name that the edges use, unique in the diagram |
| `label` | `str or None` | `None` | Text in the box. Without it, the id |
| `style` | `str` | `"normal"` | Colour of the box by its meaning: `normal`, `muted`, `info`, `success`, `warning`, `danger` |

**`DiagramEdge`:** One arrow of a `Diagram`.

| Field | Type | Default | Description |
|---|---|---|---|
| `source` | `str` | required | The id of the box where the arrow starts |
| `target` | `str` | required | The id of the box where it ends |
| `label` | `str or None` | `None` | Text on the arrow |

```python
Diagram(
    nodes=[
        DiagramNode(
            id="pick",
            label="Pick",
        ),
        DiagramNode(
            id="pack",
            label="Pack",
            style="warning",
        ),
        DiagramNode(
            id="ship",
            label="Ship",
        ),
    ],
    edges=[
        DiagramEdge(
            source="pick",
            target="pack",
        ),
        DiagramEdge(
            source="pack",
            target="ship",
            label="95 %",
        ),
    ],
)
```

```json
{
  "type": "diagram",
  "nodes": [
    {
      "id": "pick",
      "label": "Pick"
    },
    {
      "id": "pack",
      "label": "Pack",
      "style": "warning"
    },
    {
      "id": "ship",
      "label": "Ship"
    }
  ],
  "edges": [
    {
      "source": "pick",
      "target": "pack"
    },
    {
      "source": "pack",
      "target": "ship",
      "label": "95 %"
    }
  ]
}
```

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

## Columns

Widgets side by side, which stand below each other where there is no room.

| Field | Type | Default | Description |
|---|---|---|---|
| `columns` | `list[list[Widget]]` | required | The widgets of each column, from left to right |
| `widths` | `list[int or float] or None` | `None` | Share of the width for each column, such as 1 and 2. Without it, all are equal |

```python
Columns(
    columns=[
        [
            Section(
                title="From",
                text="Warehouse North",
            ),
        ],
        [
            Section(
                title="To",
                text="Ann Lee, Bremen",
            ),
        ],
    ],
    widths=[1, 2],
)
```

```json
{
  "type": "columns",
  "columns": [
    [
      {
        "type": "section",
        "title": "From",
        "text": "Warehouse North"
      }
    ],
    [
      {
        "type": "section",
        "title": "To",
        "text": "Ann Lee, Bremen"
      }
    ]
  ],
  "widths": [
    1,
    2
  ]
}
```

## Carousel

Small cards in a row that moves sideways, such as products to choose from.

| Field | Type | Default | Description |
|---|---|---|---|
| `slides` | `list[list[Widget]]` | required | The widgets of each small card, from left to right |

```python
Carousel(
    slides=[
        [
            Section(
                title="Linen shirt",
                text="$52.00",
            ),
            Button(
                id="shirt",
                label="Choose the shirt",
            ),
        ],
        [
            Section(
                title="Wool scarf",
                text="$48.00",
            ),
            Button(
                id="scarf",
                label="Choose the scarf",
            ),
        ],
    ],
)
```

```json
{
  "type": "carousel",
  "slides": [
    [
      {
        "type": "section",
        "title": "Linen shirt",
        "text": "$52.00"
      },
      {
        "type": "button",
        "id": "shirt",
        "label": "Choose the shirt"
      }
    ],
    [
      {
        "type": "section",
        "title": "Wool scarf",
        "text": "$48.00"
      },
      {
        "type": "button",
        "id": "scarf",
        "label": "Choose the scarf"
      }
    ]
  ]
}
```

## Tabs

Parts of a card of which the user sees one at a time.

| Field | Type | Default | Description |
|---|---|---|---|
| `tabs` | `list[Tab]` | required | The tabs, of which the first is open at first |

**`Tab`:** One tab of a `Tabs` widget.

| Field | Type | Default | Description |
|---|---|---|---|
| `label` | `str` | required | Text of the tab |
| `widgets` | `list[Widget]` | required | The widgets that the tab shows, from top to bottom |

```python
Tabs(
    tabs=[
        Tab(
            label="Order",
            widgets=[
                Fields(
                    fields=[
                        Field(
                            label="Order",
                            value="1042",
                        ),
                    ],
                ),
            ],
        ),
        Tab(
            label="Customer",
            widgets=[
                Text(
                    text="Ann Lee, Bremen",
                ),
            ],
        ),
    ],
)
```

```json
{
  "type": "tabs",
  "tabs": [
    {
      "label": "Order",
      "widgets": [
        {
          "type": "fields",
          "fields": [
            {
              "label": "Order",
              "value": "1042"
            }
          ]
        }
      ]
    },
    {
      "label": "Customer",
      "widgets": [
        {
          "type": "text",
          "text": "Ann Lee, Bremen"
        }
      ]
    }
  ]
}
```

## Collapsible

A part of a card that the user opens and closes.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str` | required | The line that opens and closes the part |
| `widgets` | `list[Widget]` | required | The widgets of the part, from top to bottom |
| `open` | `bool` | `False` | Whether the part is open at first |

```python
Collapsible(
    title="How this was worked out",
    widgets=[
        Text(
            text="The wait is the mean of the last 200 orders.",
        ),
    ],
)
```

```json
{
  "type": "collapsible",
  "title": "How this was worked out",
  "widgets": [
    {
      "type": "text",
      "text": "The wait is the mean of the last 200 orders."
    }
  ]
}
```

## Actions

Buttons, lists and boxes side by side. A click on a button carries the answers of every list and box of the same card.

| Field | Type | Default | Description |
|---|---|---|---|
| `items` | `list[Button or Select or Input or NumberInput or DateInput or TimeInput or PasswordInput or TagsInput or Checkbox or Slider or Rating]` | required | The buttons, lists and boxes, in order |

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

## Button

A button that starts an action.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the button, unique in its card |
| `label` | `str` | required | Text on the button |
| `style` | `str` | `"default"` | Weight of the button: `default`, `primary`, `danger` |
| `value` | `any JSON value` | `None` | What a click carries. Without a handler for the button, it is sent as the user's message, or the label when there is no value |
| `checks` | `bool` | `True` | Whether a click sends nothing while a box of the card lacks its answer or has a wrong one. Turn it off for a button such as Cancel |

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

## Select

A list from which the user picks one option, or several.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `options` | `list[Option]` | required | The options, in order |
| `value` | `str or list[str] or None` | `None` | Value of the option picked at first, or a list of values with `multiple` |
| `multiple` | `bool` | `False` | Whether the user may pick several options, or none. The answer is then a list of values |
| `look` | `str or None` | `None` | Whether the options stand in a menu that opens, or in a list below each other. Without it, a menu for one option and a list for several: `menu`, `list` |
| `search` | `bool` | `False` | Whether the user can type to find an option, for a long list |

**`Option`:** One choice of a `Select` widget.

| Field | Type | Default | Description |
|---|---|---|---|
| `label` | `str` | required | Text the user sees |
| `value` | `str` | required | Value the agent or the handler receives |
| `text` | `str or None` | `None` | A smaller line that explains the option |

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

## Input

A box in which the user types text.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `value` | `str` | `""` | Text in the box at first |
| `placeholder` | `str` | `""` | Grey text shown while the box is empty |
| `multiline` | `bool` | `False` | Whether the box takes several lines |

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

## NumberInput

A box that takes a number.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `value` | `int or float or None` | `None` | Number in the box at first |
| `min` | `int or float or None` | `None` | The lowest number the box takes |
| `max` | `int or float or None` | `None` | The highest number the box takes |
| `step` | `int or float or None` | `None` | Distance between two numbers that the box takes, such as 0.5, counted from `min` or 0. Without it, any number |
| `unit` | `str or None` | `None` | Unit of the number, such as kg |

```python
NumberInput(
    id="parcels",
    label="Number of parcels",
    value=2,
)
```

```json
{
  "type": "number_input",
  "id": "parcels",
  "label": "Number of parcels",
  "value": 2
}
```

## DateInput

A box that takes a date, or a date with its time.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `value` | `str or list[str] or None` | `None` | Date in the box at first, such as 2026-12-30, or 2026-12-30T14:30 with `time`. With `range`, a list of the first and the last one |
| `time` | `bool` | `False` | Whether the box takes the time of the day too |
| `min` | `str or None` | `None` | The earliest date, in the form of `value` |
| `max` | `str or None` | `None` | The latest date, in the form of `value` |
| `range` | `bool` | `False` | Whether the user gives a first and a last date. The answer is then a list of both |

```python
DateInput(
    id="delivery",
    label="Day of the delivery",
    value="2026-12-30",
    min=None,
    max=None,
)
```

```json
{
  "type": "date_input",
  "id": "delivery",
  "label": "Day of the delivery",
  "value": "2026-12-30"
}
```

## TimeInput

A box that takes a time of the day.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `value` | `str or None` | `None` | Time in the box at first, such as 14:30 |
| `min` | `str or None` | `None` | The earliest time, such as 08:00 |
| `max` | `str or None` | `None` | The latest time, such as 18:00 |

```python
TimeInput(
    id="pickup",
    label="Time of the pickup",
    value="14:30",
)
```

```json
{
  "type": "time_input",
  "id": "pickup",
  "label": "Time of the pickup",
  "value": "14:30"
}
```

## PasswordInput

A box whose text is hidden. The chat neither keeps the text nor shows it again. It has no `value`, because a password never stands in a card.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `placeholder` | `str` | `""` | Grey text shown while the box is empty |

```python
PasswordInput(
    id="code",
    label="Code of the voucher",
    placeholder="8 letters",
)
```

```json
{
  "type": "password_input",
  "id": "code",
  "label": "Code of the voucher",
  "placeholder": "8 letters"
}
```

## TagsInput

A box that takes several words, such as the tags of an order.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `value` | `list[str]` | `[]` | The words in the box at first |
| `placeholder` | `str` | `""` | Grey text shown while the box is empty |

```python
TagsInput(
    id="tags",
    label="Tags of the order",
    value=["fragile", "gift"],
    placeholder="Add a tag",
)
```

```json
{
  "type": "tags_input",
  "id": "tags",
  "label": "Tags of the order",
  "value": [
    "fragile",
    "gift"
  ],
  "placeholder": "Add a tag"
}
```

## Checkbox

One box to tick, such as a consent, or a switch.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `text` | `str or None` | `None` | What the user agrees to, below the label |
| `value` | `bool` | `False` | Whether the box is ticked at first |
| `look` | `str` | `"box"` | Whether it is drawn as a box or as a switch: `box`, `switch` |

```python
Checkbox(
    id="notify",
    label="Tell the customer",
    text="Ann Lee gets a mail with the new day of the delivery.",
    value=True,
)
```

```json
{
  "type": "checkbox",
  "id": "notify",
  "label": "Tell the customer",
  "text": "Ann Lee gets a mail with the new day of the delivery.",
  "value": true
}
```

## Slider

A number, or a range of numbers, that the user sets by moving a handle.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `min` | `int or float` | `0` | Number at the start |
| `max` | `int or float` | `100` | Number at the end |
| `step` | `int or float` | `1` | Distance between two numbers, such as 0.5 |
| `value` | `int or float or list[int or float] or None` | `None` | Number at first, or a list of the first and the last one with `range`. Without it, there is no answer until the user moves the handle |
| `unit` | `str or None` | `None` | Unit of the number, such as kg |
| `range` | `bool` | `False` | Whether the user sets a start and an end. The answer is then a list of both |

```python
Slider(
    id="packers",
    label="Packers at work",
    min=1,
    max=12,
    value=3,
)
```

```json
{
  "type": "slider",
  "id": "packers",
  "label": "Packers at work",
  "min": 1,
  "max": 12,
  "value": 3
}
```

## Rating

A row of stars that the user gives.

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | required | Name of the box, unique in its card |
| `label` | `str` | required | Label of the box |
| `help` | `str or None` | `None` | A smaller line below the box that explains it |
| `required` | `bool` | `False` | Whether a button sends nothing while the box has no answer |
| `max` | `int` | `5` | The number of stars |
| `value` | `int or None` | `None` | Stars given at first |

```python
Rating(
    id="stars",
    label="How was the delivery?",
)
```

```json
{
  "type": "rating",
  "id": "stars",
  "label": "How was the delivery?"
}
```

## Image

A picture from the web, or one held in the card itself.

| Field | Type | Default | Description |
|---|---|---|---|
| `url` | `str` | required | Address that starts with https:// or http://, or a data:image/ address with a PNG, JPEG, GIF or WebP picture in base64 |
| `alt` | `str` | required | What the picture shows, for a channel or a reader that cannot see it |
| `caption` | `str or None` | `None` | A line below the picture |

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

## Gallery

Several pictures in a row, each of which opens large.

| Field | Type | Default | Description |
|---|---|---|---|
| `images` | `list[Picture]` | required | The pictures, in order |

**`Picture`:** The fields of a picture, alone or in a `Gallery`.

| Field | Type | Default | Description |
|---|---|---|---|
| `url` | `str` | required | Address that starts with https:// or http://, or a data:image/ address with a PNG, JPEG, GIF or WebP picture in base64 |
| `alt` | `str` | required | What the picture shows, for a channel or a reader that cannot see it |
| `caption` | `str or None` | `None` | A line below the picture |

```python
Gallery(
    images=[
        Picture(
            url="https://example.com/orders/1042-front.png",
            alt="Front of the parcel",
            caption="Front",
        ),
        Picture(
            url="https://example.com/orders/1042-side.png",
            alt="Side of the parcel with a hole",
        ),
    ],
)
```

```json
{
  "type": "gallery",
  "images": [
    {
      "url": "https://example.com/orders/1042-front.png",
      "alt": "Front of the parcel",
      "caption": "Front"
    },
    {
      "url": "https://example.com/orders/1042-side.png",
      "alt": "Side of the parcel with a hole"
    }
  ]
}
```

## Video

A video from the web, which loads when the user starts it.

| Field | Type | Default | Description |
|---|---|---|---|
| `url` | `str` | required | Address of the file that starts with https:// or http:// |
| `title` | `str` | required | What the video shows, above it |

```python
Video(
    url="https://example.com/orders/packing.mp4",
    title="How to pack a fragile order",
)
```

```json
{
  "type": "video",
  "url": "https://example.com/orders/packing.mp4",
  "title": "How to pack a fragile order"
}
```

## Audio

A sound from the web, which loads when the user starts it.

| Field | Type | Default | Description |
|---|---|---|---|
| `url` | `str` | required | Address of the file that starts with https:// or http:// |
| `title` | `str` | required | What the sound is, above it |

```python
Audio(
    url="https://example.com/orders/1042-call.mp3",
    title="Call of the customer",
)
```

```json
{
  "type": "audio",
  "url": "https://example.com/orders/1042-call.mp3",
  "title": "Call of the customer"
}
```

## Links

Links to pages, such as the sources of an answer.

| Field | Type | Default | Description |
|---|---|---|---|
| `items` | `list[Link]` | required | The links, in order |
| `numbered` | `bool` | `False` | Whether each link has its number, as the sources of an answer do |

**`Link`:** One entry of a `Links` widget.

| Field | Type | Default | Description |
|---|---|---|---|
| `title` | `str` | required | Text of the link |
| `url` | `str` | required | Address that starts with https:// or http:// |
| `text` | `str or None` | `None` | A smaller line below, such as a quotation |
| `source` | `str or None` | `None` | Who wrote the page, such as the name of a site |

```python
Links(
    items=[
        Link(
            title="Returns of damaged parcels",
            url="https://example.com/returns",
            source="Shop handbook",
        ),
        Link(
            title="Track order 1042",
            url="https://example.com/track/1042",
        ),
    ],
    numbered=True,
)
```

```json
{
  "type": "links",
  "items": [
    {
      "title": "Returns of damaged parcels",
      "url": "https://example.com/returns",
      "source": "Shop handbook"
    },
    {
      "title": "Track order 1042",
      "url": "https://example.com/track/1042"
    }
  ],
  "numbered": true
}
```

## Map

Places on a map, or as a list where the application names no server for maps.

| Field | Type | Default | Description |
|---|---|---|---|
| `places` | `list[Place]` | required | The places |
| `route` | `bool` | `False` | Whether a line joins the places in their order, which are then numbered |

**`Place`:** One place of a `Map`.

| Field | Type | Default | Description |
|---|---|---|---|
| `label` | `str` | required | Name of the place |
| `latitude` | `int or float` | required | Degrees to the north, below zero to the south |
| `longitude` | `int or float` | required | Degrees to the east, below zero to the west |
| `text` | `str or None` | `None` | A smaller line, such as the address |

```python
Map(
    places=[
        Place(
            label="Warehouse North",
            latitude=53.55,
            longitude=9.99,
        ),
        Place(
            label="Ann Lee",
            latitude=53.08,
            longitude=8.8,
            text="Stop 2, about 14:30",
        ),
    ],
    route=True,
)
```

```json
{
  "type": "map",
  "places": [
    {
      "label": "Warehouse North",
      "latitude": 53.55,
      "longitude": 9.99
    },
    {
      "label": "Ann Lee",
      "latitude": 53.08,
      "longitude": 8.8,
      "text": "Stop 2, about 14:30"
    }
  ],
  "route": true
}
```
