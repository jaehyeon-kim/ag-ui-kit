# Widgets

A widget is a part of a card, such as a table, a chart or a button. Each one is a Pydantic model that is imported from `ag_ui_kit`, and the web and the terminal both draw it. A `Card` takes a list of widgets, and a card function returns the card, see [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md). [`ag-ui-kit widgets`](https://jaehyeon.me/ag-ui-kit/latest/cli/widgets/index.md) prints this list, and `ag-ui-kit widgets NAME` the fields of one widget. [Chat](https://jaehyeon.me/ag-ui-kit/latest/components/chat/index.md) shows the parts of a chat around the cards.

## [Text](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/index.md)

- [`Text`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/text/index.md): A line or a paragraph of plain text.
- [`Markdown`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/markdown/index.md): Text with Markdown formatting, such as lists, links, code and formulas.
- [`Header`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/header/index.md): The title of a card, with an optional line below it.
- [`Section`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/section/index.md): A titled paragraph inside a card.
- [`Fields`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/fields/index.md): Labels with their values, such as the details of one order.
- [`Alert`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/alert/index.md): A message that stands out, such as a warning before a step that cannot be undone.
- [`Badges`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/badges/index.md): Short words side by side, such as the states or the tags of an order.
- [`Code`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/text/code/index.md): Code, a file or the changes of one, with the colours of its language.

## [Charts](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/index.md)

- [`BarChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/bar-chart/index.md): Numbers as bars, to compare a few things with each other.
- [`LineChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/line-chart/index.md): Numbers as lines, to show how they change.
- [`PieChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/pie-chart/index.md): The parts of a whole, each with its share.
- [`ScatterChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/scatter-chart/index.md): Points with two numbers each, to show whether one depends on the other.
- [`RadarChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/radar-chart/index.md): A few things compared by several numbers, each on an axis of its own.
- [`GaugeChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/gauge-chart/index.md): One number between two ends, such as how full a warehouse is.
- [`HeatmapChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/heatmap-chart/index.md): A grid whose cells are darker the higher their number is.
- [Chart Data](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/chart-data/index.md): what several widgets of this group share

## [Data](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/index.md)

- [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md): Rows of values under named columns.
- [`Metrics`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/metrics/index.md): A few figures side by side, each with its change.
- [`Progress`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/progress/index.md): How far one piece of work has come.
- [`Tasks`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/tasks/index.md): The steps of a piece of work, each with its status.
- [`Timeline`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/timeline/index.md): What happened one after the other, such as the way of an order.
- [`Tree`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/tree/index.md): Entries with others below them, such as folders, that open and close.
- [`Diagram`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/diagram/index.md): Boxes with arrows between them, such as the steps of a process.

## [Layout](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/index.md)

- [`Divider`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/divider/index.md): A line between two parts of a card.
- [`Columns`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/columns/index.md): Widgets side by side, which stand below each other where there is no room.
- [`Carousel`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/carousel/index.md): Small cards in a row that moves sideways, such as products to choose from.
- [`Tabs`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/tabs/index.md): Parts of a card of which the user sees one at a time.
- [`Collapsible`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/layout/collapsible/index.md): A part of a card that the user opens and closes.

## [Forms](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/index.md)

- [`Actions`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/actions/index.md): Buttons, lists and boxes side by side. A click on a button carries the answers of every list and box of the same card.
- [`Button`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/button/index.md): A button that starts an action.
- [`Select`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/select/index.md): A list from which the user picks one option, or several.
- [`Input`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/input/index.md): A box in which the user types text.
- [`NumberInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/number-input/index.md): A box that takes a number.
- [`DateInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/date-input/index.md): A box that takes a date, or a date with its time.
- [`TimeInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/time-input/index.md): A box that takes a time of the day.
- [`PasswordInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/password-input/index.md): A box whose text is hidden. The chat neither keeps the text nor shows it again. It has no `value`, because a password never stands in a card.
- [`TagsInput`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/tags-input/index.md): A box that takes several words, such as the tags of an order.
- [`Checkbox`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/checkbox/index.md): One box to tick, such as a consent, or a switch.
- [`Slider`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/slider/index.md): A number, or a range of numbers, that the user sets by moving a handle.
- [`Rating`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/rating/index.md): A row of stars that the user gives.
- [Form Fields](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/form-fields/index.md): what several widgets of this group share

## [Media and Links](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/index.md)

- [`Image`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/image/index.md): A picture from the web, or one held in the card itself.
- [`Gallery`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/gallery/index.md): Several pictures in a row, each of which opens large.
- [`Video`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/video/index.md): A video from the web, which loads when the user starts it.
- [`Audio`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/audio/index.md): A sound from the web, which loads when the user starts it.
- [`Links`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/links/index.md): Links to pages, such as the sources of an answer.
- [`Map`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/map/index.md): Places on a map, or as a list where the application names no server for maps.
