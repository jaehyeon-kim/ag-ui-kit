# ag-ui-kit widgets

`ag-ui-kit widgets` lists the [widgets](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md) of a card. With a name, it shows the fields of one widget, and an example as JSON and as Python code. It needs no extra:

```bash
ag-ui-kit widgets
ag-ui-kit widgets table
```

______________________________________________________________________

## Help

```text
Usage: ag-ui-kit widgets [OPTIONS] [[NAME]]

 List the widgets of a card, or show NAME with its fields and an example.

 The fields of what a field holds, such as the options of a list,
 follow. The example is a valid payload as JSON, and the Python code
 that builds it. With --json, the list holds the fields of every widget,
 and NAME gives its example.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│   [NAME]      <str>  A widget, such as table. Without it, every widget   │
│                      is listed.                                          │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --json        <bool>  Print the result as a JSON document.               │
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # List the widgets

   $ ag-ui-kit widgets


   # See a table as JSON and as Python code

   $ ag-ui-kit widgets table
```
